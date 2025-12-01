# -*- coding: utf-8 -*-
"""
deploy_all.py — V8.0 COMPLETE
- 통합 완전판: 피드 집계(많이), EN 생성 강화, KO 자연스러운 번역/요약/결론, 이미지 검증+Cloudinary 폴백,
  추천제품 5~6개 보장(각 제품 Coupang/Amazon 링크+이미지, 이미지 클릭 시 해당 쇼핑몰 이동),
  썸네일/본문 이미지 클릭 시 출처(원문)로 이동,
  WP preflight, 안전한 OpenAI 호출(retry), trafilatura 폴백, Telegram 단일 알림(최종에 한 번만 전송)
- 사용:
    DRY-RUN: APPLY=false OPENAI_API_KEY=... python deploy_all.py
    PUBLISH: APPLY=true and set WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD
"""
import os, sys, time, re, json, random, traceback, datetime
from urllib.parse import quote_plus, urlparse
from bs4 import BeautifulSoup as BS
from slugify import slugify

# Optional imports (best-effort)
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
TOPICS = ["k-beauty","k-cafe","fashion","book","music","movie","blockchain",
          "economy","it/tech","global_affairs","coffee","photo","travel","health","self_improvement"]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN","900"))
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES","60"))  # 기본 집계 수(환경변수로 조정)
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES","50"))  # 기본 집계 수(환경변수로 조정)
IMAGE_PLACEHOLDERS = ["[IMAGE_1]","[IMAGE_2]","[IMAGE_3]"]
AD_PLACEHOLDER = "<div class='ad-placeholder' style='text-align:center;margin:18px 0;'>[AD_SLOT]</div>"

# -------------------------
# Logging
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_random_header():
    try:
        return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except Exception:
        return {"User-Agent":"Mozilla/5.0","Referer":"https://www.google.com/"}

# -------------------------
# Utilities (titles, rotation)
def clean_title(t):
    if not t: return "오늘의 뉴스"
    t = re.sub(r'^(Title:|Subject:)\s*','', t, flags=re.I)
    t = re.sub(r'^[#\s]+','', t)
    return t.split("\n")[0].replace('"','').replace("'",'').strip()

def sanitize_title_year(title):
    if not title: return title
    try:
        cur_year = datetime.datetime.utcnow().year
        def repl(m):
            y = int(m.group(0)); return str(cur_year) if y<cur_year else str(y)
        title2 = re.sub(r'\b(19\d{2}|20\d{2})\b', repl, title)
        return title2.strip()
    except Exception:
        return title

def dedupe_combined_title(title):
    if not title: return title
    parts = [p.strip() for p in re.split(r'\s+—\s+|\s+-\s+|\s+–\s+', title) if p.strip()]
    seen = set(); out=[]
    for p in parts:
        k = p.lower()
        if k not in seen:
            out.append(p); seen.add(k)
    return ' — '.join(out) if out else title

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    day_index = int((time.time() + offset * 86400) / 86400)
    idx = day_index % len(TOPICS)
    log("[DBG-TOPIC] ts=", int(time.time()), "offset_days=", offset, "idx=", idx, "topic=", TOPICS[idx])
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    q = quote_plus(f"{topic} when:7d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# -------------------------
# Telegram (plain text; 최종에 한 번만 전송)
def send_telegram_notification(title, body_text, success=True, max_len=3800):
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat:
        log("[NOTIFY] Telegram 미설정")
        return False
    try:
        status = "✅" if success else "❌"
        full = f"{status} {title}\n\n{body_text}"
        if len(full) > max_len:
            full = full[:max_len-200] + "\n\n...[truncated]"
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        payload = {"chat_id": chat, "text": full}  # parse_mode 생략(plain text)
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            log("[NOTIFY] Telegram 전송 성공")
            return True
        else:
            log("[NOTIFY] Telegram 전송 실패:", r.status_code, (r.text or "")[:400])
            return False
    except Exception as e:
        log("[NOTIFY] Telegram 예외:", e)
        return False

def notify_telegram(title, body_text, success=True):
    return send_telegram_notification(title, body_text, success=success)

# -------------------------
# Safe trafilatura fetch
def safe_trafilatura_fetch(url):
    try:
        import trafilatura
        try:
            raw = trafilatura.fetch_url(url)
            if raw: return raw
        except Exception:
            pass
    except Exception:
        pass
    try:
        r = requests.get(url, headers=get_random_header(), timeout=12)
        if r.status_code == 200:
            return r.text
    except Exception as e:
        log("[TRAF] fallback error", e)
    return None

# -------------------------
# Safe OpenAI wrapper (retry/backoff)
def safe_openai_chat(create_fn, model, messages, max_tokens=1500, retries=3, backoff_base=2):
    delay = 1
    for attempt in range(1, retries+1):
        try:
            resp = create_fn(model=model, messages=messages, max_tokens=max_tokens)
            return resp
        except Exception as e:
            s = str(e)
            log(f"[LLM] attempt {attempt} error:", s[:300])
            if "Rate limit" in s or "rate limit" in s or "429" in s or "RateLimit" in s:
                if attempt == retries:
                    log("[LLM] rate limit: max retries reached")
                    return None
                time.sleep(delay)
                delay *= backoff_base
                continue
            else:
                return None
    return None

# -------------------------
# Image helpers (validate, cloudinary fallback, generate)
def validate_image_url(url, timeout=10):
def check_wp_preflight_or_abort():
    """Check that WP credentials are configured. Raise RuntimeError if not."""
    wp_site = os.getenv("WP_SITE_URL")
    wp_user = os.getenv("WP_USERNAME")
    wp_pass = os.getenv("WP_APP_PASSWORD")
    missing = []
    if not wp_site:
        missing.append("WP_SITE_URL")
    if not wp_user:
        missing.append("WP_USERNAME")
    if not wp_pass:
        missing.append("WP_APP_PASSWORD")
    if missing:
        raise RuntimeError(f"WP preflight failed: missing {', '.join(missing)}")
    log("[WP-PREFLIGHT] OK")

def validate_image_url(url, timeout=8):
    if not url:
        return False, None
    # Trust pollinations.ai URLs without validation
    if "pollinations.ai" in url:
        return True, "image/*"
    try:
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
        log("[IMG] validate error", e, "url=", url)
    return False, None

def generate_ai_image(prompt_text, variant="default"):
    safe = quote_plus(f"{prompt_text} {variant}")
    return f"https://image.pollinations.ai/prompt/{safe}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

def ensure_uploaded_image_url(url):
    ok, _ = validate_image_url(url)
    if ok:
        return url
    try:
        from publishers.wordpress_rest import cloudinary_upload_if_configured
        cloud = cloudinary_upload_if_configured(url, r_content=None)
        if cloud:
            ok2, _ = validate_image_url(cloud)
            if ok2: return cloud
    except Exception as e:
        log("[IMG] cloud helper err:", e)
    return None

def ensure_uploaded_image_data_from_generated(prompt, variant="default"):
    gen = generate_ai_image(prompt, variant=variant)
    cloud = ensure_uploaded_image_url(gen)
    return cloud or gen

def image_tag(url, alt, link_target=None, style="width:100%;max-width:800px;border-radius:8px;"):
    tgt = link_target or url or "#"
    return f"<div style='text-align:center;margin:16px 0;'><a href='{tgt}' target='_blank' rel='noopener noreferrer'><img src='{url}' alt='{alt}' style='{style}'></a></div>"

def make_images_absolute(html, source_url=None):
    if not html or not source_url:
        return html
    try:
        parsed = urlparse(source_url)
        origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""
        soup = BS(html, "html.parser")
        for img in soup.find_all("img"):
            src = img.get("src") or ""
            if src.startswith("//"): img['src'] = parsed.scheme + ":" + src
            elif src.startswith("/"): img['src'] = origin + src
            if img.get("src","").startswith("http://"): img['src'] = img['src'].replace("http://","https://",1)
        return str(soup)
    except Exception as e:
        log("[IMG] make_images_absolute error", e)
        return html

# -------------------------
# Feed & extraction
def fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES):
    if not feedparser:
        log("[FEED] feedparser missing")
        return []
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        entries = getattr(feed, "entries", [])[:max_entries]
        log("[FEED] entries:", len(entries))
        return entries
    except Exception as e:
        log("[FEED] parse error", e)
        return []

def fetch_and_extract_text(item):
    meta = {"og_image":None, "images":[], "source_title":None}
    entry = None; url = None
    if hasattr(item, "get"):
        entry = item
        url = getattr(entry, "link", None) or getattr(entry, "id", None)
        meta["source_title"] = getattr(entry, "title", None)
        summary = getattr(entry, "summary", None) or ""
        if summary and len(BS(summary, "html.parser").get_text()) > 200:
            txt = BS(summary, "html.parser").get_text(separator="\n", strip=True)
            log("[FETCH] feed summary used len=", len(txt))
            return txt, url, meta
    if isinstance(item, str): url = item
    if not url:
        return "", None, meta
    raw = safe_trafilatura_fetch(url)
    if raw:
        try:
            import trafilatura
            txt = trafilatura.extract(raw, include_comments=False) if trafilatura else BS(raw, "html.parser").get_text()
            if txt and len(txt) > 200:
                try:
                    soup = BS(raw, "html.parser")
                    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                    if og and og.get("content"): meta["og_image"] = og.get("content")
                    imgs = [i.get("src") for i in soup.find_all("img", src=True)]
                    meta["images"] = imgs[:12] if imgs else []
                except Exception:
                    pass
                log("[FETCH] trafilatura extracted len=", len(txt))
                return txt, url, meta
        except Exception as e:
            log("[FETCH] trafilatura extract err", e)
    # fallback to requests + p tags
    try:
        r = requests.get(url, headers=get_random_header(), timeout=12)
        if r.status_code == 200:
            soup = BS(r.text, "html.parser")
            og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
            if og and og.get("content"): meta["og_image"] = og.get("content")
            imgs = [i.get("src") for i in soup.find_all("img", src=True)]
            meta["images"] = imgs[:12] if imgs else []
            article = soup.find("article") or soup.find("main")
            if article:
                txt = article.get_text(separator="\n", strip=True)
                log("[FETCH] article len=", len(txt))
                return txt, url, meta
            ps = [p.get_text() for p in soup.find_all("p")]
            if ps:
                text = "\n\n".join(ps)
                log("[FETCH] p-tags len=", len(text))
                return text, url, meta
    except Exception as e:
        log("[FETCH] HTTP error", e)
    if entry:
        t = getattr(entry, "title", "") or ""
        return t, url, meta
    return "", url, meta

# -------------------------
# LLM helpers (product extraction, KO polish, KO title) using safe_openai_chat
def extract_product_keywords_from_text(article_text):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return []
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = ("From the following article text, extract up to 6 concise, purchasable product keywords in English (e.g., 'running shoes'). Return comma-separated only.\n\n" + article_text[:5000])
        resp = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        if not resp: return []
        kws = [k.strip() for k in re.split(r'[,\n]+', resp.choices[0].message.content) if k.strip()]
        log("[LLM] extracted product keywords:", kws)
        return kws
    except Exception as e:
        log("[LLM] product extract err", e)
        return []

def reextract_products_with_topic_constraint(content_text, topic):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return []
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = (f"From the content below, extract up to 6 purchasable product keywords strictly relevant to '{topic}'. Return comma-separated English keywords only.\n\n" + content_text[:4000])
        resp = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        if not resp: return []
        kws = [k.strip() for k in re.split(r'[,\n]+', resp.choices[0].message.content) if k.strip()]
        log("[LLM] re-extracted:", kws)
        return kws
    except Exception as e:
        log("[LLM] reextract err", e)
        return []

def polish_korean_section(korean_html_fragment):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return korean_html_fragment
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = ("다음은 블로그용 한국어 본문(HTML 단락)입니다. 의미는 유지하되 자연스럽고 친근한 블로거 말투(~해요)로 문장을 다듬어 주세요. 출력은 HTML(<p>...</p>)만 허용합니다.\n\n" + korean_html_fragment)
        resp = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=1200)
        if not resp: return korean_html_fragment
        polished = resp.choices[0].message.content.replace("```","")
        log("[LLM-POLISH] KO len:", len(polished))
        return polished
    except Exception as e:
        log("[LLM-POLISH] err", e)
        return korean_html_fragment

def generate_ko_title_from_en(en_title):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return en_title
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = (f"Given this English headline:\n\n{en_title}\n\nWrite a natural, attractive Korean blog-style headline (do not translate literally). One short line, ~해요 tone.")
        resp = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=32)
        if not resp: return en_title
        ko = clean_title(resp.choices[0].message.content)
        log("[LLM-TITLE] KO:", ko)
        return ko
    except Exception as e:
        log("[LLM-TITLE] err", e)
        return en_title

# -------------------------
# Parse LLM output: split EN/KO, extract JSON, replace image placeholders
def parse_llm_output(raw_body, topic, fallback_source_url, fallback_meta):
    if not raw_body: raw_body = ""
    json_meta = {}
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw_body, flags=re.S)
    if m:
        try:
            json_meta = json.loads(m.group(1)); raw_body = raw_body.replace(m.group(0), ""); log("[PARSE] json parsed")
        except Exception as e:
            log("[PARSE] json err", e); json_meta = {}
    else:
        blocks = re.findall(r"\{(?:[^{}]|\{[^{}]*\})*\}", raw_body, flags=re.S)
        for b in reversed(blocks):
            if '"product_keywords"' in b or '"recommended_cafes"' in b:
                try:
                    json_meta = json.loads(b); raw_body = raw_body.replace(b, ""); log("[PARSE] json parsed loose"); break
                except Exception:
                    continue
    en_part = ""; ko_part = ""
    if re.search(r'[\uac00-\ud7a3]', raw_body):
        idx = re.search(r'[\uac00-\ud7a3]', raw_body).start()
        en_part = raw_body[:max(0, idx-60)].strip(); ko_part = raw_body[max(0, idx-60):].strip()
    else:
        en_part = raw_body; ko_part = ""
    def wrap(fragment):
        paragraphs = [p.strip() for p in re.split(r'\n{2,}', fragment) if p.strip()]; out=[]
        for p in paragraphs:
            if p.strip().startswith("<") and ("<p" in p or "<h" in p or "<div" in p): out.append(p)
            else: out.append("<p>"+BS(p,"html.parser").get_text()+"</p>")
        return "\n".join(out)
    en_html = wrap(en_part); ko_html = wrap(ko_part)
    if ko_html and re.search(r'[\uac00-\ud7a3]', ko_html):
        ko_html = polish_korean_section(ko_html)
    final_html_body = en_html + ("\n<hr/>\n" + ko_html if ko_html else "")
    # replace image placeholders robustly
    for i in range(1,4):
        pats = [fr'\[IMAGE_{i}\]', fr'\[IMAGE-{i}\]', fr'\[IMAGE {i}\]', fr'\[image_{i}\]', fr'\[image-{i}\]']
        for pat in pats:
            if re.search(pat, final_html_body, flags=re.I):
                seed = None
                try: seed = (json_meta.get("product_keywords", [])[i-1]) if json_meta.get("product_keywords") else None
                except: seed = None
                if not seed: seed = topic
                cand_urls = []
                if json_meta.get("product_images") and len(json_meta.get("product_images")) >= i:
                    cand_urls.append(json_meta["product_images"][i-1])
                if fallback_meta and fallback_meta.get("og_image"): cand_urls.append(fallback_meta.get("og_image"))
                if fallback_meta and fallback_meta.get("images"): cand_urls.extend(fallback_meta.get("images"))
                img_final = None
                for c in cand_urls:
                    if not c: continue
                    up = ensure_uploaded_image_url(c)
                    if up: img_final = up; break
                if not img_final:
                    img_final = ensure_uploaded_image_data_from_generated(seed, variant="article")
                img_html = image_tag(img_final, seed, link_target=fallback_source_url or img_final)
                final_html_body = re.sub(pat, img_html, final_html_body, flags=re.I)
    # products
    products_html = ""
    prod_kw = json_meta.get("product_keywords") or []
    if not prod_kw:
        prod_kw = extract_product_keywords_from_text(BS(final_html_body,"html.parser").get_text())
    if len(prod_kw) < 6:
        more = reextract_products_with_topic_constraint(BS(final_html_body,"html.parser").get_text(), topic)
        for mkw in more:
            if mkw not in prod_kw: prod_kw.append(mkw)
    if prod_kw:
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>🛒 Recommended Products</h3>"]
        for kw in prod_kw[:6]:
            enc = quote_plus(kw)
            coup_img = ensure_uploaded_image_url(generate_ai_image(kw, variant="product_white")) or generate_ai_image(kw, variant="product_white")
            amz_img = ensure_uploaded_image_url(generate_ai_image(kw, variant="lifestyle")) or generate_ai_image(kw, variant="lifestyle")
            coupang = f"https://www.coupang.com/np/search?component=&q={enc}"
            amazon = f"https://www.amazon.com/s?k={enc}"
            parts.append("<div style='display:flex;align-items:center;justify-content:center;gap:12px;margin:18px 0;'>")
            parts.append(f"<a href='{coupang}' target='_blank' rel='noopener noreferrer' style='display:block;'><img src='{coup_img}' style='width:140px;max-width:30%;border-radius:8px;'></a>")
            parts.append("<div style='max-width:40%;text-align:left;'><b>"+BS(kw,"html.parser").get_text()+"</b><br>")
            parts.append(f"<a href='{coupang}' target='_blank' rel='noopener noreferrer' style='color:#e61e25;'>Buy (Coupang)</a></div>")
            parts.append(f"<a href='{amazon}' target='_blank' rel='noopener noreferrer' style='display:block;margin-left:8px;'><img src='{amz_img}' style='width:140px;max-width:30%;border-radius:8px;'></a>")
            parts.append("</div>")
        parts.append("</div>")
        products_html = "\n".join(parts)
    cafes_html = ""
    if json_meta.get("recommended_cafes"):
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>📍 Recommended Cafes</h3>"]
        for cafe in json_meta.get("recommended_cafes", [])[:5]:
            try:
                if isinstance(cafe, str): name = cafe.strip(); addr = maps = note = ""
                elif isinstance(cafe, dict): name = cafe.get("name","").strip(); addr = cafe.get("address",""); maps = cafe.get("maps_link",""); note = cafe.get("note","")
                else: name = str(cafe); addr = maps = note = ""
                parts.append("<div style='text-align:center;margin:12px 0;'>")
                parts.append("<b>"+BS(name,"html.parser").get_text()+"</b><br>")
                if note: parts.append("<div style='font-size:0.95em;color:#555;margin-top:6px;'>"+BS(note,"html.parser").get_text()+"</div>")
                if addr: parts.append("<div style='font-size:0.9em;color:#666;'>"+addr+"</div>")
                if maps: parts.append("<div><a href='"+maps+"' target='_blank' rel='noopener noreferrer'>View on map</a></div>")
                parts.append("</div>")
            except Exception:
                continue
        parts.append("</div>")
        cafes_html = "\n".join(parts)
    return final_html_body, json_meta.get("title_ko") if json_meta.get("title_ko") else None, json_meta, cafes_html, products_html

# -------------------------
# Fallback generator
def fallback_generate_by_topic(topic, feed_titles):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        header = "Generated summary for topic: " + topic + "\n\n"
        for t in feed_titles[:10]: header += "- " + t + "\n"
        header += "\nAuto-generated due to missing source."
        return header
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = ("Using these headlines, write a long English article (HTML fragments) and include placeholders [IMAGE_1..3] and a JSON block at the end with product_keywords.\n\nHeadlines:\n" + "\n".join(feed_titles[:20]) + "\n\nTopic: " + topic)
        resp = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=12000)
        if not resp: return "Auto-generated summary for " + topic
        return resp.choices[0].message.content
    except Exception as e:
        log("[FALLBACK] err", e)
        return "Auto-generated summary for " + topic

# -------------------------
# Title synthesis
def synthesize_bilingual_title(feed_entries, en_text, topic):
    en_title = None
    for e in (feed_entries or []):
        t = getattr(e, "title", None)
        if t:
            en_title = BS(t,"html.parser").get_text().strip(); break
    api_key = os.getenv("OPENAI_API_KEY")
    if not en_title and api_key and openai and en_text:
        try:
            client = openai.OpenAI(api_key=api_key)
            prompt = "Synthesize a concise, clickable English headline for this article (one line):\n\n" + en_text[:3000]
            resp = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=32)
            if resp:
                en_title = resp.choices[0].message.content.strip(); log("[TITLE] EN synthesized")
        except Exception as e:
            log("[TITLE] en err", e)
    if not en_title: en_title = "Today's News"
    ko_title = generate_ko_title_from_en(en_title)
    combined = f"{en_title} — {ko_title}"
    combined = dedupe_combined_title(combined)
    combined = sanitize_title_year(combined)
    return combined, en_title, ko_title

# -------------------------
# Pre-publish debug
def pre_publish_debug(title, html):
    try:
        snippet = BS(html,"html.parser").get_text()[:1000].strip()
        log("[PRE-PUB] Title:", title); log("[PRE-PUB] snippet:", snippet[:400].replace("\n"," "))
        img_count = len(BS(html,"html.parser").find_all("img"))
        log("[PRE-PUB] images found:", img_count)
        if not snippet or len(snippet) < 300:
            log("[PRE-PUB] WARN short content", len(snippet))
        return True
    except Exception as e:
        log("[PRE-PUB] err", e); return True

# -------------------------
# WP media/publish helpers are expected in publishers/wordpress_rest.py (cloudinary fallback etc.)
# The file includes publish(...) and cloudinary_upload_if_configured(...) as before.

# -------------------------
# WP preflight check
def check_wp_preflight_or_abort():
    required = ["WP_SITE_URL", "WP_USERNAME", "WP_APP_PASSWORD"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise Exception(f"Missing required WordPress environment variables: {', '.join(missing)}. Please set these before running with APPLY=true.")
    log("[WP] Preflight check passed")
# WP Preflight check
def check_wp_preflight_or_abort():
    """
    Validate WordPress credentials (WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD) before attempting to publish.
    Raises RuntimeError if credentials are missing or invalid.
# WordPress preflight check
def check_wp_preflight_or_abort():
    """
    Check if WP_SITE_URL, WP_USERNAME, and WP_APP_PASSWORD environment variables are set.
    Raises RuntimeError if any required credentials are missing.
    """
    wp_site = os.getenv("WP_SITE_URL")
    wp_user = os.getenv("WP_USERNAME")
    wp_pass = os.getenv("WP_APP_PASSWORD")
    
    missing = []
    if not wp_site:
        missing.append("WP_SITE_URL")
    if not wp_user:
        missing.append("WP_USERNAME")
    if not wp_pass:
        missing.append("WP_APP_PASSWORD")
    
    if missing:
        raise RuntimeError(f"WP preflight failed: missing environment variables: {', '.join(missing)}")
    
    # Validate credentials by checking the WP REST API users/me endpoint with Basic Auth
    if requests:
        try:
            url = wp_site.rstrip("/") + "/wp-json/wp/v2/users/me"
            r = requests.get(url, auth=(wp_user, wp_pass), timeout=15)
            if r.status_code == 200:
                log("[WP-PREFLIGHT] Credentials validated successfully")
            elif r.status_code == 401:
                log(f"[WP-PREFLIGHT] Authentication failed (401): check WP_USERNAME and WP_APP_PASSWORD")
            else:
                log(f"[WP-PREFLIGHT] REST API returned status {r.status_code}")
                # Don't abort on non-200, just log warning - site might still work
        except Exception as e:
            log(f"[WP-PREFLIGHT] Could not reach WP REST API: {e}")
            # Don't abort on connection error, just log warning
    else:
        log("[WP-PREFLIGHT] requests module not available, skipping connectivity check")
        raise RuntimeError(f"Missing WordPress credentials: {', '.join(missing)}. Cannot publish without these environment variables.")
    
    log("[WP-PREFLIGHT] All credentials present")
# WP preflight check
def check_wp_preflight_or_abort():
    """Verify WP_SITE_URL, WP_USERNAME, and WP_APP_PASSWORD env vars are set."""
    missing = []
    if not os.getenv("WP_SITE_URL"):
        missing.append("WP_SITE_URL")
    if not os.getenv("WP_USERNAME"):
        missing.append("WP_USERNAME")
    if not os.getenv("WP_APP_PASSWORD"):
        missing.append("WP_APP_PASSWORD")
    if missing:
        raise RuntimeError(f"WP preflight failed: missing {', '.join(missing)}. Set these environment variables.")

# -------------------------
# Main
def main():
    errors=[]; logs=[]; wp_link = blog_link = "-"; final_title="N/A"
    start_ts = int(time.time())
    send_final_notify = True  # 한 번만 보낼 플래그
    try:
        env_cat = os.getenv("CATEGORY","auto").strip()
        topic = today_topic() if env_cat=="auto" else (env_cat if env_cat in TOPICS else today_topic())
        logs.append("Topic: " + topic)
        try:
            from content.generators import build_post
            post = build_post(topic, {}) or {}
        except Exception:
            post = {"title":"","html":""}
        # Gather feed entries
        feed_entries = fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES)
        aggregated_texts=[]; candidates=[]; feed_titles=[]
        for e in feed_entries:
            try:
                txt, url, meta = fetch_and_extract_text(e)
                if txt:
                    candidates.append((len(txt), txt, url, meta))
                    aggregated_texts.append(f"--- SOURCE: {getattr(e,'title','')}\n{txt}\n--- URL: {getattr(e,'link','')}\n")
                feed_titles.append(getattr(e,"title","") or "")
            except Exception as ex:
                log("[MAIN] entry ex", ex)
        # anchors in stub
        try:
            soup = BS(post.get("html","") or "", "html.parser")
            anchors = [a['href'] for a in soup.find_all("a", href=True) if a['href'].startswith("http")]
            for a in anchors[:6]:
                try:
                    txt, url, meta = fetch_and_extract_text(a)
                    if txt:
                        candidates.append((len(txt), txt, url, meta)); aggregated_texts.append(f"--- ANCHOR: {a}\n{txt}\n")
                except Exception:
                    pass
        except Exception:
            pass
        candidates.sort(reverse=True, key=lambda x:x[0])
        best_len=best_text=best_url=best_meta=None
        if candidates:
            best_len,best_text,best_url,best_meta=candidates[0]; log("[MAIN] best len",best_len,"url",best_url)
        else:
            log("[MAIN] no candidates")
        source_insufficient=False
        if not best_text or (best_len or 0) < MIN_HTML_TEXT_LEN:
            source_insufficient=True; log("[MAIN] source insufficient", best_len)
        aggregated_source = "\n\n".join(aggregated_texts) if aggregated_texts else (best_text or "")
        if source_insufficient and not aggregated_source:
            aggregated_source = "\n".join(feed_titles)[:2000]
        raw_body=""; used_source=None; json_meta={}
        if source_insufficient:
            raw_body = fallback_generate_by_topic(topic, feed_titles); used_source=None
        else:
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and openai:
                client = openai.OpenAI(api_key=api_key)
                en_prompt = ("You are an expert writer. Using the AGGREGATED SOURCE below, produce a rich, detailed, and comprehensive English article HTML fragment. "
                             "Include thorough explanations, analysis, and context to make the content highly informative and engaging. "
                             "Insert placeholders [IMAGE_1],[IMAGE_2],[IMAGE_3] and [AD] where appropriate. End with a fenced JSON containing product_keywords and recommended_cafes. AGG_SOURCE_START\n"
                             + aggregated_source[:40000] + "\nAGG_SOURCE_END")
                resp = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":en_prompt}], max_tokens=14000)
                if resp:
                    en_raw = resp.choices[0].message.content or ""
                    log("[LLM] EN raw len:", len(en_raw))
                else:
                    log("[LLM] EN generation failed or rate-limited"); en_raw = best_text or ""
                if len(BS(en_raw,"html.parser").get_text().strip()) < 1000:
                    log("[LLM] EN short -> regen")
                    stronger = ("Write a comprehensive 1000+ words English article (HTML) about the AGGREGATED SOURCE. Include [IMAGE_1..3] and [AD] placeholders and end with JSON.")
                    resp2 = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":stronger+"\n\nAGG:\n"+aggregated_source[:60000]}], max_tokens=16000)
                    if resp2:
                        en_raw = resp2.choices[0].message.content or en_raw
                        log("[LLM] EN after regen len:", len(en_raw))
                m = re.search(r"```json\s*(\{.*?\})\s*```", en_raw, flags=re.S)
                if m:
                    try:
                        json_meta = json.loads(m.group(1)); en_raw = en_raw.replace(m.group(0),""); log("[LLM] json parsed")
                    except Exception as e:
                        log("[LLM] json parse err", e); json_meta={}
                ko_html = ""
                ko_prompt = ("Translate & rewrite the following English article into very natural, friendly Korean blog style (~해요 tone). "
                             "The output must strictly follow this structure:\n"
                             "1. First, the full translated article in natural Korean (~해요 style).\n"
                             "2. Then a '## 요약' (Summary) section summarizing the key points.\n"
                             "3. Finally a '## 결론' (Conclusion) section with your final thoughts.\n"
                             "Output only HTML paragraphs (<p>...</p>) and headings (<h2>...</h2>). EN_START\n" + en_raw[:32000] + "\nEN_END")
                ko_prompt = ("Translate the following English article into a natural, friendly Korean blog post (~해요 style). "
                             "After the translation, add a distinct 'Summary' (요약) section with bullet points, and finally a 'Conclusion' (결론) section. "
                             "Output ONLY HTML paragraphs. EN_START\n" + en_raw[:32000] + "\nEN_END")
                ko_prompt = ("Translate & rewrite the following English article into very natural, friendly Korean blog style (~해요). "
                             "Structure the output as follows:\n"
                             "1. **Translation**: A natural Korean translation of the article in HTML paragraphs (<p>...</p>).\n"
                             "2. **Summary**: A separate section titled \"<h3>📝 요약</h3>\" with a bullet-point summary using <ul><li>...</li></ul>.\n"
                             "3. **Conclusion**: A separate section titled \"<h3>💡 결론</h3>\" with a concluding paragraph.\n"
                             "Tone should remain friendly (~해요). Output only HTML. EN_START\n" + en_raw[:32000] + "\nEN_END")
                             "Structure the output with the following sections in order:\n"
                             "1. ## 한국어 번역 - Full Korean translation of the article\n"
                             "2. ## 요약 - A brief Korean summary of the key points\n"
                             "3. ## 결론 - A Korean conclusion with final thoughts\n"
                             "Output only HTML paragraphs (<p>...</p>) with <h2> for section headers. EN_START\n" + en_raw[:32000] + "\nEN_END")
                resp3 = safe_openai_chat(client.chat.completions.create, model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}], max_tokens=4000)
                if resp3:
                    ko_html = resp3.choices[0].message.content or ""
                    log("[LLM] KO len:", len(ko_html))
                raw_body = en_raw + ("\n\n<hr/>\n\n" + ko_html if ko_html else ""); used_source = best_url
            else:
                raw_body = best_text or fallback_generate_by_topic(topic, feed_titles); used_source = best_url
        final_body, title_from_json, parsed_json_meta, cafes_html, products_html = parse_llm_output(raw_body, topic, used_source, best_meta or {})
        if parsed_json_meta: json_meta = parsed_json_meta
        # ensure 2 images
        img_count = len(BS(final_body,"html.parser").find_all("img"))
        if img_count < 2:
            inserts=[]
            for i in range(2-img_count):
                gen = ensure_uploaded_image_data_from_generated(topic + " " + str(i), variant="article")
                inserts.append(image_tag(gen, topic + " image", link_target=used_source or gen))
            final_body = "\n".join(inserts) + "\n" + final_body
        # insert AD placeholder if needed
        if "[AD]" in raw_body:
            final_body = final_body.replace("[AD]", AD_PLACEHOLDER)
        else:
            paras = final_body.split("</p>")
            if len(paras) > 6:
                mid = len(paras)//2
                paras[mid] = paras[mid] + AD_PLACEHOLDER
                final_body = "</p>".join(paras)
        # title
        combined_title, en_title, ko_title = synthesize_bilingual_title(feed_entries, final_body, topic)
        if title_from_json:
            combined_title = f"{en_title} — {title_from_json}" if en_title else title_from_json
            combined_title = dedupe_combined_title(combined_title)
        final_title = sanitize_title_year(combined_title or "오늘의 뉴스"); log("[MAIN] final title:", final_title)
        # hero image selection
        hero_img = None
        if best_meta and best_meta.get("og_image"):
            hero_img = ensure_uploaded_image_url(best_meta.get("og_image")) or best_meta.get("og_image")
        if used_source and not hero_img:
            try:
                r = requests.get(used_source, headers=get_random_header(), timeout=10)
                if r.status_code == 200:
                    soup = BS(r.text,"html.parser")
                    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                    if og and og.get("content"): hero_img = ensure_uploaded_image_url(og.get("content")) or og.get("content")
            except Exception:
                pass
        if not hero_img: hero_img = ensure_uploaded_image_data_from_generated(topic, variant="hero")
        hero_link = used_source or best_url or hero_img or "#"
        hero_html = f"<div style='margin-bottom:20px;'><a href='{hero_link}' target='_blank' rel='noopener noreferrer'><img src='{hero_img}' alt='hero' style='width:100%;border-radius:12px;'></a></div>"
        post_html = hero_html + final_body
        if cafes_html: post_html += cafes_html
        if products_html: post_html += products_html
        if used_source:
            post_html += f"<div style='margin-top:10px;font-size:0.85em;color:#666;'>Source: <a href='{used_source}' target='_blank' rel='noopener noreferrer'>{used_source}</a></div>"
        post_html = make_images_absolute(post_html, used_source or best_url)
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
        out_dir="out"; os.makedirs(out_dir, exist_ok=True)
        filename=os.path.join(out_dir, f"{slug or 'post'}.html")
        with open(filename,"w",encoding="utf-8") as f:
            f.write(f"<!-- Title: {final_title} -->\n"); f.write(out_html)
        logs.append("Generated artifact: "+filename)
        pre_publish_debug(final_title, out_html)
        wp_publish_status = "-"
        wp_publish_resp_snip = ""
        if apply_flag:
            try:
                check_wp_preflight_or_abort()
                wp_site=os.getenv("WP_SITE_URL"); wp_user=os.getenv("WP_USERNAME"); wp_app=os.getenv("WP_APP_PASSWORD")
                raw_cat=os.getenv("WP_CATEGORY_ID",""); cat_ids=[int(x.strip()) for x in raw_cat.split(",") if x.strip().isdigit()] or [1]
                from publishers.wordpress_rest import publish as wp_publish
                res = wp_publish(wp_site, wp_user, wp_app, final_title, out_html, hero_image_url=hero_img, slug=slug, categories=cat_ids)
                wp_link = res.get("link","-"); wp_publish_status = "ok"; wp_publish_resp_snip = json.dumps(res.get("response",""), default=str)[:800]
                logs.append("WP: "+wp_link)
            except Exception as e:
                errors.append("WP publish error: "+str(e)); logs.append(traceback.format_exc())
                wp_publish_status = "error"; wp_publish_resp_snip = str(e)[:800]
        # Final notify (single send)
        ok = len(errors)==0 and (not apply_flag or wp_publish_status=="ok")
        run_type = "PUBLISH" if apply_flag else "DRY-RUN"
        body_lines = [
            f"Run type: {run_type}",
            f"Topic: {topic}",
            f"Title: {final_title}",
            f"EN_len: {len(BS(raw_body,'html.parser').get_text())}",
            f"Images_in_post: {len(BS(out_html,'html.parser').find_all('img'))}",
            f"Source: {used_source or best_url or 'None'}",
            f"WP_status: {wp_publish_status}",
            f"WP_resp_snip: {wp_publish_resp_snip}"
        ]
        body_text = "\n".join(body_lines)
        notify_telegram(f"[{'PUBLISH' if apply_flag else 'DRY-RUN'} {'SUCCESS' if ok else 'FAIL'}] {final_title}", body_text, success=ok)
        # optional blogger publish (best-effort)
        if os.getenv("BLOGGER_BLOG_ID"):
            try:
                from publishers.blogger_v3 import publish as blogger_publish
                res = blogger_publish(os.getenv("BLOGGER_BLOG_ID"), final_title, out_html, is_draft=False, labels=[topic])
                blog_link = res.get("url","-"); logs.append("Blog: "+blog_link)
            except Exception as e:
                errors.append("Blog publish error: "+str(e)); logs.append(traceback.format_exc())
    except Exception:
        errors.append("Crash"); logs.append(traceback.format_exc())
    finally:
        ok = len(errors)==0
        summary = ["✅ Success" if ok else "❌ Fail", f"Title: {final_title if final_title else 'N/A'}", f"WP: {wp_link}", f"Blog: {blog_link}", "\n--- Logs ---"] + logs[-200:]
        if errors: summary.append("Err: "+str(errors))
        # ensure we still send final notify (if earlier send failed)
        if send_final_notify:
            notify_telegram(f"Deploy result: {'Success' if ok else 'Fail'} - {final_title}", "\n".join(summary), success=ok)
        try:
            from utils.notifier import notify_success, notify_error
            if ok: notify_success(summary)
            else: notify_error(summary)
        except Exception:
            print("\n".join(summary))
        sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
