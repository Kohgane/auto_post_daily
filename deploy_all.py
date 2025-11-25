# -*- coding: utf-8 -*-
"""
deploy_all.py — V6.1 debug-fallback combined file
Copy/paste OVERWRITE your current deploy_all.py with this file.
Workflow:
 - Dry-run first: set APPLY=false (default) -> script writes out/{slug}.html and prints detailed [DBG] logs.
 - When verified, set APPLY=true to actually publish to WP/Blogger.
Notes:
 - Requires optional libs for full functionality: openai, trafilatura, feedparser, requests, fake_useragent.
 - If OpenAI not configured, script still produces artifacts using fallback generation.
"""
import os
import sys
import time
import re
import json
import random
import traceback
import datetime
from urllib.parse import quote_plus
from bs4 import BeautifulSoup as BS
from slugify import slugify

# Best-effort imports
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except Exception:
    openai = trafilatura = requests = feedparser = UserAgent = None

# CONFIG
TOPICS = [
    "k-beauty","k-cafe","fashion","book","music","movie",
    "blockchain","economy","it/tech","global_affairs","coffee",
    "photo","travel","health","self_improvement"
]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "600"))  # permissive default for testing
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "8"))

import requests

def validate_image_url(url, timeout=8):
    """
    Check whether image URL responds and content-type is image/*.
    Return True if OK, else False.
    Also returns content-type.
    """
    if not url:
        return False, None
    try:
        # try HEAD first
        h = requests.head(url, timeout=timeout, headers=get_random_header(), allow_redirects=True)
        if h.status_code == 200 and h.headers.get("content-type","").startswith("image"):
            return True, h.headers.get("content-type")
        # fallback to GET for services that block HEAD
        g = requests.get(url, timeout=timeout, headers=get_random_header(), stream=True)
        if g.status_code == 200:
            ct = g.headers.get("content-type","")
            if ct.startswith("image"):
                return True, ct
    except Exception as e:
        log("[DBG-IMG] validate error", e, "url=", url)
    return False, None

def safe_image_tag(url, alt, link_target=None):
    """
    Validate, then return HTML for clickable image.
    If validation fails, return None to indicate fallback.
    """
    ok, ctype = validate_image_url(url)
    if ok:
        target = link_target or url or "#"
        return f"<div style='text-align:center;margin:16px 0;'><a href='{target}' target='_blank'><img src='{url}' alt='{alt}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"
    return None

def log(*args, **kwargs):
    try:
        print("[DBG]", *args, **kwargs)
    except:
        pass

def get_random_header():
    try:
        ua = UserAgent().random
    except:
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    return {"User-Agent": ua, "Referer": "https://www.google.com/"}

# 붙여넣기: deploy_all.py — add/replace function choose_final_title(...)
def choose_final_title(json_meta, feed_entries, final_body):
    """
    Priority:
      1) json_meta['title_ko']
      2) Aggregate feed_entries titles -> ask OpenAI to synthesize a concise Korean title
      3) Fallback to generated short title or topic
    Adds debug logs with source.
    """
    try:
        if json_meta and json_meta.get("title_ko"):
            log("[DBG-TITLE] from json_meta")
            return json_meta.get("title_ko"), "json_meta"
        # collect candidate titles
        titles = []
        for e in (feed_entries or [])[:6]:
            t = getattr(e, "title", None) or getattr(e, "summary", None) or ""
            if t:
                titles.append(BS(t, "html.parser").get_text().strip())
        if titles:
            # ask OpenAI to synthesize short Korean title from candidate titles
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and openai:
                prompt = ("주어진 여러 기사 제목/요약에서 가장 적절하고 클릭 유도형의 한국어 제목 한 줄만 출력해주세요. "
                          "길게 쓰지 말고 SEO-친화적, 자연스러운 블로거 스타일로 10~12단어 내외로 써주세요.\n\nTitles:\n" + "\n".join(titles[:6]))
                try:
                    client = openai.OpenAI(api_key=api_key)
                    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=32)
                    title = clean_title(resp.choices[0].message.content)
                    log("[DBG-TITLE] synthesized via OpenAI from feed titles")
                    return title, "synthesized_from_feed"
                except Exception as e:
                    log("[DBG-TITLE] openai synth error", e)
            # fallback: use the first feed title cleaned
            fallback = clean_title(titles[0])
            log("[DBG-TITLE] fallback to first feed title")
            return fallback, "feed_first"
        # as last resort, attempt to extract one-liner from final_body via OpenAI
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key and openai and final_body:
            try:
                client = openai.OpenAI(api_key=api_key)
                prompt2 = "이 HTML 본문을 요약해서 짧고 자연스러운 한국어 제목 한 줄만 출력하세요."
                resp2 = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt2 + "\n\n" + BS(final_body,'html.parser').get_text()[:3000]}], max_tokens=32)
                title2 = clean_title(resp2.choices[0].message.content)
                log("[DBG-TITLE] synthesized via OpenAI from body")
                return title2, "synthesized_from_body"
            except Exception as e:
                log("[DBG-TITLE] openai title-from-body error", e)
        return None, "default"
    except Exception as e:
        log("[DBG-TITLE] choose_final_title error", e)
        return None, "error"

def sanitize_title_year(title):
    """Simple heuristic: update/remove year tokens so titles don't look outdated."""
    if not title:
        return title
    try:
        cur_year = datetime.datetime.utcnow().year
        def repl(m):
            y = int(m.group(0))
            return str(cur_year) if y < cur_year else str(y)
        title2 = re.sub(r'\b(19\d{2}|20\d{2})\b', repl, title)
        if re.search(r'\b(19\d{2}|20\d{2})\b', title2):
            title2 = re.sub(r'\b(19\d{2}|20\d{2})\b', str(cur_year), title2)
        return title2.strip()
    except Exception:
        return title

# Rotation with debug & optional simulation offset
def today_topic():
    offset_env = os.getenv("ROTATION_OFFSET")
    try:
        offset = int(offset_env) if offset_env is not None else 0
    except:
        offset = 0
    day_index = int((time.time() + offset * 86400) / 86400)
    idx = day_index % len(TOPICS)
    log(f"Rotation debug: ts={int(time.time())} offset_days={offset} day_index={day_index} idx={idx} topic={TOPICS[idx]}")
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    q = quote_plus(f"{topic} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# Fetch feed entries
def fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES):
    if not feedparser:
        log("feedparser not available")
        return []
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        entries = getattr(feed, "entries", [])[:max_entries]
        log("Fetched feed entries:", len(entries))
        return entries
    except Exception as e:
        log("feedparser parse error", e)
        return []

# Fetch & extract text from feed entry or URL
def fetch_and_extract_text(item):
    """
    Accept either feed entry (object) or URL string.
    Returns (text, used_url, meta)
    meta may contain og_image and source_title
    """
    meta = {"og_image": None, "source_title": None}
    entry = None
    url = None
    if hasattr(item, "get"):  # feed entry-like
        entry = item
        url = getattr(entry, "link", None) or getattr(entry, "id", None)
        meta["source_title"] = getattr(entry, "title", None)
        summary = getattr(entry, "summary", None) or ""
        if summary and len(BS(summary, "html.parser").get_text()) > 200:
            txt = BS(summary, "html.parser").get_text(separator="\n", strip=True)
            log("Using feed entry.summary len=", len(txt))
            return txt, url, meta

    if isinstance(item, str):
        url = item

    if not url:
        return "", None, meta

    # try trafilatura
    if trafilatura:
        try:
            raw = trafilatura.fetch_url(url, timeout=20)
            if raw:
                txt = trafilatura.extract(raw, include_comments=False)
                if txt and len(txt) > 200:
                    try:
                        soup = BS(raw, "html.parser")
                        og = soup.find("meta", property="og:image")
                        if og and og.get("content"):
                            meta["og_image"] = og.get("content")
                    except:
                        pass
                    log("trafilatura extracted len=", len(txt))
                    return txt, url, meta
        except Exception as e:
            log("trafilatura error", e)

    # fallback: fetch page and extract article/main or p-tags
    try:
        r = requests.get(url, headers=get_random_header(), timeout=12)
        if r.status_code == 200:
            soup = BS(r.text, "html.parser")
            og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
            if og and og.get("content"):
                meta["og_image"] = og.get("content")
            article = soup.find("article") or soup.find("main")
            if article:
                txt = article.get_text(separator="\n", strip=True)
                log("Extracted article/main len=", len(txt))
                return txt, url, meta
            ps = [p.get_text() for p in soup.find_all("p")]
            if ps:
                text = "\n\n".join(ps)
                log("Extracted from p-tags len=", len(text))
                return text, url, meta
    except Exception as e:
        log("HTTP fetch error", e)

    # last resort: use entry.title
    if entry:
        title_text = getattr(entry, "title", "") or ""
        return title_text, url, meta

    return "", url, meta

# LLM polish Korean helper
# deploy_all.py — replace polish_korean_section with enhanced prompt
def polish_korean_section(korean_html_fragment):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return korean_html_fragment
    try:
        prompt = (
            "다음 한국어 본문을 자연스럽고 친근한 블로거 말투(~해요)로 다듬고, 문장 흐름을 부드럽게 다듬어 주세요. "
            "불필요한 직역투, 반복, 어색한 표현을 제거하고 한글 문장 어순/조사 표현을 자연스럽게 고쳐주세요. "
            "출력은 HTML 형식(단락은 <p>로 감싸짐)만 허용합니다.\n\n" + korean_html_fragment
        )
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=800)
        polished = resp.choices[0].message.content
        polished = polished.replace("```","")
        log("[DBG-POLISH] polished korean length:", len(polished))
        return polished
    except Exception as e:
        log("[DBG-POLISH] polish error", e)
        return korean_html_fragment
     
# Parse LLM output robustly
def parse_llm_output(raw_body, topic, fallback_source_url, fallback_meta):
    """
    Returns: final_html_body, final_title, json_meta, cafes_html, products_html
    """
    if not raw_body:
        raw_body = ""

    json_meta = {}
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw_body, flags=re.S)
    if m:
        try:
            json_meta = json.loads(m.group(1))
            raw_body = raw_body.replace(m.group(0), "")
        except Exception:
            json_meta = {}
    else:
        blocks = re.findall(r"\{(?:[^{}]|\{[^{}]*\})*\}", raw_body, flags=re.S)
        for b in reversed(blocks):
            if '"title_ko"' in b or '"product_keywords"' in b:
                try:
                    json_meta = json.loads(b)
                    raw_body = raw_body.replace(b, "")
                    break
                except Exception:
                    continue

    body = re.sub(r'\[AD\]', "<div class='ad-placeholder' style='text-align:center;margin:20px 0;color:#999;'>- ADVERTISEMENT -</div>", raw_body, flags=re.I)
    body = re.sub(r'^\s*#{1,6}\s*', '', body, flags=re.M)
    body = re.sub(r'^(Chapter\s+\d+[:\-–]\s*)(.+)$', lambda m: "<h3>" + m.group(2).strip() + "</h3>", body, flags=re.I|re.M)

    paragraphs = [p.strip() for p in re.split(r'\n{2,}', body) if p.strip()]
    html_chunks = []
    for p in paragraphs:
        if re.match(r'^\s*<h3', p, flags=re.I) or p.strip().startswith("<div") or p.strip().startswith("<img"):
            html_chunks.append(p)
        else:
            safe = BS(p, "html.parser").get_text()
            html_chunks.append("<p>" + safe + "</p>")
    final_html_body = "\n".join(html_chunks)

    # Replace image placeholders and make them clickable (link -> fallback_source_url if present)
    for i in range(1,4):
        patterns = [fr'\[IMAGE_{i}\]', fr'\[IMAGE-{i}\]', fr'\[IMAGE {i}\]', fr'\[image_{i}\]', fr'\[image-{i}\]']
        for pat in patterns:
            if re.search(pat, final_html_body, flags=re.I):
                # seed prefer product keyword else topic
                seed = None
                try:
                    seed = (json_meta.get("product_keywords", [])[i-1]) if json_meta.get("product_keywords") else None
                except:
                    seed = None
                if not seed:
                    seed = topic
                # if json_meta provided an image_url field for this product, try that first
                possible_img_urls = []
                # example: json_meta may include product_images list
                if json_meta.get("product_images") and len(json_meta.get("product_images")) >= i:
                    possible_img_urls.append(json_meta["product_images"][i-1])
                # also try og image from fallback_meta if present
                if fallback_meta and fallback_meta.get("og_image"):
                    possible_img_urls.append(fallback_meta.get("og_image"))
                # try each possible url, validate
                img_tag = None
                for cand in possible_img_urls:
                    if cand:
                        ok, _ = validate_image_url(cand)
                        if ok:
                            img_tag = safe_image_tag(cand, seed, link_target=fallback_source_url or cand)
                            log("[DBG-IMG] used candidate image", cand)
                            break
                # if no valid candidate, use generated pollinations image but validate pollinations
                if not img_tag:
                    gen = generate_ai_image(seed)
                    ok, _ = validate_image_url(gen)
                    if ok:
                        img_tag = safe_image_tag(gen, seed, link_target=fallback_source_url or gen)
                        log("[DBG-IMG] used generated image", gen)
                    else:
                        # last resort: just insert non-clickable img src to avoid empty slot
                        img_tag = f"<div style='text-align:center;margin:16px 0;'><img src='{gen}' alt='{seed}' style='width:100%;max-width:800px;border-radius:8px;'></div>"
                        log("[DBG-IMG] pollinations failed validation, still embedding", gen)
                # replace all variants
                final_html_body = re.sub(pat, img_tag, final_html_body, flags=re.I)

    # Products filtering by topic heuristics
    products_html = ""
    if json_meta.get("product_keywords"):
        filtered = []
        topic_lower = topic.lower()
        for kw in json_meta.get("product_keywords", []):
            k = kw.lower()
            if any(x in k for x in ["shoe","boots","dress","coat","jacket","jean","jeans","bag","sneaker","sneakers","sandal","watch","belt","hat","shirt","pants","trouser"]) or topic_lower in k:
                filtered.append(kw)
        if not filtered:
            filtered = json_meta.get("product_keywords", [])[:3]
            log("Product filtering removed all items; keeping top-3 as fallback")
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>🛒 Recommended Products</h3>"]
        for kw in filtered[:5]:
            enc = quote_plus(kw)
            img = generate_ai_image(kw)
            coupang = "https://www.coupang.com/np/search?component=&q=" + enc
            amazon = "https://www.amazon.com/s?k=" + enc
            parts.append("<div style='text-align:center;margin:18px 0;'>")
            parts.append("<a href='" + coupang + "' target='_blank'><img src='" + img + "' style='width:80%;max-width:300px;border-radius:8px;'></a>")
            parts.append("<div><b>" + BS(kw, "html.parser").get_text() + "</b></div>")
            parts.append("<div style='margin-top:6px;'><a href='" + coupang + "' target='_blank' style='color:#e61e25;'>Buy (Coupang)</a> &nbsp;<a href='" + amazon + "' target='_blank' style='color:#ff9900;'>Buy (Amazon)</a></div>")
            parts.append("</div>")
        parts.append("</div>")
        products_html = "\n".join(parts)

    cafes_html = ""
    if json_meta.get("recommended_cafes"):
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>📍 Recommended Cafes</h3>"]
        for cafe in json_meta.get("recommended_cafes", [])[:5]:
            name = cafe.get("name","").strip()
            addr = cafe.get("address","")
            maps = cafe.get("maps_link","")
            note = cafe.get("note","")
            parts.append("<div style='text-align:center;margin:12px 0;'>")
            parts.append("<b>" + BS(name, "html.parser").get_text() + "</b><br>")
            if note:
                parts.append("<div style='font-size:0.95em;color:#555;margin-top:6px;'>" + BS(note,"html.parser").get_text() + "</div>")
            if addr:
                parts.append("<div style='font-size:0.9em;color:#666;'>" + addr + "</div>")
            if maps:
                parts.append("<div><a href='" + maps + "' target='_blank'>View on map</a></div>")
            parts.append("</div>")
        parts.append("</div>")
        cafes_html = "\n".join(parts)

    final_title = json_meta.get("title_ko") if json_meta.get("title_ko") else None

    # Polish Korean if Hangul present
    try:
        if re.search(r'[\uac00-\ud7a3]', final_html_body):
            polished = polish_korean_section(final_html_body)
            final_html_body = polished
    except Exception:
        pass

    return final_html_body, final_title, json_meta, cafes_html, products_html

# deploy_all.py — inside product filtering logic (parse_llm_output or later)
def filter_product_keywords_by_topic(keywords, topic):
    topic_lower = topic.lower()
    allowed = []
    # small black/white list heuristic for 'fashion' domain
    fashion_tokens = ["shoe","shoes","boot","boots","sneaker","sneakers","dress","coat","jacket","jean","jeans","bag","handbag","purse","belt","hat","shirt","pants","trouser","skirt"]
    for kw in keywords:
        k = kw.lower()
        if topic_lower in ["fashion","k-beauty","k-cafe"]:  # adapt per topic family
            if any(tok in k for tok in fashion_tokens) or topic_lower in k:
                allowed.append(kw)
        else:
            # generic: allow if contains common product words
            if any(x in k for x in ["earbud","headphone","keyboard","monitor","camera","blender","chair","mattress","shampoo","moisturizer"]):
                allowed.append(kw)
    return allowed

# If allowed is empty, attempt re-extraction:
def reextract_products_with_topic_constraint(content_text, topic, max_try=1):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return []
    try:
        prompt = (f"From the following content, extract up to 5 PHYSICAL purchasable product keywords strictly relevant to the topic '{topic}'. "
                  "Return comma-separated English keywords only.\n\nContent:\n" + content_text[:3000])
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        kw_text = resp.choices[0].message.content
        kws = [k.strip() for k in re.split(r'[,\n]+', kw_text) if k.strip()]
        log("[DBG-PROD] re-extracted product keywords:", kws)
        return kws
    except Exception as e:
        log("[DBG-PROD] reextract error", e)
        return []

# Fallback LLM generation if no robust source
def fallback_generate_by_topic(topic, feed_titles):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        header = "Generated summary for topic: " + topic + "\n\n"
        for t in feed_titles[:5]:
            header += "- " + t + "\n"
        header += "\nThis is an automatically generated summary due to missing source content."
        return header
    try:
        prompt = ("Using the following topic and headlines, write a detailed blog article (English summary + Korean deep-dive). "
                  "Insert placeholders [IMAGE_1],[IMAGE_2],[IMAGE_3] and at the end include a JSON block with title_ko, recommended_cafes (if applicable), and product_keywords. "
                  "Tone: friendly professional. Headlines:\n" + "\n".join(feed_titles[:8]) + "\n\nTopic: " + topic)
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=4500)
        return resp.choices[0].message.content
    except Exception as e:
        log("fallback_generate_by_topic error", e)
        return "Auto-generated summary for " + topic

def generate_ai_image(prompt_text):
    safe = quote_plus(prompt_text)
    return "https://image.pollinations.ai/prompt/" + safe + "%20high%20quality%20realistic%204k%20" + str(random.randint(1,9999))

# Main regeneration flow
def regenerate_content_v6(current_html, topic):
    entries = fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES)
    candidates = []
    feed_titles = []
    for e in entries:
        try:
            txt, url, meta = fetch_and_extract_text(e)
            if txt:
                candidates.append((len(txt), txt, url, meta))
            feed_titles.append(getattr(e, "title", "") or "")
        except Exception as ex:
            log("entry extract exception", ex)

    # anchors in provided html
    try:
        soup = BS(current_html or "", "html.parser")
        anchors = [a['href'] for a in soup.find_all("a", href=True) if a['href'].startswith("http")]
        for a in anchors[:3]:
            try:
                txt, url, meta = fetch_and_extract_text(a)
                if txt:
                    candidates.append((len(txt), txt, url, meta))
            except Exception:
                pass
    except Exception:
        pass

    candidates.sort(reverse=True, key=lambda x: x[0])
    best_len = 0
    best_text = ""
    best_url = None
    best_meta = {}
    if candidates:
        best_len, best_text, best_url, best_meta = candidates[0]
        log("Best candidate chosen len=", best_len, "url=", best_url)
    else:
        log("No candidates extracted from feed entries/anchors")

    source_insufficient = False
    if not best_text or best_len < MIN_HTML_TEXT_LEN:
        source_insufficient = True
        log("Source insufficient: best_len=", best_len, "MIN_HTML_TEXT_LEN=", MIN_HTML_TEXT_LEN)

    if source_insufficient:
        raw_body = fallback_generate_by_topic(topic, feed_titles)
        generated_flag = True
    else:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or not openai:
            raw_body = best_text
            generated_flag = False
        else:
            article_prompt = ("You are an expert writer. Using the SOURCE provided, produce an HTML fragment "
                              "with placeholders [IMAGE_1],[IMAGE_2],[IMAGE_3], and at the end include a JSON block (```json {...}```) "
                              "with title_ko, recommended_cafes, product_keywords. Tone: friendly professional.\n\nSOURCE:\n" + best_text[:12000])
            try:
                client = openai.OpenAI(api_key=api_key)
                art_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":article_prompt}], max_tokens=6000)
                raw_body = art_resp.choices[0].message.content or ""
                generated_flag = True
            except Exception as e:
                log("LLM article generation error", e)
                raw_body = best_text or fallback_generate_by_topic(topic, feed_titles)
                generated_flag = True

    final_body, title_from_json, json_meta, cafes_html, products_html = parse_llm_output(raw_body, topic, best_url, best_meta)

    # determine title
    new_title = None
    title_source = "none"
    if title_from_json:
        new_title = title_from_json
        title_source = "json"
    elif best_meta.get("source_title"):
        new_title = best_meta.get("source_title")
        title_source = "feed_title"
    else:
        api_key = os.getenv("OPENAI_API_KEY")
        if api_key and openai:
            try:
                client = openai.OpenAI(api_key=api_key)
                t_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":"Produce ONLY a concise Korean title for the following content:\n\n" + (final_body[:2000] if final_body else topic)}], max_tokens=40)
                new_title = clean_title(t_resp.choices[0].message.content)
                title_source = "openai_fallback"
            except Exception as e:
                log("openai title fallback error", e)
                new_title = clean_title(None)
                title_source = "default"
        else:
            new_title = clean_title(None)
            title_source = "default"

    new_title = sanitize_title_year(new_title or "")
    log("Title chosen from:", title_source, "title=", new_title)

    dbg_lines = []
    dbg_lines.append("Topic: " + topic)
    dbg_lines.append("Chosen source url: " + (best_url or "None"))
    dbg_lines.append("Source insufficient: " + str(source_insufficient))
    dbg_lines.append("Title source: " + title_source)
    dbg_banner = "<div style='border:2px solid #888;padding:8px;margin-bottom:12px;background:#f7f7f7;font-size:0.9em;'>" + "<br>".join([BS(x, "html.parser").get_text() for x in dbg_lines]) + "</div>"

    out_html = dbg_banner + final_body
    if cafes_html:
        out_html += cafes_html
    if products_html:
        out_html += products_html
    if best_url:
        out_html += "<div style='margin-top:10px;font-size:0.85em;color:#666;'>Source: <a href='" + best_url + "' target='_blank'>" + best_url + "</a></div>"

    return out_html, new_title, best_url

# MAIN
def main():
    errors = []
    logs = []
    wp_link = blog_link = "-"
    print("!!! deploy_all.py (V6.1 debug-fallback) STARTED !!!")
    try:
        env_cat = os.getenv("CATEGORY", "auto").strip()
        if env_cat == "auto":
            topic = today_topic()
        else:
            topic = env_cat if env_cat in TOPICS else today_topic()
        logs.append("Topic: " + topic)

        try:
            from content.generators import build_post
            post = build_post(topic, {}) or {}
        except Exception:
            post = {"title": "", "html": ""}

        new_html, new_title, source_url = regenerate_content_v6(post.get("html",""), topic)
        logs.append("Title: " + (new_title or ""))
        # hero image selection
        hero_img = None
        try:
            if source_url:
                try:
                    r = requests.get(source_url, headers=get_random_header(), timeout=10)
                    if r.status_code == 200:
                        soup = BS(r.text, "html.parser")
                        og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                        if og and og.get("content"):
                            hero_img = og.get("content")
                except Exception as e:
                    log("hero image HTTP check error", e)
            if not hero_img:
                hero_img = generate_ai_image(topic)
        except Exception as e:
            log("hero image selection error", e)
            hero_img = generate_ai_image(topic)

        hero_link = source_url if source_url and source_url.startswith("http") else "#"
        hero_html = "<div style='margin-bottom:20px;'><a href='" + hero_link + "' target='_blank'><img src='" + hero_img + "' alt='hero' style='width:100%;border-radius:12px;'></a></div>"
        post_html = hero_html + new_html
        post_title = (new_title or post.get("title") or topic)

        try:
            from utils.html_sanitize import strip_scripts
            post_html = strip_scripts(post_html)
        except Exception:
            pass

        apply_flag = os.getenv("APPLY", "false").lower() == "true"
        slug = slugify(post_title, allow_unicode=True)[:120]
        out_dir = "out"
        os.makedirs(out_dir, exist_ok=True)
        filename = os.path.join(out_dir, (slug or "post") + ".html")
        with open(filename, "w", encoding="utf-8") as f:
            f.write("<!-- Title: " + post_title + " -->\n")
            f.write(post_html)
        logs.append("Generated artifact: " + filename)

        if not apply_flag:
            logs.append("APPLY=false -> dry-run, skipping publish")
        else:
            try:
                wp_site = os.getenv("WP_SITE_URL")
                if wp_site:
                    wp_user = os.getenv("WP_USERNAME")
                    wp_app = os.getenv("WP_APP_PASSWORD")
                    raw_cat = os.getenv("WP_CATEGORY_ID","")
                    cat_ids = [int(x.strip()) for x in raw_cat.split(",") if x.strip().isdigit()] or [1]
                    from publishers.wordpress_rest import publish as wp_publish
                    res = wp_publish(wp_site, wp_user, wp_app, post_title, post_html, hero_image_url=hero_img, slug=slug, categories=cat_ids)
                    wp_link = res.get("link","-")
                    logs.append("WP: " + wp_link)
            except Exception as e:
                errors.append("WP publish error: " + str(e))
                logs.append(traceback.format_exc())

            try:
                bid = os.getenv("BLOGGER_BLOG_ID")
                if bid:
                    from publishers.blogger_v3 import publish as blogger_publish
                    res = blogger_publish(bid, post_title, post_html, is_draft=False, labels=[topic])
                    blog_link = res.get("url","-")
                    logs.append("Blog: " + blog_link)
            except Exception as e:
                errors.append("Blog publish error: " + str(e))
                logs.append(traceback.format_exc())

    except Exception:
        errors.append("Crash")
        logs.append(traceback.format_exc())
    finally:
        ok = len(errors) == 0
        msg = ["✅ Success" if ok else "❌ Fail", "Title: " + (post_title if 'post_title' in locals() else "N/A"), "WP: " + wp_link, "Blog: " + blog_link, "\n--- Logs ---"] + logs[-40:]
        if errors:
            msg.append("Err: " + str(errors))
        try:
            from utils.notifier import notify_success, notify_error
            notify_success(msg) if ok else notify_error(msg)
        except Exception:
            print("\n".join(msg))
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
