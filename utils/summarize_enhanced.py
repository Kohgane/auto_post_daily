# -*- coding: utf-8 -*-
"""
Enhanced summarization with guaranteed Korean output.
Implements fallback chain: Crawl-based → TextRank → Translation → English fallback
"""
import os
import re
import logging
from bs4 import BeautifulSoup as BS

logger = logging.getLogger(__name__)

# Sentence splitter
_SENT_SPLIT = re.compile(r'(?<=[.!?])\s+')


def _plain_text(html_or_text: str) -> str:
    """Convert HTML to plain text safely."""
    if not html_or_text:
        return ""
    try:
        return BS(html_or_text, "html.parser").get_text(" ", strip=True)
    except Exception:
        return str(html_or_text)


def _textrank_summary(text: str, sentences: int = 8) -> str:
    """
    Use TextRank algorithm to extract key sentences.
    Falls back to simple extraction if TextRank fails.
    """
    try:
        from sumy.parsers.plaintext import PlaintextParser
        from sumy.nlp.tokenizers import Tokenizer
        from sumy.summarizers.text_rank import TextRankSummarizer
        
        parser = PlaintextParser.from_string(text, Tokenizer("english"))
        summarizer = TextRankSummarizer()
        summary_sentences = summarizer(parser.document, sentences)
        result = " ".join(str(s) for s in summary_sentences)
        
        if len(result) > 200:  # Valid summary
            logger.info(f"[TEXTRANK] Generated summary: {len(result)} chars")
            return result
    except Exception as e:
        logger.warning(f"[TEXTRANK] Failed: {e}")
    
    # Fallback: Extract first meaningful sentences
    plain = _plain_text(text)
    parts = _SENT_SPLIT.split(plain)
    selected = []
    char_count = 0
    
    for sentence in parts:
        sentence = sentence.strip()
        if len(sentence) < 20:  # Too short
            continue
        selected.append(sentence)
        char_count += len(sentence)
        if len(selected) >= sentences or char_count >= 1200:
            break
    
    return " ".join(selected)


def _translate_to_korean(text: str) -> str:
    """
    Translate English text to Korean using available translation services.
    Tries Google Cloud Translate first, then Papago, then returns empty string.
    """
    if not text:
        return ""
    
    # Try Google Cloud Translate
    try:
        from utils.translate import to_korean as gcp_translate
        result = gcp_translate(text)
        if result:
            logger.info(f"[TRANSLATE] GCP success: {len(result)} chars")
            return result
    except Exception as e:
        logger.debug(f"[TRANSLATE] GCP failed: {e}")
    
    # Try Papago
    try:
        import requests
        client_id = os.getenv("PAPAGO_CLIENT_ID")
        client_secret = os.getenv("PAPAGO_CLIENT_SECRET")
        
        if client_id and client_secret:
            url = "https://openapi.naver.com/v1/papago/n2mt"
            headers = {
                "X-Naver-Client-Id": client_id,
                "X-Naver-Client-Secret": client_secret
            }
            data = {
                "source": "en",
                "target": "ko",
                "text": text[:5000]  # Papago limit
            }
            
            response = requests.post(url, headers=headers, data=data, timeout=10)
            if response.ok:
                result = response.json().get("message", {}).get("result", {}).get("translatedText", "")
                if result:
                    logger.info(f"[TRANSLATE] Papago success: {len(result)} chars")
                    return result
    except Exception as e:
        logger.debug(f"[TRANSLATE] Papago failed: {e}")
    
    return ""


def extract_crawled_summary(crawled_items: list, min_chars: int = 1200) -> str:
    """
    Extract comprehensive summary from crawled content.
    Combines multiple sources to reach target character count.
    """
    if not crawled_items:
        return ""
    
    all_texts = []
    for item in crawled_items:
        # Extract text from various fields
        text = item.get("text") or item.get("html") or item.get("content") or ""
        plain = _plain_text(text)
        if len(plain) > 100:
            all_texts.append(plain)
    
    combined = "\n".join(all_texts)
    
    # Extract meaningful sentences up to min_chars
    parts = _SENT_SPLIT.split(combined)
    selected = []
    char_count = 0
    
    for sentence in parts:
        sentence = sentence.strip()
        if len(sentence) < 30:  # Skip very short sentences
            continue
        selected.append(sentence)
        char_count += len(sentence)
        if char_count >= min_chars:
            break
    
    result = " ".join(selected)
    logger.info(f"[CRAWL_SUMMARY] Extracted {len(result)} chars from {len(crawled_items)} sources")
    return result


def generate_summary_with_fallback(crawled_items: list, min_chars: int = 1200, target_sentences: int = 8):
    """
    Generate both English and Korean summaries with guaranteed output.
    Returns tuple: (summary_en, summary_kr)
    
    Fallback chain:
    1. Extract from crawled content → TextRank → Translate
    2. If translation fails, prepend "자동 요약: " to English
    3. Always guarantee non-empty summary_kr
    """
    summary_en = ""
    summary_kr = ""
    
    # Step 1: Extract crawled summary
    crawled_text = extract_crawled_summary(crawled_items, min_chars=min_chars)
    
    if crawled_text:
        # Step 2: Apply TextRank to refine
        summary_en = _textrank_summary(crawled_text, sentences=target_sentences)
    else:
        logger.warning("[SUMMARY] No crawled content available")
        summary_en = "No content available for summary."
    
    # Ensure minimum length for English summary
    if len(summary_en) < 300 and crawled_text:
        summary_en = crawled_text[:1200]
    
    logger.info(f"[SUMMARY_EN] Generated: {len(summary_en)} chars")
    
    # Step 3: Translate to Korean
    if summary_en:
        summary_kr = _translate_to_korean(summary_en)
    
    # Step 4: Fallback - use English with Korean prefix
    if not summary_kr and summary_en:
        # Truncate English if too long and add Korean prefix
        truncated = summary_en[:800] + ("..." if len(summary_en) > 800 else "")
        summary_kr = f"자동 영문 요약: {truncated}"
        logger.info("[SUMMARY_KR] Using English fallback with Korean prefix")
    
    # Step 5: Last resort - ensure non-empty
    if not summary_kr:
        summary_kr = "요약 정보를 생성할 수 없습니다."
        logger.warning("[SUMMARY_KR] Using emergency fallback")
    
    logger.info(f"[SUMMARY_KR] Final: {len(summary_kr)} chars")
    
    return summary_en, summary_kr


def enrich_content_sections(crawled_items: list, min_sections: int = 3) -> list:
    """
    Create rich content sections with 7-10 related sentences each (1200+ chars per section).
    Returns list of dicts: [{"title": str, "content": str}, ...]
    """
    sections = []
    
    if not crawled_items:
        return sections
    
    # Group crawled items by topic/source
    for idx, item in enumerate(crawled_items[:min_sections]):
        title = item.get("title") or f"Section {idx + 1}"
        text = item.get("text") or item.get("html") or item.get("content") or ""
        plain = _plain_text(text)
        
        # Extract 7-10 substantial sentences
        parts = _SENT_SPLIT.split(plain)
        selected = []
        char_count = 0
        
        for sentence in parts:
            sentence = sentence.strip()
            if len(sentence) < 25:
                continue
            selected.append(sentence)
            char_count += len(sentence)
            if len(selected) >= 10 or char_count >= 1200:
                break
        
        if selected:
            content = " ".join(selected)
            sections.append({
                "title": title,
                "content": content,
                "char_count": len(content),
                "sentence_count": len(selected)
            })
            logger.info(f"[SECTION] '{title}': {len(content)} chars, {len(selected)} sentences")
    
    return sections
