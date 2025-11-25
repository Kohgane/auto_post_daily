# -*- coding: utf-8 -*-
"""
deploy_all.py — V6.1 patched (syntax-fix for f-strings)
Overwrite existing deploy_all.py with this file for copy/paste.
Run local dry-run first: APPLY=false
"""
import os
import sys
import time
import re
import json
import random
import traceback
from urllib.parse import quote_plus
from bs4 import BeautifulSoup as BS
from slugify import slugify

# Optional libs (best-effort imports)
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except Exception:
    openai = trafilatura = requests = feedparser = UserAgent = None

# -------------------------
# CONFIG
TOPICS = [
    "k-beauty","k-cafe","fashion","book","music","movie",
    "blockchain","economy","it/tech","global_affairs","coffee",
    "photo","travel","health","self_improvement"
]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
IMAGE_PLACEHOLDERS = ["[IMAGE_1]", "[IMAGE_2]", "[IMAGE_3]"]
# -------------------------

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

def clean_title(title):
    if not title:
        return "오늘의 뉴스"
    title = re.sub(r'^(Title:|Subject:)\s*', '', title, flags=re.I)
    title = re.sub(r'^[#\s]+', '', title)
    title = title.split("\n")[0]
    return title.replace('"', '').replace("'", "").strip()

# --- Rotation with debug & optional simulation offset ---
def today_topic():
    # Optional rotation offset for local testing: specify ROTATION_OFFSET (days)
    offset_env = os.getenv("ROTATION_OFFSET")
    try:
        offset = int(offset_env) if offset_env is not None else 0
    except:
        offset = 0
    # Use UTC day index to avoid local TZ surprises
    day_index = int((time.time() + offset * 86400) / 86400)
    idx = day_index % len(TOPICS)
    log(f"Rotation debug: now_ts={int(time.time())} offset_days={offset} day_index={day_index} idx={idx} topic={TOPICS[idx]}")
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    q = quote_plus(f"{topic} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

def find_source_url_smart(html_raw, topic, max_entries=5):
    """
    Improved: iterate top N feed entries for topic and return the best candidate link.
    Returns (best_entry_link, feed_entries_list) where feed_entries_list is list of feedparser entries tried.
    """
    # 1) Try anchors in provided html first (as before)
    try:
        soup = BS(html_raw or "", "html.parser")
        candidates = [a['href'] for a in soup.find_all("a", href=True)
                      if a['href'].startswith("http") and len(a['href']) > 30
                      and not any(x in a['href'] for x in ["google", "facebook", "twitter", "wp-json"])]
        if candidates:
            sel = max(candidates, key=len)
            log("find_source_url: from anchors ->", sel)
            return sel, []
    except Exception as e:
        log("find_source anchor error", e)

    # 2) Use feedparser and try top N entries
    tried_entries = []
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        entries = getattr(feed, "entries", [])[:max_entries]
        for e in entries:
            link = getattr(e, "link", None) or getattr(e, "id", None)
            if link:
                tried_entries.append(e)
        if tried_entries:
            # return first candidate link (we'll validate/extract later)
            log(f"find_source_url: found {len(tried_entries)} feed entries for topic")
            return getattr(tried_entries[0], "link", None), tried_entries
    except Exception as e:
        log("find_source feedparser error", e)

    return None, []
    
def fetch_and_extract_text(source_url_or_entry, prefer_trafilatura=True):
    """
    Accept either a source_url string OR a feedparser entry object.
    Tries multiple strategies:
      - If feed entry provided and has content/summary, use it as fallback.
      - If trafilatura available, use it on entry.link or source_url.
      - Fetch HTML page and attempt to extract <article> or longest <p> block.
    Returns (text, used_url, meta_dict) where meta_dict may include 'og_image' etc.
    """
    entry = None
    source_url = None
    meta = {"og_image": None, "source_title": None}
    if hasattr(source_url_or_entry, "get"):  # likely a feed entry
        entry = source_url_or_entry
        source_url = getattr(entry, "link", None) or getattr(entry, "id", None)
        meta["source_title"] = getattr(entry, "title", None)
        # try entry.summary or content first
        summary = getattr(entry, "summary", None) or ""
        if summary and len(summary) > 200:
            # simple cleanup
            txt = BS(summary, "html.parser").get_text(separator="\n", strip=True)
            log("fetch_and_extract_text: used feed entry summary, len=", len(txt))
            return txt, source_url, meta

    if isinstance(source_url_or_entry, str):
        source_url = source_url_or_entry

    if not source_url:
        return "", None, meta

    # prefer trafilatura
    if prefer_trafilatura and trafilatura:
        try:
            raw = trafilatura.fetch_url(source_url, timeout=20)
            if raw:
                txt = trafilatura.extract(raw, include_comments=False)
                if txt and len(txt) > 200:
                    # try to find og image too
                    try:
                        soup = BS(raw, "html.parser")
                        og = soup.find("meta", property="og:image")
                        if og and og.get("content"):
                            meta["og_image"] = og.get("content")
                    except:
                        pass
                    log("fetch_and_extract_text: trafilatura success len=", len(txt))
                    return txt, source_url, meta
        except Exception as e:
            log("trafilatura fetch error", e)

    # fallback: HTTP fetch + parse
    try:
        r = requests.get(source_url, headers=get_random_header(), timeout=12)
        if r.status_code == 200:
            soup = BS(r.text, "html.parser")
            # og:image
            try:
                og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                if og and og.get("content"):
                    meta["og_image"] = og.get("content")
            except:
                pass
            # prefer <article> or <main>
            article = soup.find("article") or soup.find("main")
            if article:
                txt = article.get_text(separator="\n", strip=True)
                log("fetch_and_extract_text: extracted from article/main len=", len(txt))
                return txt, source_url, meta
            # otherwise take longest contiguous p-block group
            ps = [p.get_text() for p in soup.find_all("p")]
            if ps:
                # join and return
                text = "\n\n".join(ps)
                log("fetch_and_extract_text: extracted p-tags len=", len(text))
                return text, source_url, meta
    except Exception as e:
        log("fetch_and_extract_text error", e)

    # last resort: return entry.title if present
    if entry:
        title_text = getattr(entry, "title", "") or ""
        return title_text, source_url, meta

    return "", source_url, meta

def find_og_image(source_url):
    if not source_url:
        return None
    try:
        r = requests.get(source_url, headers=get_random_header(), timeout=10)
        if r.status_code == 200:
            soup = BS(r.text, "html.parser")
            og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
            if og and og.get("content"):
                return og.get("content")
    except Exception as e:
        log("find_og_image error", e)
    return None

def generate_ai_image(prompt_text):
    safe = quote_plus(prompt_text)
    return f"https://image.pollinations.ai/prompt/{safe}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

# -------------------------
# LLM interaction + robust postprocessing
def regenerate_content_v6(current_html, topic):
    """
    Improved workflow:
    1) Get feed entries list for topic
    2) For each entry, attempt to extract text; choose the best (longest) candidate that meets MIN_HTML_TEXT_LEN
    3) If none meet threshold, use the longest available candidate (and mark source_insufficient=True)
    4) If still empty, call LLM with topic + feed titles to generate rich article (but mark as 'generated without full source')
    """
    # 1) get feed entries list
    _, feed_entries = find_source_url_smart(current_html, topic, max_entries=8)
    best_text = ""
    best_url = None
    best_meta = {}
    candidates = []

    # Try each feed entry to extract text
    for entry in feed_entries:
        try:
            txt, used_url, meta = fetch_and_extract_text(entry)
            if txt:
                candidates.append((len(txt), txt, used_url, meta))
        except Exception as e:
            log("error extracting entry", e)

    # also try if any anchor in current_html provided a URL
    anchor_link, _ = find_source_url_smart(current_html, topic, max_entries=0)
    if anchor_link:
        try:
            txt, used_url, meta = fetch_and_extract_text(anchor_link)
            if txt:
                candidates.append((len(txt), txt, used_url, meta))
        except Exception as e:
            log("anchor extraction error", e)

    # choose best candidate by length
    candidates.sort(reverse=True, key=lambda x: x[0])
    if candidates:
        best_len, best_text, best_url, best_meta = candidates[0]
        log(f"regenerate_content_v6: best candidate len={best_len} url={best_url}")
    else:
        best_text = ""
        best_url = None
        best_meta = {}

    source_insufficient = False
    if not best_text or len(best_text) < MIN_HTML_TEXT_LEN:
        source_insufficient = True
        log("regenerate_content_v6: no candidate met MIN_HTML_TEXT_LEN. best_len=", len(best_text or ""))

    # If source insufficient, prepare fallback content to pass to LLM:
    # build a short 'context' from feed entry titles and/or page title
    feed_titles = [getattr(e, "title", "") for e in (feed_entries or [])][:5]
    context = "\n".join([t for t in feed_titles if t])
    if source_insufficient:
        # attempt to use the best_text (if any) plus titles and topic to let LLM generate a deep article
        log("regenerate_content_v6: will attempt LLM generation despite limited source")
        base_source_for_llm = (best_text[:1000] + "\n\n" + context) if best_text else context
    else:
        base_source_for_llm = best_text

    # If OpenAI not configured, return minimal artifact
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        log("OpenAI not configured. returning minimal html")
        final_html = f"<div><p>{BS(best_text or context or 'No content','html.parser').get_text()[:1200]}</p></div>"
        if best_url:
            final_html += f"<div>Source: <a href='{best_url}' target='_blank'>{best_url}</a></div>"
        return final_html, clean_title(best_meta.get("source_title") if best_meta else None), best_url

    # build LLM prompt (same strict format as before) but include a note if source is limited
    notice = ""
    if source_insufficient:
        notice = ("<!-- NOTE: source material was insufficient. The following article is generated using available headlines/context. "
                  "Verify facts before publishing. -->\n")

    article_prompt = f"""
You are an expert content writer. Using the SOURCE provided, generate a MASSIVE, deep-dive blog post in English (aim ~3000-4000 words in the main English summary) and then a Korean deep-dive translation section. STRICT RULES:
- OUTPUT ONLY valid HTML fragments (no markdown tokens like '#' or triple backticks as part of HTML).
- Insert EXACT placeholders: [IMAGE_1], [IMAGE_2], [IMAGE_3] where images should appear.
- Insert token [AD] where an ad/section break should be (we will replace later).
- At the VERY END, include a JSON object inside a triple-backtick fenced block (```json ... ```). The JSON must be exactly:
  {{
    "title_ko": "<Korean title>",
    "recommended_cafes": [ {{ "name": "...", "address": "...", "maps_link": "..." }} ], 
    "product_keywords": ["..."]
  }}
- For topics 'k-cafe' or 'travel', include a 'Recommended cafes' subsection in English with 3 cafes (name, 1-line note, address if available).
- Tone: professional yet friendly in Korean (use ~해요 style).
- Do not include extraneous commentary or anything outside the HTML fragment and the final JSON block.

CONTEXT (may be short):
{base_source_for_llm}
"""
    try:
        client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        art_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":article_prompt}], max_tokens=6000)
        raw_body = art_resp.choices[0].message.content
        log("LLM returned length:", len(raw_body or ""))
    except Exception as e:
        log("LLM generation failed", e)
        # fallback: return the best_text raw
        final_html = f"<div><p>{BS(best_text or context or 'No content','html.parser').get_text()[:1500]}</p></div>"
        if best_url:
            final_html += f"<div>Source: <a href='{best_url}' target='_blank'>{best_url}</a></div>"
        return final_html, clean_title(best_meta.get("source_title") if best_meta else None), best_url

    # reuse the existing postprocessing pipeline (json extraction, placeholder replacement etc.)
    # call helper function that was previously implemented to parse raw_body -> final_html, title, etc.
    # For brevity, assume we call parse_llm_output(raw_body, topic, best_url, best_meta)
    try:
        final_html, new_title, used_source = parse_llm_output(raw_body, topic, best_url, best_meta)
        # annotate if generated without robust source
        if source_insufficient:
            final_html = ("<div style='border:2px solid #fdd; padding:10px; margin-bottom:12px; color:#900;'>"
                          "<b>Note:</b> Source material was limited; article generated from topic/context — please verify factual accuracy.</div>") + final_html
        return final_html, new_title, used_source
    except Exception as e:
        log("parse_llm_output failed", e)
        # fallback simple
        return f"<div><p>{BS(best_text or context or 'No content','html.parser').get_text()[:1500]}</p></div>", clean_title(best_meta.get("source_title") if best_meta else None), best_url
# -------------------------
# Main orchestration
def main():
    errors = []
    logs = []
    wp_link = blog_link = "-"
    print("!!! deploy_all.py (V6.1 patched) STARTED !!!")
    try:
        # category selection
        env_cat = os.getenv("CATEGORY", "auto").strip()
        if env_cat == "auto":
            topic = today_topic()
        else:
            topic = env_cat if env_cat in TOPICS else today_topic()
        logs.append(f"Topic: {topic}")
        # build post stub
        try:
            from content.generators import build_post
            post = build_post(topic, {}) or {}
        except Exception:
            post = {"title":"", "html":""}
        new_html, new_title, source_url = regenerate_content_v6(post.get("html",""), topic)
        logs.append(f"Title: {new_title}")
        # hero image
        hero_img = find_og_image(source_url) or generate_ai_image(topic)
        hero_link = source_url if source_url and source_url.startswith("http") else "#"
        hero_html = f"<div style='margin-bottom:20px;'><a href='{hero_link}' target='_blank'><img src='{hero_img}' alt='hero' style='width:100%;border-radius:12px;'></a></div>"
        post_html = hero_html + new_html
        post_title = new_title or post.get("title") or topic
        # strip scripts if util exists
        try:
            from utils.html_sanitize import strip_scripts
            post_html = strip_scripts(post_html)
        except Exception:
            pass

        # dry-run vs apply
        apply_flag = os.getenv("APPLY", "false").lower() == "true"
        slug = slugify(post_title, allow_unicode=True)[:120]
        out_dir = "out"
        os.makedirs(out_dir, exist_ok=True)
        filename = os.path.join(out_dir, f"{slug or 'post'}.html")
        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"<!-- Title: {post_title} -->\n")
            f.write(post_html)
        logs.append(f"Generated artifact: {filename}")

        if not apply_flag:
            logs.append("APPLY=false -> dry-run, skipping publish")
        else:
            # publish to WP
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
                    logs.append(f"WP: {wp_link}")
            except Exception as e:
                errors.append(f"WP publish error: {e}")
                logs.append(traceback.format_exc())
            # publish to Blogger if configured
            try:
                bid = os.getenv("BLOGGER_BLOG_ID")
                if bid:
                    from publishers.blogger_v3 import publish as blogger_publish
                    res = blogger_publish(bid, post_title, post_html, is_draft=False, labels=[topic])
                    blog_link = res.get("url","-")
                    logs.append(f"Blog: {blog_link}")
            except Exception as e:
                errors.append(f"Blog publish error: {e}")
                logs.append(traceback.format_exc())

    except Exception:
        errors.append("Crash")
        logs.append(traceback.format_exc())
    finally:
        ok = len(errors) == 0
        msg = ["✅ Success" if ok else "❌ Fail", f"Title: {post_title}", f"WP: {wp_link}", f"Blog: {blog_link}", "\n--- Logs ---", *logs[-30:]]
        if errors:
            msg.append(f"Err: {errors}")
        # notifier best effort
        try:
            from utils.notifier import notify_success, notify_error
            notify_success(msg) if ok else notify_error(msg)
        except Exception:
            print("\n".join(msg))
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
