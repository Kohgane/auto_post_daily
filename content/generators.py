# -*- coding: utf-8 -*-
import os, re, logging, random, base64, json, urllib.parse
from datetime import datetime
from typing import List, Dict, Tuple
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# Feature flags
FEATURE_ENRICH_SECTIONS = os.getenv("FEATURE_ENRICH_SECTIONS", "true").lower() == "true"
FEATURE_RECOMMEND_CLASSIFY = os.getenv("FEATURE_RECOMMEND_CLASSIFY", "true").lower() == "true"

def _textify(html):
    """Convert HTML to plain text"""
    try: 
        return BS(html or "", "html.parser").get_text(" ", strip=True)
    except Exception: 
        return html or ""

def translate_ko(text: str) -> str:
    """
    Translate English text to Korean using GCP → Papago → fallback pipeline.
    Always returns non-empty string.
    """
    if not text:
        return "자동 한글 요약: (내용 없음)"
    
    # Try GCP Translate
    try:
        from google.cloud import translate_v2 as translate
        client = translate.Client()
        result = client.translate(text, target_language="ko")
        translated = result.get("translatedText", "")
        if translated:
            return translated
    except Exception as e:
        logger.debug(f"GCP translate failed: {e}")
    
    # Try Papago
    try:
        pid = os.getenv("PAPAGO_CLIENT_ID")
        psec = os.getenv("PAPAGO_CLIENT_SECRET")
        if pid and psec:
            r = requests.post(
                "https://openapi.naver.com/v1/papago/n2mt",
                headers={"X-Naver-Client-Id": pid, "X-Naver-Client-Secret": psec},
                data={"source": "en", "target": "ko", "text": text[:2000]},
                timeout=10
            )
            if r.ok:
                j = r.json()
                translated = j.get("message", {}).get("result", {}).get("translatedText", "")
                if translated:
                    return translated
    except Exception as e:
        logger.debug(f"Papago translate failed: {e}")
    
    # Fallback: prefix with Korean label and truncate
    truncated = text[:720] + ("…" if len(text) > 720 else "")
    return f"자동 한글 요약: {truncated}"

def summarize_text(text: str, sentences: int = 8, max_chars: int = 1200) -> str:
    """
    Summarize text using LLM → TextRank → fallback pipeline.
    Always returns non-empty string.
    """
    if not text:
        return ""
    
    # Try LLM if available
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            import openai
            openai.api_key = openai_key
            resp = openai.ChatCompletion.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "Summarize the following content in 6-10 sentences, focusing on key points."},
                    {"role": "user", "content": text[:6000]}
                ],
                max_tokens=600,
                temperature=0.3,
            )
            summary = resp["choices"][0]["message"]["content"].strip()
            if summary:
                return summary[:max_chars]
        except Exception as e:
            logger.debug(f"LLM summarization failed: {e}")
    
    # Try TextRank
    try:
        from sumy.parsers.plaintext import PlaintextParser
        from sumy.nlp.tokenizers import Tokenizer
        from sumy.summarizers.text_rank import TextRankSummarizer
        
        parser = PlaintextParser.from_string(text, Tokenizer("english"))
        summarizer = TextRankSummarizer()
        sents = summarizer(parser.document, sentences)
        summary = " ".join(str(s) for s in sents)
        if len(summary) > 300:
            return summary[:max_chars]
    except Exception as e:
        logger.debug(f"TextRank summarization failed: {e}")
    
    # Fallback: first N sentences trimmed to max_chars
    lines = [l.strip() for l in text.split("\n") if len(l.strip()) > 20]
    if lines:
        summary = "\n".join(lines[:sentences])
        return summary[:max_chars]
    
    # Last resort: just truncate
    return text[:max_chars]

def select_hero(crawled: list) -> tuple:
    """
    Select hero image with priority: og_image → image → first <img> in html → placeholder.
    Returns (url, source_description) tuple.
    """
    if not crawled:
        return ("https://via.placeholder.com/800x400?text=No+Image", "placeholder")
    
    # Priority 1: og_image
    for it in crawled:
        img = it.get("og_image", "")
        if img and (img.startswith("http://") or img.startswith("https://")):
            return (img, "og_image")
    
    # Priority 2: image field
    for it in crawled:
        img = it.get("image", "")
        if img and (img.startswith("http://") or img.startswith("https://")):
            return (img, "image field")
    
    # Priority 3: first <img> in html
    for it in crawled:
        html = it.get("html") or it.get("text", "")
        if html:
            try:
                soup = BS(html, "html.parser")
                img_tag = soup.find("img")
                if img_tag and img_tag.get("src"):
                    src = img_tag["src"]
                    if src.startswith("http://") or src.startswith("https://"):
                        return (src, "first img tag")
            except Exception:
                pass
    
    # Priority 4: placeholder
    return ("https://via.placeholder.com/800x400?text=No+Image", "placeholder")

def classify_link(url: str) -> str:
    """
    Classify link type and return appropriate button text.
    Returns: "구매하기" (product), "기사보기" (article/news), or "출처" (source).
    """
    if not url:
        return "출처"
    
    if not FEATURE_RECOMMEND_CLASSIFY:
        return "상세보기"
    
    # Extract domain
    try:
        if "://" in url:
            domain = url.split("/")[2].lower()
        else:
            domain = url.split("/")[0].lower()
    except Exception:
        return "출처"
    
    # Product sites
    product_keywords = ["amazon", "coupang", "store", "shop", "buy", "ebay", "gmarket"]
    if any(kw in domain for kw in product_keywords):
        return "구매하기"
    
    # News/article sites
    article_keywords = ["news", "arstechnica", "verge", "techcrunch", "wired", "engadget", 
                       "cnet", "blog", "medium", "substack", "nytimes", "theguardian"]
    if any(kw in domain for kw in article_keywords):
        return "기사보기"
    
    return "출처"

def build_cards(crawled: list, limit: int = 6) -> list:
    """
    Build recommendation cards from crawled items.
    Returns list of card dicts with guaranteed minimum of 'limit' cards.
    """
    cards = []
    product_count = 0
    article_count = 0
    source_count = 0
    
    for it in crawled:
        title = it.get("product") or it.get("title") or "추천 항목"
        image = it.get("image") or it.get("og_image") or "https://via.placeholder.com/220x160?text=No+Image"
        url = it.get("url")
        
        # Ensure image has valid URL
        if not image or not (image.startswith("http://") or image.startswith("https://")):
            image = "https://via.placeholder.com/220x160?text=No+Image"
        
        btn_text = classify_link(url)
        
        # Count by type
        if btn_text == "구매하기":
            product_count += 1
        elif btn_text == "기사보기":
            article_count += 1
        else:
            source_count += 1
        
        # Extract review text (first 90 chars)
        review_text = it.get("product_desc") or it.get("text") or it.get("html") or ""
        review = _textify(review_text)[:90]
        
        cards.append({
            "title": title[:100],  # Limit title length
            "image": image,
            "url": url,
            "btn_text": btn_text,
            "review": review
        })
    
    # Ensure minimum cards with placeholders
    while len(cards) < limit:
        cards.append({
            "title": "추천 콘텐츠",
            "image": "https://via.placeholder.com/220x160?text=Content",
            "url": None,
            "btn_text": "기사보기",
            "review": ""
        })
        article_count += 1
    
    logger.info(f"[CARDS] Total={len(cards[:limit])}, Product={product_count}, Article={article_count}, Source={source_count}")
    
    return cards[:limit]

def build_sections(crawled: list, min_chars: int = 1200) -> tuple:
    """
    Build content sections with guaranteed minimum character count.
    Returns (sections_html, total_chars, enrichment_log) tuple.
    """
    all_texts = []
    for it in crawled:
        text = _textify(it.get("text") or it.get("html") or "")
        if text:
            all_texts.append(text)
    
    all_text = "\n\n".join(all_texts)
    total_chars = len(all_text)
    enrichment_log = []
    
    if FEATURE_ENRICH_SECTIONS and total_chars < min_chars:
        enrichment_log.append(f"Initial chars: {total_chars}, target: {min_chars}")
        
        # Augment by repeating bullet summaries
        attempts = 0
        while total_chars < min_chars and attempts < 3:
            for it in crawled[:5]:  # Use first 5 items
                text = _textify(it.get("text") or it.get("html") or "")
                if text:
                    bullet = f"• {text[:200]}...\n"
                    all_text += "\n" + bullet
                    total_chars = len(all_text)
                    if total_chars >= min_chars:
                        break
            attempts += 1
        
        enrichment_log.append(f"After enrichment: {total_chars} chars, attempts: {attempts}")
    
    return (all_text, total_chars, enrichment_log)

def build_post(category: str, cfg: dict):
    """
    Main orchestration function to build a complete post.
    Returns dict with title, html, hero_image_url, and other metadata.
    """
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] category={cat}")
    
    try:
        from crawler.generic_crawler import crawl_sources as _crawl  # type: ignore
    except Exception:
        def _crawl(x): return []
    
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] crawled count={len(crawled)}")
    
    # Use first crawled article original title (no suffix)
    main_title = crawled[0].get("title", "뉴스 기사") if crawled else "뉴스 기사"
    
    # Build sections with enrichment
    all_text, sections_total_len, enrich_log = build_sections(crawled, min_chars=1200)
    for log_line in enrich_log:
        logger.info(f"[ENRICH] {log_line}")
    
    # Generate summaries with guaranteed non-empty output
    summary_en = summarize_text(all_text, sentences=8, max_chars=1200)
    if not summary_en and all_text:
        summary_en = all_text[:1200]
    
    summary_kr = translate_ko(summary_en)
    
    logger.info(f"[SUMMARY] EN_LEN={len(summary_en)}, KR_LEN={len(summary_kr)}")
    logger.info(f"[SECTIONS] TOTAL_LEN={sections_total_len}")
    
    # Select hero image
    hero_image_url, hero_source = select_hero(crawled)
    logger.info(f"[HERO] url={hero_image_url}, source={hero_source}")
    
    # Build recommendation cards
    product_cards = build_cards(crawled, limit=6)
    
    # Render template
    post_url = (cfg or {}).get("post_url")
    hero_click = os.getenv("WP_HERO_CLICK", "true").lower() == "true"

    html_out = env.get_template("base.html").render(
        title=main_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=hero_url,
        hero_click=hero_click,
        summary_en=summary_en,
        summary_kr=summary_kr,
        article_html=article_html,
        product_cards=cards,
        post_url=post_url
    )
    
    logger.info("[BUILD_POST] render complete.")
    
    return {
        "title": main_title,
        "html": html_out,
        "hero_image_url": hero_url,
        "product_cards": cards,
        "summary_en": summary_en,
        "summary_kr": summary_kr,
        "post_url": post_url,
        "sections_total_len": sections_total_len
    }
