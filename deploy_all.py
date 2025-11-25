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

def find_source_url_smart(html_raw, topic):
    # 1) try anchors in input html
    try:
        soup = BS(html_raw or "", "html.parser")
        candidates = [a['href'] for a in soup.find_all("a", href=True)
                      if a['href'].startswith("http") and len(a['href']) > 30
                      and not any(x in a['href'] for x in ["google", "facebook", "twitter", "wp-json"])]
        if candidates:
            sel = max(candidates, key=len)
            log("find_source_url: from anchors ->", sel)
            return sel
    except Exception as e:
        log("find_source anchor error", e)
    # 2) fallback to feedparser
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        if feed and getattr(feed, "entries", None):
            entry = feed.entries[0]
            link = getattr(entry, "link", None) or getattr(entry, "id", None)
            log("find_source_url: from feedparser ->", link)
            return link
    except Exception as e:
        log("find_source feedparser error", e)
    return None

def fetch_and_extract_text(source_url):
    if not source_url:
        return ""
    # prefer trafilatura if present
    if trafilatura:
        try:
            raw = trafilatura.fetch_url(source_url, timeout=20)
            if raw:
                txt = trafilatura.extract(raw, include_comments=False)
                if txt:
                    log("fetch_and_extract_text: extracted via trafilatura, len=", len(txt))
                    return txt
        except Exception as e:
            log("trafilatura fetch error", e)
    # fallback: fetch HTML and try to extract main/article
    try:
        r = requests.get(source_url, headers=get_random_header(), timeout=12)
        if r.status_code == 200:
            soup = BS(r.text, "html.parser")
            article = soup.find("article") or soup.find("main")
            if article:
                text = article.get_text(separator="\n", strip=True)
                log("fetch_and_extract_text: found article/main, len=", len(text))
                return text
            ps = [p.get_text() for p in soup.find_all("p")]
            if ps:
                text = "\n\n".join(ps)
                log("fetch_and_extract_text: fallback p-tags, len=", len(text))
                return text
    except Exception as e:
        log("fetch_and_extract_text error", e)
    return ""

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
    Returns (final_html, title, source_url)
    """
    # 1) determine source_url
    source_url = find_source_url_smart(current_html, topic)
    log("source_url candidate:", source_url)
    # 2) fetch text
    article_text = fetch_and_extract_text(source_url) if source_url else ""
    feed_entry_title = None
    if (not article_text) and feedparser:
        try:
            feed = feedparser.parse(get_feed_url_for_topic(topic))
            if feed and getattr(feed, "entries", None):
                entry = feed.entries[0]
                article_text = getattr(entry, "summary", "") or getattr(entry, "title", "") or ""
                if not source_url:
                    source_url = getattr(entry, "link", None)
                feed_entry_title = getattr(entry, "title", None)
                log("regenerate_content_v6: used feed entry as fallback")
        except Exception as e:
            log("feed fallback error", e)
    if len(article_text or "") < MIN_HTML_TEXT_LEN:
        log("article_text too short:", len(article_text or ""))
        title = clean_title(feed_entry_title or None)
        final_html = "<p>Unable to extract sufficient source content for this topic. Skipping publish.</p>"
        return final_html, title, source_url

    # 3) ensure OpenAI is available
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        log("OpenAI not configured - returning basic output")
        title = clean_title(feed_entry_title or None)
        final_html = f"<div class='english-summary'><p>{BS(current_html or '', 'html.parser').get_text()[:800]}</p></div>"
        if source_url:
            final_html += f"<div>Source: <a href='{source_url}' target='_blank'>{source_url}</a></div>"
        return final_html, title, source_url

    client = openai.OpenAI(api_key=api_key)

    # 4) product keyword extraction (explicit physical items)
    kw_prompt = (
        "From the following article content, extract up to 5 concise, physical, purchasable product names in English "
        "(examples: 'mechanical keyboard', 'wireless earbuds'). Output comma-separated only.\n\n"
        f"Article:\n{article_text[:4000]}"
    )
    try:
        resp_kw = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":kw_prompt}], max_tokens=200)
        kw_text = resp_kw.choices[0].message.content
        keywords = [k.strip() for k in re.split(r'[,\n]+', kw_text) if k.strip()]
        log("product keywords:", keywords)
    except Exception as e:
        log("keyword extraction error", e)
        keywords = []

    # 5) Build main article prompt with strict format (HTML-only + JSON block at end)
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

SOURCE:
{article_text[:12000]}
"""
    try:
        art_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":article_prompt}], max_tokens=6000)
        raw_body = art_resp.choices[0].message.content
        log("LLM returned length:", len(raw_body or ""))
    except Exception as e:
        log("openai article generation error", e)
        raw_body = BS(current_html or "", "html.parser").get_text()

    # 6) Extract final JSON block from raw_body (more robust)
    json_meta = {}
    # 1) try fenced ```json { ... } ``` at end
    json_match = re.search(r"```json\s*(\{.*\})\s*```", raw_body, flags=re.S)
    if not json_match:
        # 2) try last { ... } block in the text (balanced braces attempt)
        blocks = re.findall(r"\{(?:[^{}]*|\{[^{}]*\})*\}", raw_body, flags=re.S)
        if blocks:
            # pick the last reasonable-sized block (heuristic)
            for b in reversed(blocks):
                if '"title_ko"' in b or '"product_keywords"' in b:
                    try:
                        json_meta = json.loads(b)
                        raw_body = raw_body.replace(b, "")  # remove json block
                        log("json_meta parsed from fallback block")
                        break
                    except Exception as e:
                        log("fallback json parse failed for block", e)
    else:
        try:
            json_meta = json.loads(json_match.group(1))
            raw_body = raw_body.replace(json_match.group(0), "")
            log("json_meta parsed from fenced block")
        except Exception as e:
            log("json parse error", e)
            json_meta = {}

    # 7) If title absent in json_meta, try feed_entry_title, then ask OpenAI for a short Korean title
    chosen_title = None
    if json_meta.get("title_ko"):
        chosen_title = json_meta.get("title_ko")
        title_source = "json_meta"
    elif feed_entry_title:
        chosen_title = feed_entry_title
        title_source = "feed_entry"
    else:
        # request short Korean title from OpenAI (fallback)
        try:
            t_resp = client.chat.completions.create(model="gpt-4o-mini",
                                                    messages=[{"role":"user","content":"Produce ONLY a concise Korean title (one line) for the following article content:\n\n" + raw_body[:2000]}],
                                                    max_tokens=40)
            suggested = t_resp.choices[0].message.content
            chosen_title = clean_title(suggested)
            title_source = "openai_short"
            log("generated title via OpenAI fallback:", chosen_title)
        except Exception as e:
            log("openai title fallback failed", e)
            chosen_title = clean_title(None)
            title_source = "default"

    log("Title chosen from:", title_source)

    # 8) Post-process body: replace [AD] with ad div, strip markdown headings, convert "Chapter X:" lines to <h3>, wrap paragraphs
    body = raw_body
    body = re.sub(r'\[AD\]', "<div class='ad-placeholder' style='text-align:center;margin:20px 0;color:#999;'>- ADVERTISEMENT -</div>", body, flags=re.I)
    body = re.sub(r'^\s*#{1,6}\s*', '', body, flags=re.M)
    body = re.sub(r'^(Chapter\s+\d+[:\-–]\s*)(.+)$', lambda m: f"<h3>{m.group(2).strip()}</h3>", body, flags=re.I|re.M)

    paragraphs = [p.strip() for p in re.split(r'\n{2,}', body) if p.strip()]
    html_chunks = []
    for p in paragraphs:
        if re.match(r'^\s*<h3', p, flags=re.I) or p.strip().startswith("<div") or p.strip().startswith("<img"):
            html_chunks.append(p)
        else:
            safe = BS(p, "html.parser").get_text()
            html_chunks.append(f"<p>{safe}</p>")
    final_html_body = "\n".join(html_chunks)

    # 9) Replace image placeholders tolerant variants
    for i in range(1, 4):
        patterns = [fr'\[IMAGE_{i}\]', fr'\[IMAGE-{i}\]', fr'\[IMAGE {i}\]', fr'\[image_{i}\]', fr'\[image-{i}\]']
        for pat in patterns:
            if re.search(pat, final_html_body, flags=re.I):
                seed = None
                try:
                    seed = (json_meta.get("product_keywords", [])[i-1]) if json_meta.get("product_keywords") else None
                except:
                    seed = None
                if not seed:
                    seed = topic
                img_url = generate_ai_image(seed)
                img_tag = f"<div style='text-align:center;margin:16px 0;'><img src='{img_url}' alt='{seed}' style='width:100%;max-width:800px;border-radius:8px;'></div>"
                final_html_body = re.sub(pat, img_tag, final_html_body, flags=re.I)

    # 10) Build products_html and cafes_html
    products_html = ""
    cafes_html = ""
    if json_meta.get("product_keywords"):
        products_html = "<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>🛒 Recommended Products</h3>"
        for kw in json_meta.get("product_keywords", [])[:5]:
            enc = quote_plus(kw)
            img = generate_ai_image(kw)
            coupang_link = f"https://www.coupang.com/np/search?component=&q={enc}"
            amazon_link = f"https://www.amazon.com/s?k={enc}"
            # build product block safely
            prod_block = (
                "<div style='text-align:center;margin:18px 0;'>"
                f"<a href='{coupang_link}' target='_blank'><img src='{img}' style='width:80%;max-width:300px;border-radius:8px;'></a>"
                f"<div><b>{BS(kw,'html.parser').get_text()}</b></div>"
                f"<div style='margin-top:6px;'><a href='{coupang_link}' target='_blank' style='color:#e61e25;'>Buy (Coupang)</a> &nbsp;"
                f"<a href='{amazon_link}' target='_blank' style='color:#ff9900;'>Buy (Amazon)</a></div>"
                "</div>"
            )
            products_html += prod_block
        products_html += "</div>"

    if json_meta.get("recommended_cafes"):
        cafes_html = "<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>📍 Recommended Cafes</h3>"
        for cafe in json_meta.get("recommended_cafes", [])[:5]:
            name = cafe.get("name","").strip()
            addr = cafe.get("address","")
            maps = cafe.get("maps_link","")
            note = cafe.get("note","")
            # build address and maps parts separately (avoid nested f-string escapes)
            addr_html = f"<div style='font-size:0.9em;color:#666;'>{addr}</div>" if addr else ""
            maps_html = f"<div><a href='{maps}' target='_blank'>View on map</a></div>" if maps else ""
            note_html = f"<div style='font-size:0.95em;color:#555;margin-top:6px;'>{BS(note,'html.parser').get_text()}</div>" if note else ""
            cafe_block = (
                "<div style='text-align:center;margin:12px 0;'>"
                f"<b>{BS(name,'html.parser').get_text()}</b><br>"
                f"{note_html}"
                f"{addr_html}"
                f"{maps_html}"
                "</div>"
            )
            cafes_html += cafe_block
        cafes_html += "</div>"

    out_html = final_html_body
    if source_url:
        out_html += f"<div style='margin-top:18px;font-size:0.85em;color:#666;'>Source: <a href='{source_url}' target='_blank'>{source_url}</a></div>"
    if cafes_html:
        out_html += cafes_html
    if products_html:
        out_html += products_html

    return out_html, (json_meta.get("title_ko") or chosen_title), source_url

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
