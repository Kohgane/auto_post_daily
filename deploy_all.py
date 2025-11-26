# -*- coding: utf-8 -*-
"""
deploy_all.py — V7.2: Improved robustness
- Fix title duplication by enforcing EN-first then KO-from-EN flow
- Stronger en_raw validation and forced regeneration if insufficient
- Always upload embedded images to Cloudinary (if configured) to ensure display
- Product re-extraction when topic mismatch
- More detailed debug logging
Usage:
  - Dry-run: APPLY=false OPENAI_API_KEY=... python deploy_all.py
  - Publish: set APPLY=true and configure WP_* env vars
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

# Optional libs
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except Exception:
    openai = trafilatura = requests = feedparser = UserAgent = None

# Config
TOPICS = [
    "k-beauty","k-cafe","fashion","book","music","movie",
    "blockchain","economy","it/tech","global_affairs","coffee",
    "photo","travel","health","self_improvement"
]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "8"))
IMAGE_PLACEHOLDERS = ["[IMAGE_1]","[IMAGE_2]","[IMAGE_3]"]

def log(*args, **kwargs):
    try:
        print("[DBG]", *args, **kwargs)
    except:
        pass

def get_random_header():
    try:
        return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except Exception:
        return {"User-Agent": "Mozilla/5.0", "Referer": "https://www.google.com/"}

# Title utilities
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
    seen = set(); out=[]
    for p in parts:
        k = p.lower()
        if k not in seen:
            out.append(p); seen.add(k)
    return ' — '.join(out) if out else title

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    day_index = int((time.time() + offset*86400) / 86400)
    idx = day_index % len(TOPICS)
    log("Rotation debug:", int(time.time()), "offset_days=", offset, "idx=", idx, "topic=", TOPICS[idx])
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    q = quote_plus(f"{topic} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# Feed extraction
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

def fetch_and_extract_text(item):
    meta = {"og_image": None, "source_title": None}
    entry = None; url = None
    if hasattr(item, "get"):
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
                    log("trafilatura extracted len=", len(txt))
                    return txt, url, meta
        except Exception as e:
            log("trafilatura error", e)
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
                log("Extracted p-tags len=", len(text))
                return text, url, meta
    except Exception as e:
        log("HTTP fetch error", e)
    if entry:
        title_text = getattr(entry, "title", "") or ""
        return title_text, url, meta
    return "", url, meta

# Image handling: validate -> Cloudinary upload if needed -> return reliable https URL
def validate_image_url(url, timeout=8):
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
        log("validate_image_url error", e, "url=", url)
    return False, None

def generate_ai_image(prompt_text):
    safe = quote_plus(prompt_text)
    return f"https://image.pollinations.ai/prompt/{safe}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

# Upload image to Cloudinary (via publishers helper) and return secure URL if available
def ensure_uploaded_image_url(url):
    """
    Validate URL; if valid https image, return as-is.
    Else try Cloudinary upload (publisher helper). If cloud returned, return that.
    Else return None.
    """
    ok, _ = validate_image_url(url)
    if ok:
        return url
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud = cloudinary_upload_if_configured(url, r_content=None)
        if cloud:
            ok2, _ = validate_image_url(cloud)
            if ok2:
                return cloud
    except Exception as e:
        log("ensure_uploaded_image_url cloud error", e)
    return None

def safe_image_tag_with_upload(url, alt, source_link=None):
    """
    Ensure an https-accessible image URL (prefer original if valid; else cloud) and return clickable HTML tag
    """
    final_url = ensure_uploaded_image_url(url)
    if final_url:
        tgt = source_link or final_url or "#"
        return f"<div style='text-align:center;margin:16px 0;'><a href='{tgt}' target='_blank' rel='noopener noreferrer'><img src='{final_url}' alt='{alt}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"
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
        log("make_images_absolute error", e)
        return html

# LLM helpers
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
        log("extracted product keywords:", kw_list)
        return kw_list
    except Exception as e:
        log("product extraction error", e)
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
        log("re-extracted product keywords:", kws)
        return kws
    except Exception as e:
        log("reextract error", e)
        return []

def polish_korean_section(korean_html_fragment):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return korean_html_fragment
    try:
        prompt = ("다음 한국어 본문을 자연스럽고 친근한 블로거 말투(~해요)로 다듬어 주세요. 문장 흐름을 자연스럽게 하고 불필요한 직역투를 제거하세요. "
                  "원문 의미를 바꾸지 말고, 출력은 HTML(<p>...</p>)만 허용하세요.\n\n" + korean_html_fragment)
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=800)
        polished = resp.choices[0].message.content.replace("```","")
        log("polished Korean length:", len(polished))
        return polished
    except Exception as e:
        log("polish_korean_section error", e)
        return korean_html_fragment

# Parse LLM output
def parse_llm_output(raw_body, topic, fallback_source_url, fallback_meta):
    if not raw_body:
        raw_body = ""
    json_meta = {}
    # Extract JSON block
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw_body, flags=re.S)
    if m:
        try:
            json_meta = json.loads(m.group(1))
            raw_body = raw_body.replace(m.group(0), "")
            log("json_meta parsed (fenced)")
        except Exception as e:
            log("json parse error (fenced)", e)
            json_meta = {}
    else:
        blocks = re.findall(r"\{(?:[^{}]|\{[^{}]*\})*\}", raw_body, flags=re.S)
        for b in reversed(blocks):
            if '"product_keywords"' in b or '"recommended_cafes"' in b:
                try:
                    json_meta = json.loads(b)
                    raw_body = raw_body.replace(b, "")
                    log("json_meta parsed (loose)")
                    break
                except Exception:
                    continue

    # Wrap paragraphs
    body = re.sub(r'\[AD\]', "<div class='ad-placeholder' style='text-align:center;margin:20px 0;color:#999;'>- AD -</div>", raw_body, flags=re.I)
    body = re.sub(r'^\s*#{1,6}\s*', '', body, flags=re.M)
    body = re.sub(r'^(Chapter\s+\d+[:\-–]\s*)(.+)$', lambda m: "<h3>" + m.group(2).strip() + "</h3>", body, flags=re.I|re.M)
    paragraphs = [p.strip() for p in re.split(r'\n{2,}', body) if p.strip()]
    final_html_body = "\n".join([p if (p.strip().startswith("<h3") or p.strip().startswith("<div") or p.strip().startswith("<img")) else "<p>" + BS(p, "html.parser").get_text() + "</p>" for p in paragraphs])

    # Replace image placeholders and ensure cloud-hosted images
    for i in range(1,4):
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
                cand_urls = []
                if json_meta.get("product_images") and len(json_meta.get("product_images")) >= i:
                    cand_urls.append(json_meta["product_images"][i-1])
                if fallback_meta and fallback_meta.get("og_image"):
                    cand_urls.append(fallback_meta.get("og_image"))
                img_tag = None
                for cand in cand_urls:
                    if not cand: continue
                    final_img = ensure_uploaded_image_url(cand)
                    if final_img:
                        img_tag = f"<div style='text-align:center;margin:16px 0;'><a href='{fallback_source_url or final_img}' target='_blank' rel='noopener noreferrer'><img src='{final_img}' alt='{seed}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"
                        log("used candidate image (after upload check):", final_img)
                        break
                if not img_tag:
                    gen = generate_ai_image(seed)
                    final_gen = ensure_uploaded_image_url(gen) or gen
                    img_tag = f"<div style='text-align:center;margin:16px 0;'><a href='{fallback_source_url or final_gen}' target='_blank' rel='noopener noreferrer'><img src='{final_gen}' alt='{seed}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"
                    log("used generated image (possibly uploaded):", final_gen)
                final_html_body = re.sub(pat, img_tag, final_html_body, flags=re.I)

    # Products: topic filter and re-extract if needed
    products_html = ""
    if json_meta.get("product_keywords"):
        filtered = []
        t_lower = topic.lower()
        fashion_tokens = ["shoe","shoes","boot","boots","sneaker","sneakers","dress","coat","jacket","jean","jeans","bag","handbag","purse","belt","hat","shirt","pants","trouser","skirt"]
        for kw in json_meta.get("product_keywords", []):
            k = kw.lower()
            if t_lower in ["fashion","k-beauty"]:
                if any(tok in k for tok in fashion_tokens) or t_lower in k:
                    filtered.append(kw)
            else:
                if any(x in k for x in ["earbud","headphone","camera","monitor","keyboard","mattress","blender"]):
                    filtered.append(kw)
        if not filtered:
            reex = reextract_products_with_topic_constraint(BS(final_html_body, "html.parser").get_text(), topic)
            if reex:
                filtered = reex
                log("product re-extraction succeeded:", filtered)
            else:
                filtered = json_meta.get("product_keywords", [])[:3]
                log("product filtering fallback to top-3", filtered)
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>🛒 Recommended Products</h3>"]
        for kw in filtered[:5]:
            enc = quote_plus(kw)
            img = ensure_uploaded_image_url(generate_ai_image(kw)) or generate_ai_image(kw)
            coupang = f"https://www.coupang.com/np/search?component=&q={enc}"
            amazon = f"https://www.amazon.com/s?k={enc}"
            parts.append("<div style='text-align:center;margin:18px 0;'>")
            parts.append(f"<a href='{coupang}' target='_blank' rel='noopener noreferrer'><img src='{img}' style='width:80%;max-width:300px;border-radius:8px;'></a>")
            parts.append("<div><b>" + BS(kw, "html.parser").get_text() + "</b></div>")
            parts.append("<div style='margin-top:6px;'><a href='" + coupang + "' target='_blank' rel='noopener noreferrer' style='color:#e61e25;'>Buy (Coupang)</a> &nbsp;<a href='" + amazon + "' target='_blank' rel='noopener noreferrer' style='color:#ff9900;'>Buy (Amazon)</a></div>")
            parts.append("</div>")
        parts.append("</div>")
        products_html = "\n".join(parts)

    # Cafes section (robust)
    cafes_html = ""
    if json_meta.get("recommended_cafes"):
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>📍 Recommended Cafes</h3>"]
        for cafe in json_meta.get("recommended_cafes", [])[:5]:
            try:
                if isinstance(cafe, str):
                    name = cafe.strip(); addr = maps = note = ""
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
                log("cafe parse error", e, "item=", cafe)
                continue
        parts.append("</div>")
        cafes_html = "\n".join(parts)

    return final_html_body, json_meta.get("title_ko") if json_meta.get("title_ko") else None, json_meta, cafes_html, products_html

# Fallback article generation
def fallback_generate_by_topic(topic, feed_titles):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        header = "Generated summary for topic: " + topic + "\n\n"
        for t in feed_titles[:5]:
            header += "- " + t + "\n"
        header += "\nAuto-generated due to missing source."
        return header
    try:
        prompt = ("Using the following topic and headlines, write a detailed English blog article (HTML fragments). "
                  "Insert placeholders [IMAGE_1],[IMAGE_2],[IMAGE_3] and include a JSON block at end with product_keywords and recommended_cafes. "
                  "Tone: professional yet friendly.\n\nHeadlines:\n" + "\n".join(feed_titles[:8]) + "\n\nTopic: " + topic)
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=4500)
        return resp.choices[0].message.content
    except Exception as e:
        log("fallback generation error", e)
        return "Auto-generated summary for " + topic

# Synthesize bilingual title: EN from feed or en_raw; KO generated from EN only
def synthesize_bilingual_title(feed_entries, final_body, topic):
    en_title = None
    for e in (feed_entries or []):
        t = getattr(e, "title", None)
        if t:
            en_title = BS(t, "html.parser").get_text().strip()
            break
    api_key = os.getenv("OPENAI_API_KEY")
    if not en_title and api_key and openai and final_body:
        try:
            client = openai.OpenAI(api_key=api_key)
            prompt = "Give a concise English headline (short) for this article content:"
            resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt + "\n\n" + BS(final_body,'html.parser').get_text()[:2000]}], max_tokens=32)
            en_title = resp.choices[0].message.content.strip()
            log("generated English title via OpenAI")
        except Exception as e:
            log("en title generation error", e)
    if not en_title:
        en_title = "Today's News"

    ko_title = None
    if api_key and openai:
        try:
            client = openai.OpenAI(api_key=api_key)
            prompt2 = (f"Given this English headline:\n\n{en_title}\n\nCreate a natural, attractive Korean headline suitable for a blog post (do NOT translate literally; write as a Korean blogger, ~해요 tone). One short line only.")
            resp2 = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt2}], max_tokens=32)
            ko_title = clean_title(resp2.choices[0].message.content)
            log("generated Korean title via OpenAI")
        except Exception as e:
            log("ko title gen error", e)
    if not ko_title:
        ko_title = clean_title(en_title)

    combined = f"{en_title} — {ko_title}"
    combined = dedupe_combined_title(combined)
    combined = sanitize_title_year(combined)
    return combined, en_title, ko_title

# Pre-publish debug
def pre_publish_debug(title, html):
    try:
        txt = BS(html, "html.parser").get_text()[:1000].strip()
        log("PRE-PUBLISH Title:", title)
        log("PRE-PUBLISH snippet:", txt[:400].replace("\n"," "))
        img_count = len(BS(html, "html.parser").find_all("img"))
        log("PRE-PUBLISH images found:", img_count)
        if not txt or len(txt) < 200:
            log("WARNING: content text length small:", len(txt))
        return True
    except Exception as e:
        log("pre_publish_debug error", e); return True

# Main
def main():
    errors = []; logs = []; wp_link = blog_link = "-"; final_title = "N/A"
    print("!!! deploy_all.py V7.2 STARTED !!!")
    try:
        env_cat = os.getenv("CATEGORY", "auto").strip()
        topic = today_topic() if env_cat == "auto" else (env_cat if env_cat in TOPICS else today_topic())
        logs.append("Topic: " + topic)

        try:
            from content.generators import build_post
            post = build_post(topic, {}) or {}
        except Exception:
            post = {"title":"", "html":""}

        feed_entries = fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES)
        candidates = []; feed_titles=[]
        for e in feed_entries:
            try:
                txt, url, meta = fetch_and_extract_text(e)
                if txt:
                    candidates.append((len(txt), txt, url, meta))
                feed_titles.append(getattr(e,"title","") or "")
            except Exception as ex:
                log("entry extract exception", ex)

        # anchors in stub
        try:
            soup = BS(post.get("html","") or "", "html.parser")
            anchors = [a['href'] for a in soup.find_all("a", href=True) if a['href'].startswith("http")]
            for a in anchors[:3]:
                try:
                    txt, url, meta = fetch_and_extract_text(a)
                    if txt: candidates.append((len(txt), txt, url, meta))
                except:
                    pass
        except Exception:
            pass

        candidates.sort(reverse=True, key=lambda x: x[0])
        best_len = best_text = best_url = best_meta = None
        if candidates:
            best_len, best_text, best_url, best_meta = candidates[0]
            log("Best candidate len=", best_len, "url=", best_url)
        else:
            log("No candidates found")

        source_insufficient = False
        if not best_text or (best_len or 0) < MIN_HTML_TEXT_LEN:
            source_insufficient = True
            log("Source insufficient; best_len=", best_len, "MIN=", MIN_HTML_TEXT_LEN)

        # Two-step generation or fallback
        used_source = None; raw_body = ""; title_from_json=None; json_meta={}
        if source_insufficient:
            raw_body = fallback_generate_by_topic(topic, feed_titles)
            used_source = None
        else:
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and openai:
                try:
                    client = openai.OpenAI(api_key=api_key)
                    # 1) EN generation (HTML + JSON)
                    en_prompt = ("You are an expert writer. Produce a detailed English HTML fragment with placeholders [IMAGE_1..3] and [AD]. "
                                 "At the end include a fenced JSON with product_keywords and recommended_cafes. SOURCE:\n" + best_text[:12000])
                    art_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":en_prompt}], max_tokens=6000)
                    en_raw = art_resp.choices[0].message.content or ""
                    log("EN raw len:", len(en_raw))
                except Exception as e:
                    log("EN generation failed", e); en_raw = best_text or ""
                # if en_raw too short (only title), force regeneration with stronger prompt
                if len(BS(en_raw, "html.parser").get_text().strip()) < 400:
                    log("EN raw seems short; forcing regeneration with longer prompt")
                    try:
                        stronger = ("Write a long, in-depth English article (HTML fragment) about the SOURCE. "
                                    "Ensure at least 800+ words in the English section. Insert [IMAGE_1..3] and end with JSON for products & cafes. SOURCE:\n" + best_text[:16000])
                        art_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":stronger}], max_tokens=8000)
                        en_raw = art_resp.choices[0].message.content or en_raw
                        log("EN raw after regen len:", len(en_raw))
                    except Exception as e:
                        log("EN regen failed", e)
                # extract JSON
                m = re.search(r"```json\s*(\{.*?\})\s*```", en_raw, flags=re.S)
                if m:
                    try:
                        json_meta = json.loads(m.group(1)); en_raw = en_raw.replace(m.group(0), ""); log("json parsed from EN")
                    except Exception as e:
                        log("json parse error EN", e); json_meta={}
                # 2) KO polish from en_raw (shorter prompt)
                ko_html = ""
                try:
                    ko_prompt = ("Translate and rewrite the following English article into a natural Korean blog post (~해요). "
                                 "Output only HTML paragraphs (<p>..</p>). EN:\n" + en_raw[:14000])
                    ko_resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}], max_tokens=3000)
                    ko_html = ko_resp.choices[0].message.content or ""
                    log("KO len:", len(ko_html))
                except Exception as e:
                    log("KO generation failed", e)
                raw_body = en_raw + ("\n\n" + ko_html if ko_html else "")
                used_source = best_url
            else:
                raw_body = best_text or fallback_generate_by_topic(topic, feed_titles)
                used_source = best_url

        # Parse LLM output
        final_body, title_from_json, parsed_json_meta, cafes_html, products_html = parse_llm_output(raw_body, topic, used_source, best_meta or {})
        if parsed_json_meta:
            json_meta = parsed_json_meta

        # Title synthesize
        combined_title, en_title, ko_title = synthesize_bilingual_title(feed_entries, final_body, topic)
        if title_from_json:
            combined_title = f"{en_title} — {title_from_json}" if en_title else title_from_json
            combined_title = dedupe_combined_title(combined_title)
        final_title = sanitize_title_year(combined_title or "오늘의 뉴스")
        log("Final title:", final_title)

        # Hero & post composition
        hero_img = None
        if best_meta and best_meta.get("og_image"):
            hero_img = best_meta.get("og_image")
        if used_source:
            try:
                r = requests.get(used_source, headers=get_random_header(), timeout=10)
                if r.status_code == 200:
                    soup = BS(r.text, "html.parser")
                    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                    if og and og.get("content"):
                        hero_img = og.get("content")
            except Exception:
                pass
        if not hero_img:
            hero_img = generate_ai_image(topic)
        hero_img = ensure_uploaded_image_url(hero_img) or hero_img
        hero_link = used_source or best_url or "#"
        hero_html = f"<div style='margin-bottom:20px;'><a href='{hero_link}' target='_blank' rel='noopener noreferrer'><img src='{hero_img}' alt='hero' style='width:100%;border-radius:12px;'></a></div>"

        post_html = hero_html + final_body
        if cafes_html: post_html += cafes_html
        if products_html: post_html += products_html
        if used_source:
            post_html += f"<div style='margin-top:10px;font-size:0.85em;color:#666;'>Source: <a href='{used_source}' target='_blank' rel='noopener noreferrer'>{used_source}</a></div>"

        # Make image URLs absolute + https where possible
        post_html = make_images_absolute(post_html, used_source or best_url)

        # Strip scripts
        try:
            from utils.html_sanitize import strip_scripts
            post_html = strip_scripts(post_html)
        except Exception:
            pass

        dbg_banner = ("<div style='border:2px solid #888;padding:8px;margin-bottom:12px;background:#f7f7f7;'>"
                      f"Topic: {topic}<br>Source insufficient: {source_insufficient}<br>Used source: {used_source or best_url or 'None'}<br>Title: {final_title}</div>")
        out_html = dbg_banner + post_html

        apply_flag = os.getenv("APPLY","false").lower() == "true"
        slug = slugify(final_title or "post", allow_unicode=True)[:120]
        out_dir = "out"; os.makedirs(out_dir, exist_ok=True)
        filename = os.path.join(out_dir, f"{slug or 'post'}.html")
        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"<!-- Title: {final_title} -->\n")
            f.write(out_html)
        logs.append("Generated artifact: " + filename)
        pre_publish_debug(final_title, out_html)

        if not apply_flag:
            logs.append("APPLY=false -> dry-run")
        else:
            try:
                wp_site = os.getenv("WP_SITE_URL")
                if wp_site:
                    wp_user = os.getenv("WP_USERNAME"); wp_app = os.getenv("WP_APP_PASSWORD")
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
        msg = ["✅ Success" if ok else "❌ Fail", f"Title: {final_title if final_title else 'N/A'}", f"WP: {wp_link}", f"Blog: {blog_link}", "\n--- Logs ---"] + logs[-60:]
        if errors: msg.append("Err: " + str(errors))
        try:
            from utils.notifier import notify_success, notify_error
            notify_success(msg) if ok else notify_error(msg)
        except:
            print("\n".join(msg))
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
