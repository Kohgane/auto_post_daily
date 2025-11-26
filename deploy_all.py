# -*- coding: utf-8 -*-
"""
deploy_all.py — V7.1 (complete)
- Two-step LLM: generate English article first, then Korean polishing
- Bilingual title: EN — natural KO (synthesized from EN)
- Feed-first multi-entry extraction, trafilatura + HTTP fallbacks
- Robust parse of LLM JSON metadata
- Image validation (HTTPS + image content-type), Pollinations generation, Cloudinary fallback via publishers module
- Products/cafes filtering and topic-constrained re-extraction
- WP publish dry-run support (writes out/{slug}.html). APPLY=true to publish.
- Detailed [DBG-*] logging and debug banner in artifacts
Usage:
  - Install dependencies: pip install openai trafilatura feedparser requests beautifulsoup4 lxml html5lib python-slugify fake-useragent
  - Set environment variables (for dry-run, only OPENAI_API_KEY recommended):
      APPLY=false
      OPENAI_API_KEY=...
      CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET (if available)
      WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD (only for APPLY=true)
  - Run: python deploy_all.py
"""
import os
import sys
import time
import re
import json
import random
import traceback
import datetime
from urllib.parse import quote_plus, urlparse
from bs4 import BeautifulSoup as BS
from slugify import slugify

# Optional imports
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except Exception:
    openai = trafilatura = requests = feedparser = UserAgent = None

# -------------------------
# Config
TOPICS = [
    "k-beauty","k-cafe","fashion","book","music","movie",
    "blockchain","economy","it/tech","global_affairs","coffee",
    "photo","travel","health","self_improvement"
]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "8"))
IMAGE_PLACEHOLDERS = ["[IMAGE_1]","[IMAGE_2]","[IMAGE_3]"]

# -------------------------
# Utilities
def log(*args, **kwargs):
    try:
        print("[DBG]", *args, **kwargs)
    except:
        pass

def get_random_header():
    try:
        return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except Exception:
        return {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.google.com/"}

def clean_title(t):
    if not t:
        return "오늘의 뉴스"
    t = re.sub(r'^(Title:|Subject:)\s*', '', t, flags=re.I)
    t = re.sub(r'^[#\s]+', '', t)
    return t.split("\n")[0].replace('"','').replace("'",'').strip()

def sanitize_title_year(title):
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
    except:
        return title

def dedupe_combined_title(title):
    if not title:
        return title
    parts = [p.strip() for p in re.split(r'\s+—\s+|\s+-\s+|\s+–\s+', title) if p.strip()]
    seen = set()
    out = []
    for p in parts:
        key = p.lower()
        if key not in seen:
            out.append(p)
            seen.add(key)
    return ' — '.join(out) if out else title

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    day_index = int((time.time() + offset*86400) / 86400)
    idx = day_index % len(TOPICS)
    log("[DBG-TOPIC] ts=", int(time.time()), "offset=", offset, "idx=", idx, "topic=", TOPICS[idx])
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    q = quote_plus(f"{topic} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# -------------------------
# Feed extraction
def fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES):
    if not feedparser:
        log("[DBG-FEED] feedparser not available")
        return []
    try:
        f = feedparser.parse(get_feed_url_for_topic(topic))
        entries = getattr(f, "entries", [])[:max_entries]
        log("[DBG-FEED] entries fetched:", len(entries))
        return entries
    except Exception as e:
        log("[DBG-FEED] parse error", e)
        return []

def fetch_and_extract_text(item):
    """
    item: feed entry object or URL string
    returns: text, used_url, meta dict (og_image, source_title)
    """
    meta = {"og_image": None, "source_title": None}
    entry = None
    url = None
    if hasattr(item, "get"):
        entry = item
        url = getattr(entry, "link", None) or getattr(entry, "id", None)
        meta["source_title"] = getattr(entry, "title", None)
        summary = getattr(entry, "summary", None) or ""
        if summary and len(BS(summary, "html.parser").get_text()) > 200:
            txt = BS(summary, "html.parser").get_text(separator="\n", strip=True)
            log("[DBG-EXTRACT] using entry.summary len=", len(txt))
            return txt, url, meta
    if isinstance(item, str):
        url = item
    if not url:
        return "", None, meta
    # trafilatura
    if trafilatura:
        try:
            raw = trafilatura.fetch_url(url, timeout=20)
            if raw:
                txt = trafilatura.extract(raw, include_comments=False)
                if txt and len(txt) > 200:
                    try:
                        soup = BS(raw, "html.parser")
                        og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                        if og and og.get("content"):
                            meta["og_image"] = og.get("content")
                    except:
                        pass
                    log("[DBG-EXTRACT] trafilatura len=", len(txt))
                    return txt, url, meta
        except Exception as e:
            log("[DBG-EXTRACT] trafilatura error", e)
    # HTTP fallback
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
                log("[DBG-EXTRACT] article/main len=", len(txt))
                return txt, url, meta
            ps = [p.get_text() for p in soup.find_all("p")]
            if ps:
                text = "\n\n".join(ps)
                log("[DBG-EXTRACT] p-tags len=", len(text))
                return text, url, meta
    except Exception as e:
        log("[DBG-EXTRACT] http error", e)
    # last resort: entry title
    if entry:
        title_text = getattr(entry, "title", "") or ""
        return title_text, url, meta
    return "", url, meta

# -------------------------
# Image helpers
def validate_image_url(url, timeout=8):
    """
    Return (True, content_type) if reachable and content-type image AND URL scheme is https.
    """
    if not url:
        return False, None
    try:
        # HEAD then GET fallback
        try:
            h = requests.head(url, timeout=timeout, headers=get_random_header(), allow_redirects=True)
            if h.status_code == 200:
                ct = h.headers.get("content-type","")
                scheme = url.split(":",1)[0].lower() if ":" in url else ""
                if ct and ct.startswith("image") and scheme == "https":
                    return True, ct
        except Exception:
            pass
        g = requests.get(url, timeout=timeout, headers=get_random_header(), stream=True)
        if g.status_code == 200:
            ct = g.headers.get("content-type","")
            scheme = url.split(":",1)[0].lower() if ":" in url else ""
            if ct and ct.startswith("image") and scheme == "https":
                return True, ct
    except Exception as e:
        log("[DBG-IMG] validate error", e, "url=", url)
    return False, None

def generate_ai_image(prompt_text):
    safe = quote_plus(prompt_text)
    return f"https://image.pollinations.ai/prompt/{safe}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

def safe_image_tag(url, alt, link_target=None):
    ok, _ = validate_image_url(url)
    if ok:
        tgt = link_target or url or "#"
        return f"<div style='text-align:center;margin:16px 0;'><a href='{tgt}' target='_blank' rel='noopener noreferrer'><img src='{url}' alt='{alt}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"
    # cloudinary fallback via publisher helper
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud_url = cloudinary_upload_if_configured(url, r_content=None)
        if cloud_url:
            ok2, _ = validate_image_url(cloud_url)
            if ok2:
                tgt = link_target or cloud_url or "#"
                return f"<div style='text-align:center;margin:16px 0;'><a href='{tgt}' target='_blank' rel='noopener noreferrer'><img src='{cloud_url}' alt='{alt}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"
    except Exception:
        pass
    return None

def make_images_absolute(html, source_url=None):
    if not html or not source_url:
        return html
    try:
        parsed = urlparse(source_url)
        origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""
        soup = BS(html, "html.parser")
        for img in soup.find_all("img"):
            src = img.get("src") or ""
            if src.startswith("//"):
                img['src'] = parsed.scheme + ":" + src
            elif src.startswith("/"):
                img['src'] = origin + src
            if img.get("src","").startswith("http://"):
                img['src'] = img['src'].replace("http://","https://",1)
        return str(soup)
    except Exception as e:
        log("[DBG-IMG] make_images_absolute error", e)
        return html

# -------------------------
# LLM helpers & product extraction
def extract_product_keywords_from_text(article_text):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return []
    try:
        prompt = ("From the following article text, extract up to 5 concise, physical purchasable product keywords in English "
                  "(examples: 'wireless earbuds', 'running shoes'). Output comma-separated only.\n\n" + article_text[:4000])
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        kw_text = resp.choices[0].message.content
        kw_list = [k.strip() for k in re.split(r'[,\n]+', kw_text) if k.strip()]
        log("[DBG-PROD] extracted:", kw_list)
        return kw_list
    except Exception as e:
        log("[DBG-PROD] extract error", e)
        return []

def reextract_products_with_topic_constraint(content_text, topic):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return []
    try:
        prompt = (f"From the content below, extract up to 5 physical purchasable product keywords strictly relevant to '{topic}'. "
                  "Return comma-separated English keywords only.\n\nContent:\n" + content_text[:3500])
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        kw_text = resp.choices[0].message.content
        kws = [k.strip() for k in re.split(r'[,\n]+', kw_text) if k.strip()]
        log("[DBG-PROD] re-extracted:", kws)
        return kws
    except Exception as e:
        log("[DBG-PROD] reextract error", e)
        return []

def polish_korean_section(korean_html_fragment):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return korean_html_fragment
    try:
        prompt = ("다음 한국어 본문을 자연스럽고 친근한 블로거 말투(~해요)로 다듬어 주세요. "
                  "문장 흐름을 자연스럽게 하고 불필요한 직역투를 제거하세요. 출력은 HTML(<p>..</p>)로만 해주세요.\n\n" + korean_html_fragment)
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=800)
        polished = resp.choices[0].message.content.replace("```","")
        log("[DBG-POLISH] len=", len(polished))
        return polished
    except Exception as e:
        log("[DBG-POLISH] error", e)
        return korean_html_fragment

# -------------------------
# Parse LLM output (robust JSON parse and HTML cleanup)
def parse_llm_output(raw_body, topic, fallback_source_url, fallback_meta):
    if not raw_body:
        raw_body = ""
    json_meta = {}
    # fenced JSON extraction
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw_body, flags=re.S)
    if m:
        try:
            json_meta = json.loads(m.group(1))
            raw_body = raw_body.replace(m.group(0), "")
            log("[DBG-LLM] json_meta parsed (fenced)")
        except Exception as e:
            log("[DBG-LLM] json parse fenced error", e)
            json_meta = {}
    else:
        # last {...} block search
        blocks = re.findall(r"\{(?:[^{}]|\{[^{}]*\})*\}", raw_body, flags=re.S)
        for b in reversed(blocks):
            if '"product_keywords"' in b or '"recommended_cafes"' in b or '"title_ko"' in b:
                try:
                    json_meta = json.loads(b)
                    raw_body = raw_body.replace(b, "")
                    log("[DBG-LLM] json_meta parsed (loose)")
                    break
                except Exception:
                    continue

    # html cleanup: AD, headings, paragraphs
    body = re.sub(r'\[AD\]', "<div class='ad' style='text-align:center;margin:20px 0;color:#999;'>- AD -</div>", raw_body, flags=re.I)
    body = re.sub(r'^\s*#{1,6}\s*', '', body, flags=re.M)
    body = re.sub(r'^(Chapter\s+\d+[:\-–]\s*)(.+)$', lambda m: "<h3>" + m.group(2).strip() + "</h3>", body, flags=re.I|re.M)
    paragraphs = [p.strip() for p in re.split(r'\n{2,}', body) if p.strip()]
    chunks = []
    for p in paragraphs:
        if re.match(r'^\s*<h3', p, flags=re.I) or p.strip().startswith("<div") or p.strip().startswith("<img"):
            chunks.append(p)
        else:
            safe = BS(p, "html.parser").get_text()
            chunks.append("<p>" + safe + "</p>")
    final_html_body = "\n".join(chunks)

    # image placeholders: try candidate images -> Pollinations -> Cloudinary
    for i in range(1,4):
        patterns = [fr'\[IMAGE_{i}\]', fr'\[IMAGE-{i}\]', fr'\[IMAGE {i}\]', fr'\[image_{i}\]', fr'\[image-{i}\]']
        for pat in patterns:
            if re.search(pat, final_html_body, flags=re.I):
                seed = None
                try:
                    seed = (json_meta.get("product_keywords", [])[i-1]) if json_meta.get("product_keywords") else None
                except Exception:
                    seed = None
                if not seed:
                    seed = topic
                cand_urls = []
                if json_meta.get("product_images") and len(json_meta.get("product_images")) >= i:
                    cand_urls.append(json_meta["product_images"][i-1])
                if fallback_meta and fallback_meta.get("og_image"):
                    cand_urls.append(fallback_meta.get("og_image"))
                img_tag = None
                for cand in cand_urls:
                    if not cand: continue
                    tag = safe_image_tag(cand, seed, link_target=fallback_source_url or cand)
                    if tag:
                        img_tag = tag
                        log("[DBG-IMG] used candidate image", cand)
                        break
                if not img_tag:
                    gen = generate_ai_image(seed)
                    tag = safe_image_tag(gen, seed, link_target=fallback_source_url or gen)
                    if tag:
                        img_tag = tag
                        log("[DBG-IMG] used generated image", gen)
                    else:
                        img_tag = f"<div style='text-align:center;margin:16px 0;'><a href='{fallback_source_url or gen}' target='_blank' rel='noopener noreferrer'><img src='{gen}' alt='{seed}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"
                        log("[DBG-IMG] embedded unvalidated gen image", gen)
                final_html_body = re.sub(pat, img_tag, final_html_body, flags=re.I)

    # products HTML (filter and possibly re-extract)
    products_html = ""
    product_keywords = json_meta.get("product_keywords", []) if isinstance(json_meta.get("product_keywords", []), list) else []
    # topic-aware filtering
    t_lower = topic.lower()
    fashion_tokens = ["shoe","shoes","boot","boots","sneaker","sneakers","dress","coat","jacket","jean","jeans","bag","handbag","purse","belt","hat","shirt","pants","trouser","skirt"]
    filtered = []
    for kw in product_keywords:
        k = kw.lower()
        if t_lower in ["fashion","k-beauty"]:
            if any(tok in k for tok in fashion_tokens) or t_lower in k:
                filtered.append(kw)
        else:
            if any(x in k for x in ["earbud","headphone","camera","monitor","keyboard","mattress","blender"]):
                filtered.append(kw)
    if not filtered and product_keywords:
        # re-extract with topic constraint
        re_kw = reextract_products_with_topic_constraint(BS(final_html_body, "html.parser").get_text(), topic)
        if re_kw:
            filtered = re_kw
            log("[DBG-PROD] re-extracted:", filtered)
        else:
            filtered = product_keywords[:3]
            log("[DBG-PROD] fallback to top-3:", filtered)
    if filtered:
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>🛒 Recommended Products</h3>"]
        for kw in filtered[:5]:
            enc = quote_plus(kw)
            img = generate_ai_image(kw)
            coupang = f"https://www.coupang.com/np/search?component=&q={enc}"
            amazon = f"https://www.amazon.com/s?k={enc}"
            parts.append("<div style='text-align:center;margin:18px 0;'>")
            parts.append(f"<a href='{coupang}' target='_blank' rel='noopener noreferrer'><img src='{img}' style='width:80%;max-width:300px;border-radius:8px;'></a>")
            parts.append("<div><b>" + BS(kw, "html.parser").get_text() + "</b></div>")
            parts.append("<div style='margin-top:6px;'><a href='" + coupang + "' target='_blank' rel='noopener noreferrer' style='color:#e61e25;'>Buy (Coupang)</a> &nbsp;<a href='" + amazon + "' target='_blank' rel='noopener noreferrer' style='color:#ff9900;'>Buy (Amazon)</a></div>")
            parts.append("</div>")
        parts.append("</div>")
        products_html = "\n".join(parts)

    # cafes_html (robust)
    cafes_html = ""
    if json_meta.get("recommended_cafes"):
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>📍 Recommended Cafes</h3>"]
        for cafe in json_meta.get("recommended_cafes", [])[:5]:
            try:
                if isinstance(cafe, str):
                    name = cafe.strip(); addr = ""; maps = ""; note = ""
                elif isinstance(cafe, dict):
                    name = cafe.get("name","").strip(); addr = cafe.get("address",""); maps = cafe.get("maps_link",""); note = cafe.get("note","")
                else:
                    name = str(cafe); addr = maps = note = ""
                parts.append("<div style='text-align:center;margin:12px 0;'>")
                parts.append("<b>" + BS(name, "html.parser").get_text() + "</b><br>")
                if note:
                    parts.append("<div style='font-size:0.95em;color:#555;margin-top:6px;'>" + BS(note,"html.parser").get_text() + "</div>")
                if addr:
                    parts.append("<div style='font-size:0.9em;color:#666;'>" + addr + "</div>")
                if maps:
                    parts.append("<div><a href='" + maps + "' target='_blank' rel='noopener noreferrer'>View on map</a></div>")
                parts.append("</div>")
            except Exception as e:
                log("[DBG-CAFE] cafe parse error", e, "item=", cafe)
                continue
        parts.append("</div>")
        cafes_html = "\n".join(parts)

    final_title = json_meta.get("title_ko") if isinstance(json_meta.get("title_ko"), str) else None

    # Polish Korean if present
    try:
        if re.search(r'[\uac00-\ud7a3]', final_html_body):
            final_html_body = polish_korean_section(final_html_body)
    except Exception as e:
        log("[DBG-POLISH] exception", e)

    return final_html_body, final_title, json_meta, cafes_html, products_html

# -------------------------
# Fallback generator (headlines -> article)
def fallback_generate_by_topic(topic, feed_titles):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        s = "Generated summary for topic: " + topic + "\n\n"
        for t in feed_titles[:5]:
            s += "- " + t + "\n"
        s += "\nAuto-generated due to missing source."
        return s
    try:
        prompt = ("Using the following topic and headlines, write a detailed blog article (English summary + Korean deep-dive). "
                  "Insert placeholders [IMAGE_1],[IMAGE_2],[IMAGE_3] and include a final JSON block with product_keywords and recommended_cafes. "
                  "Tone: friendly professional.\n\nHeadlines:\n" + "\n".join(feed_titles[:8]) + "\n\nTopic: " + topic)
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=4500)
        return resp.choices[0].message.content
    except Exception as e:
        log("[DBG-FALLBACK] error", e)
        return "Auto-generated summary for " + topic

# -------------------------
# Title synthesis: EN (feed) + natural KO
def synthesize_bilingual_title(feed_entries, en_body_html, topic, json_ko=None):
    # EN title: prefer feed entry title
    en_title = None
    for e in (feed_entries or []):
        t = getattr(e, "title", None)
        if t:
            en_title = BS(t, "html.parser").get_text().strip()
            break
    # if none, try generate short en title from en_body_html
    api_key = os.getenv("OPENAI_API_KEY")
    if not en_title and api_key and openai and en_body_html:
        try:
            client = openai.OpenAI(api_key=api_key)
            prompt = "Give a concise English headline (short) for this article content:"
            resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt + "\n\n" + BS(en_body_html,'html.parser').get_text()[:2000]}], max_tokens=32)
            en_title = resp.choices[0].message.content.strip()
            log("[DBG-TITLE] generated English title")
        except Exception as e:
            log("[DBG-TITLE] en gen error", e)
    if not en_title:
        en_title = "Today's News"

    # KO title: prefer json_ko if provided; else generate natural KO from en_title
    ko_title = json_ko if json_ko else None
    if not ko_title and api_key and openai:
        try:
            client = openai.OpenAI(api_key=api_key)
            prompt2 = (f"Given this English headline:\n\n{en_title}\n\nCreate a natural, attractive Korean headline suitable for a blog post (do NOT translate literally; make it sound like a Korean blogger's headline, ~해요 tone). One short line only.")
            resp2 = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt2}], max_tokens=32)
            ko_title = clean_title(resp2.choices[0].message.content)
            log("[DBG-TITLE] generated Korean title")
        except Exception as e:
            log("[DBG-TITLE] ko gen error", e)
    if not ko_title:
        ko_title = clean_title(en_title)

    combined = f"{en_title} — {ko_title}"
    combined = dedupe_combined_title(combined)
    combined = sanitize_title_year(combined)
    return combined, en_title, ko_title

# -------------------------
# Pre-publish debug
def pre_publish_debug(title, html):
    try:
        txt = BS(html, "html.parser").get_text()[:1000].strip()
        log("[DBG-PRE] Title:", title)
        log("[DBG-PRE] Text snippet:", txt[:400].replace("\n"," "))
        img_count = len(BS(html, "html.parser").find_all("img"))
        log("[DBG-PRE] Images found:", img_count)
        if not txt or len(txt) < 200:
            log("[DBG-PRE] WARNING: content length small:", len(txt))
        return True
    except Exception as e:
        log("[DBG-PRE] debug error", e)
        return True

# -------------------------
# Main orchestration
def main():
    errors = []
    logs = []
    wp_link = blog_link = "-"
    final_title = "N/A"
    print("!!! deploy_all.py V7.1 STARTED !!!")
    try:
        env_cat = os.getenv("CATEGORY", "auto").strip()
        topic = today_topic() if env_cat == "auto" else (env_cat if env_cat in TOPICS else today_topic())
        logs.append(f"Topic: {topic}")

        try:
            from content.generators import build_post
            post = build_post(topic, {}) or {}
        except Exception:
            post = {"title":"", "html":""}

        # gather feed entries
        feed_entries = fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES)
        candidates = []
        feed_titles = []
        for e in feed_entries:
            try:
                txt, url, meta = fetch_and_extract_text(e)
                if txt:
                    candidates.append((len(txt), txt, url, meta))
                feed_titles.append(getattr(e, "title", "") or "")
            except Exception as ex:
                log("[DBG-FEED] entry extract exception", ex)

        # anchors in stub
        try:
            soup = BS(post.get("html","") or "", "html.parser")
            anchors = [a['href'] for a in soup.find_all("a", href=True) if a['href'].startswith("http")]
            for a in anchors[:3]:
                try:
                    txt, url, meta = fetch_and_extract_text(a)
                    if txt:
                        candidates.append((len(txt), txt, url, meta))
                except:
                    pass
        except Exception:
            pass

        candidates.sort(reverse=True, key=lambda x: x[0])
        best_len = best_text = best_url = best_meta = None
        if candidates:
            best_len, best_text, best_url, best_meta = candidates[0]
            log("[DBG-CAND] best_len=", best_len, "best_url=", best_url)
        else:
            log("[DBG-CAND] no candidates found")

        source_insufficient = False
        if not best_text or (best_len or 0) < MIN_HTML_TEXT_LEN:
            source_insufficient = True
            log("[DBG-CAND] source insufficient: best_len=", best_len, "MIN=", MIN_HTML_TEXT_LEN)

        # Two-step LLM generation if needed
        used_source = None
        raw_body = ""
        json_meta = {}
        en_raw = ""
        if source_insufficient:
            raw_body = fallback_generate_by_topic(topic, feed_titles)
            used_source = None
            log("[DBG-FALLBACK] used fallback generation")
        else:
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and openai:
                client = openai.OpenAI(api_key=api_key)
                # 1) EN article generation
                en_prompt = (
                    "You are an expert content writer. Using the SOURCE material, write a detailed English article HTML fragment. "
                    "STRICT: Output only HTML fragments (no markdown). Insert EXACT placeholders [IMAGE_1],[IMAGE_2],[IMAGE_3]. "
                    "Insert [AD] where ads should appear. At the VERY END include a JSON object in fenced ```json ... ``` containing only: {\"product_keywords\": [...], \"recommended_cafes\": [...]}."
                    "Make the English section long and rich. SOURCE_START\n" + (best_text[:12000] if best_text else "") + "\nSOURCE_END"
                )
                try:
                    art_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":en_prompt}], max_tokens=6000)
                    en_raw = art_resp.choices[0].message.content or ""
                    log("[DBG-LLM] EN article length:", len(en_raw or ""))
                except Exception as e:
                    log("[DBG-LLM] EN generation failed", e)
                    en_raw = best_text or ""
                # extract JSON from en_raw
                m = re.search(r"```json\s*(\{.*?\})\s*```", en_raw, flags=re.S)
                if m:
                    try:
                        json_meta = json.loads(m.group(1))
                        en_raw = en_raw.replace(m.group(0), "")
                        log("[DBG-LLM] json_meta from EN")
                    except Exception as e:
                        log("[DBG-LLM] json parse EN error", e)
                        json_meta = {}
                # 2) KO generation from EN
                ko_html = ""
                try:
                    ko_prompt = ("Translate and rewrite the following English article into natural, friendly Korean blog style (~해요). "
                                 "Preserve meaning; output only HTML paragraphs (<p>...</p>). EN_START\n" + en_raw[:14000] + "\nEN_END")
                    ko_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}], max_tokens=2500)
                    ko_html = ko_resp.choices[0].message.content or ""
                    log("[DBG-LLM] KO length:", len(ko_html or ""))
                except Exception as e:
                    log("[DBG-LLM] KO generation failed", e)
                    ko_html = ""
                # compose raw_body
                raw_body = en_raw + ("\n\n" + ko_html if ko_html else "")
                used_source = best_url
            else:
                raw_body = best_text or ""
                used_source = best_url

        # Parse LLM output into HTML body, title_ko, metadata
        final_body, title_from_json, parsed_json, cafes_html, products_html = parse_llm_output(raw_body, topic, used_source, best_meta or {})
        # Merge parsed_json into json_meta precedence
        for k, v in (parsed_json or {}).items():
            json_meta.setdefault(k, v)

        # Synthesize bilingual title (EN from feed or generated; KO prefers json title_ko or generated from EN)
        combined_title, en_title, ko_title = synthesize_bilingual_title(feed_entries, en_raw or final_body, topic, json_ko=title_from_json)
        final_title = combined_title or "오늘의 뉴스"

        # Compose hero image (prefer best_meta og > parsed meta og > generate)
        hero_img = None
        if best_meta and best_meta.get("og_image"):
            hero_img = best_meta.get("og_image")
        if not hero_img and parsed_json.get("product_images"):
            # use first product image if exists
            prod_imgs = parsed_json.get("product_images") if isinstance(parsed_json.get("product_images"), list) else []
            if prod_imgs:
                hero_img = prod_imgs[0]
        if used_source:
            try:
                r = requests.get(used_source, headers=get_random_header(), timeout=10)
                if r.status_code == 200:
                    soup = BS(r.text, "html.parser")
                    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                    if og and og.get("content"):
                        hero_img = hero_img or og.get("content")
            except Exception:
                pass
        if not hero_img:
            hero_img = generate_ai_image(topic)
        ok, _ = validate_image_url(hero_img)
        if not ok:
            # try generate or cloud fallback via publisher later
            hero_img = generate_ai_image(topic)

        hero_link = used_source or best_url or "#"
        hero_html = f"<div style='margin-bottom:20px;'><a href='{hero_link}' target='_blank' rel='noopener noreferrer'><img src='{hero_img}' alt='hero' style='width:100%;border-radius:12px;'></a></div>"

        post_html = hero_html + final_body
        if cafes_html:
            post_html += cafes_html
        if products_html:
            post_html += products_html
        if used_source:
            post_html += f"<div style='margin-top:10px;font-size:0.85em;color:#666;'>Source: <a href='{used_source}' target='_blank' rel='noopener noreferrer'>{used_source}</a></div>"

        # make images absolute and ensure https
        post_html = make_images_absolute(post_html, used_source or best_url)

        # HTML sanitization if available
        try:
            from utils.html_sanitize import strip_scripts
            post_html = strip_scripts(post_html)
        except Exception:
            pass

        # Debug artifact
        final_title = sanitize_title_year(final_title)
        slug = slugify(final_title, allow_unicode=True)[:120]
        dbg_banner = ("<div style='border:2px solid #888;padding:8px;margin-bottom:12px;background:#f7f7f7;'>"
                      f"Topic: {topic}<br>Source insufficient: {source_insufficient}<br>Used source: {used_source or best_url or 'None'}<br>Title: {final_title}</div>")
        out_html = dbg_banner + post_html

        # Write artifact (dry-run)
        out_dir = "out"; os.makedirs(out_dir, exist_ok=True)
        filename = os.path.join(out_dir, f"{slug or 'post'}.html")
        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"<!-- Title: {final_title} -->\n")
            f.write(out_html)
        logs.append("Generated artifact: " + filename)
        pre_publish_debug(final_title, out_html)

        # Publish if APPLY=true
        apply_flag = os.getenv("APPLY","false").lower() == "true"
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
                    res = wp_publish(wp_site, wp_user, wp_app, final_title, out_html, hero_image_url=hero_img, slug=slug, categories=cat_ids)
                    wp_link = res.get("link","-")
                    logs.append("WP: " + wp_link)
            except Exception as e:
                errors.append("WP publish error: " + str(e)); logs.append(traceback.format_exc())
            try:
                bid = os.getenv("BLOGGER_BLOG_ID")
                if bid:
                    from publishers.blogger_v3 import publish as blogger_publish
                    res = blogger_publish(bid, final_title, out_html, is_draft=False, labels=[topic])
                    blog_link = res.get("url","-")
                    logs.append("Blog: " + blog_link)
            except Exception as e:
                errors.append("Blog publish error: " + str(e)); logs.append(traceback.format_exc())

    except Exception:
        errors.append("Crash"); logs.append(traceback.format_exc())
    finally:
        ok = len(errors) == 0
        msg = ["✅ Success" if ok else "❌ Fail", f"Title: {final_title if final_title else 'N/A'}", f"WP: {wp_link}", f"Blog: {blog_link}", "\n--- Logs ---"] + logs[-40:]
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
