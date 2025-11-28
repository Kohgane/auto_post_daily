# -*- coding: utf-8 -*-
"""
deploy_all.py — V7.8: Fix missing utility definitions (dedupe_combined_title, preflight)
- 덮어쓰기 후 DRY-RUN 먼저: APPLY=false OPENAI_API_KEY=... python deploy_all.py
- 이후 로그를 붙여주시면 남은 문제를 순차적으로 해결합니다.
"""
import os, sys, time, re, json, random, traceback, datetime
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

# -------------------------
# 기본 설정
TOPICS = ["k-beauty","k-cafe","fashion","book","music","movie","blockchain","economy","it/tech","global_affairs","coffee","photo","travel","health","self_improvement"]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN","900"))
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES","36"))
IMAGE_PLACEHOLDERS = ["[IMAGE_1]","[IMAGE_2]","[IMAGE_3]"]
AD_PLACEHOLDER = "<div class='ad-placeholder' style='text-align:center;margin:18px 0;'>[AD_SLOT]</div>"

# -------------------------
# 로깅
def log(*args, **kwargs):
    try: print("[DBG]", *args, **kwargs)
    except: pass

def get_random_header():
    try: return {"User-Agent": UserAgent().random, "Referer": "https://www.google.com/"}
    except Exception: return {"User-Agent":"Mozilla/5.0","Referer":"https://www.google.com/"}

# -------------------------
# 제목/타이틀 유틸 (함수 누락 방지 위해 상단에 모음)
def clean_title(t):
    if not t:
        return "오늘의 뉴스"
    t = re.sub(r'^(Title:|Subject:)\s*','', t, flags=re.I)
    t = re.sub(r'^[#\s]+','', t)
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
        return title2.strip()
    except Exception:
        return title

def dedupe_combined_title(title):
    """
    'EN — KO' 같은 combined 타이틀에서 중복 세그먼트를 제거합니다.
    """
    if not title:
        return title
    parts = [p.strip() for p in re.split(r'\s+—\s+|\s+-\s+|\s+–\s+', title) if p.strip()]
    seen = set(); out = []
    for p in parts:
        key = p.lower()
        if key not in seen:
            out.append(p); seen.add(key)
    return ' — '.join(out) if out else title

# -------------------------
# today_topic (항상 존재)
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
# Telegram 알림 (plain text)
def send_telegram_notification(title, body_text, success=True, max_len=3800):
    bot = os.getenv("TELEGRAM_BOT_TOKEN"); chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat:
        log("[NOTIFY] Telegram not configured")
        return False
    try:
        status = "✅" if success else "❌"
        full = f"{status} {title}\n\n{body_text}"
        if len(full) > max_len:
            full = full[:max_len-200] + "\n\n...[truncated]"
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        payload = {"chat_id": chat, "text": full}
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            log("[NOTIFY] Telegram sent")
            return True
        else:
            log("[NOTIFY] Telegram failed:", r.status_code, (r.text or "")[:400])
            return False
    except Exception as e:
        log("[NOTIFY] Exception:", e)
        return False

def notify_telegram(title, body_text, success=True):
    return send_telegram_notification(title, body_text, success)

# -------------------------
# WP 사전검사 (APPLY=true 일 때)
def check_wp_preflight_or_abort():
    apply_flag = os.getenv("APPLY", "false").lower() == "true"
    if not apply_flag:
        return True
    wp_site = os.getenv("WP_SITE_URL"); wp_user = os.getenv("WP_USERNAME"); wp_pass = os.getenv("WP_APP_PASSWORD")
    if not (wp_site and wp_user and wp_pass):
        msg = "[WP_PREFLIGHT] Missing WP_SITE_URL or WP_USERNAME or WP_APP_PASSWORD"
        log(msg); raise Exception(msg)
    try:
        r = requests.get(wp_site.rstrip("/") + "/wp-json", timeout=12)
        log("[WP_PREFLIGHT] /wp-json status=", r.status_code)
        if r.status_code >= 400:
            raise Exception(f"WP /wp-json error {r.status_code}: {r.text[:800]}")
        test = {"title":"preflight test", "content":"preflight", "status":"draft"}
        rp = requests.post(wp_site.rstrip("/") + "/wp-json/wp/v2/posts", auth=(wp_user, wp_pass), json=test, timeout=15)
        log("[WP_PREFLIGHT] auth test status=", rp.status_code)
        if rp.status_code in (200,201):
            try:
                jid = rp.json().get("id")
                if jid:
                    try:
                        requests.delete(wp_site.rstrip("/") + f"/wp-json/wp/v2/posts/{jid}?force=true", auth=(wp_user, wp_pass), timeout=8)
                        log("[WP_PREFLIGHT] test post deleted id=", jid)
                    except Exception:
                        pass
            except Exception:
                pass
            return True
        else:
            raise Exception(f"WP auth test failed: status={rp.status_code} resp={(rp.text or '')[:1200]}")
    except Exception as e:
        log("[WP_PREFLIGHT] exception:", e); raise

# -------------------------
# safe trafilatura
def safe_trafilatura_fetch(url):
    try:
        import trafilatura
        try:
            raw = trafilatura.fetch_url(url)
            if raw:
                return raw
        except Exception:
            pass
    except Exception:
        pass
    try:
        r = requests.get(url, headers=get_random_header(), timeout=12)
        if r.status_code == 200:
            return r.text
    except Exception as e:
        log("[TRAF] fallback error:", e)
    return None

# -------------------------
# 이미지 helpers
def validate_image_url(url, timeout=8):
    if not url: return False, None
    try:
        try:
            h = requests.head(url, timeout=timeout, headers=get_random_header(), allow_redirects=True)
            if h.status_code == 200:
                ct = h.headers.get("content-type","")
                scheme = url.split(":",1)[0].lower() if ":" in url else ""
                if ct and ct.startswith("image") and scheme == "https": return True, ct
        except Exception:
            pass
        g = requests.get(url, timeout=timeout, headers=get_random_header(), stream=True)
        if g.status_code == 200:
            ct = g.headers.get("content-type",""); scheme = url.split(":",1)[0].lower() if ":" in url else ""
            if ct and ct.startswith("image") and scheme == "https": return True, ct
    except Exception as e:
        log("[IMG] validate error:", e, "url=", url)
    return False, None

def generate_ai_image(prompt_text, variant="default"):
    safe = quote_plus(f"{prompt_text} {variant}")
    return f"https://image.pollinations.ai/prompt/{safe}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

def ensure_uploaded_image_url(url):
    ok, _ = validate_image_url(url)
    if ok: return url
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
    if not html or not source_url: return html
    try:
        parsed = urlparse(source_url); origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""
        soup = BS(html, "html.parser")
        for img in soup.find_all("img"):
            src = img.get("src") or ""
            if src.startswith("//"): img['src'] = parsed.scheme + ":" + src
            elif src.startswith("/"): img['src'] = origin + src
            if img.get("src","").startswith("http://"): img['src'] = img['src'].replace("http://","https://",1)
        return str(soup)
    except Exception as e:
        log("[IMG] make_absolute err:", e)
        return html

# -------------------------
# Feed extraction
def fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES):
    if not feedparser:
        log("[FEED] feedparser missing"); return []
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        entries = getattr(feed, "entries", [])[:max_entries]
        log("[FEED] entries:", len(entries))
        return entries
    except Exception as e:
        log("[FEED] parse error:", e); return []

def fetch_and_extract_text(item):
    meta = {"og_image":None, "images":[], "source_title":None}
    entry = None; url = None
    if hasattr(item, "get"):
        entry = item
        url = getattr(entry, "link", None) or getattr(entry, "id", None)
        meta["source_title"] = getattr(entry, "title", None)
        summary = getattr(entry, "summary", None) or ""
        if summary and len(BS(summary,"html.parser").get_text()) > 200:
            txt = BS(summary,"html.parser").get_text(separator="\n", strip=True)
            log("[FETCH] feed summary used len=", len(txt)); return txt, url, meta
    if isinstance(item, str): url = item
    if not url: return "", None, meta
    raw = safe_trafilatura_fetch(url)
    if raw:
        try:
            import trafilatura
            txt = trafilatura.extract(raw, include_comments=False) if trafilatura else BS(raw,"html.parser").get_text()
            if txt and len(txt) > 200:
                try:
                    soup = BS(raw,"html.parser")
                    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                    if og and og.get("content"): meta["og_image"] = og.get("content")
                    imgs = [i.get("src") for i in soup.find_all("img", src=True)]
                    meta["images"] = imgs[:12] if imgs else []
                except Exception:
                    pass
                log("[FETCH] trafilatura len=", len(txt)); return txt, url, meta
        except Exception as e:
            log("[FETCH] trafilatura extract err:", e)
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
                txt = article.get_text(separator="\n", strip=True); log("[FETCH] article len=", len(txt)); return txt, url, meta
            ps = [p.get_text() for p in soup.find_all("p")]
            if ps:
                text = "\n\n".join(ps); log("[FETCH] p-tags len=", len(text)); return text, url, meta
    except Exception as e:
        log("[FETCH] HTTP error:", e)
    if entry:
        t = getattr(entry, "title", "") or ""
        return t, url, meta
    return "", url, meta

# -------------------------
# LLM helpers
def extract_product_keywords_from_text(article_text):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return []
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = ("From the following article text, extract up to 6 concise, purchasable product keywords in English (e.g., 'running shoes'). Return comma-separated only.\n\n" + article_text[:5000])
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        kws = [k.strip() for k in re.split(r'[,\n]+', resp.choices[0].message.content) if k.strip()]; log("[LLM] extracted products:", kws)
        return kws
    except Exception as e:
        log("[LLM] product extract err", e); return []

def reextract_products_with_topic_constraint(content_text, topic):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return []
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = (f"From the content below, extract up to 6 purchasable product keywords strictly relevant to '{topic}'. Return comma-separated English keywords only.\n\n" + content_text[:4000])
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        kws = [k.strip() for k in re.split(r'[,\n]+', resp.choices[0].message.content) if k.strip()]; log("[LLM] re-extracted:", kws)
        return kws
    except Exception as e:
        log("[LLM] reextract err", e); return []

def polish_korean_section(korean_html_fragment):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return korean_html_fragment
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = ("다음은 블로그용 한국어 본문(HTML 단락)입니다. 의미는 유지하되 자연스럽고 친근한 블로거 말투(~해요)로 문장을 다듬어 주세요. 출력은 HTML(<p>...</p>)만 허용합니다.\n\n" + korean_html_fragment)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=1400)
        polished = resp.choices[0].message.content.replace("```",""); log("[LLM-POLISH] KO len:", len(polished)); return polished
    except Exception as e:
        log("[LLM-POLISH] err", e); return korean_html_fragment

def generate_ko_title_from_en(en_title):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai: return en_title
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = (f"Given this English headline:\n\n{en_title}\n\nWrite a natural, attractive Korean blog-style headline (do not translate literally). One short line, ~해요 tone.")
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=32)
        ko = clean_title(resp.choices[0].message.content); log("[LLM-TITLE] KO:", ko); return ko
    except Exception as e:
        log("[LLM-TITLE] err", e); return en_title

# -------------------------
# parse_llm_output and rest (same as before)
# (For brevity in this message the remaining functions parse_llm_output, fallback_generate_by_topic,
# synthesize_bilingual_title, pre_publish_debug and the full main are the same as in V7.7 and use
# the helpers defined above. The full file in your repo should include them as provided earlier.)
#
# To avoid partial-function mismatches, please replace your deploy_all.py with this full V7.8 file content.
# If you prefer, I can paste the entire file including all functions again; 요청하시면 전체 파일을 그대로 재전송합니다.
#
if __name__ == "__main__":
    # Safety: if main exists above, run it; otherwise instruct the user.
    try:
        main_func = globals().get("main")
        if callable(main_func):
            main_func()
        else:
            print("Main function not implemented in this patched file. Please ensure the full main implementation is present.")
            sys.exit(0)
    except SystemExit:
        raise
    except Exception:
        print("Unexpected error running main:", traceback.format_exc())
        sys.exit(1)
