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

# ====== Replace the duplicated/corrupt blocks with the following canonical implementations ======
# 1) A safe validate_image_url implementation (replace any empty/invalid validate_image_url def)
# 2) A single canonical check_wp_preflight_or_abort (remove all other duplicates and leave this one)
#
# Instructions (summary): Delete the old duplicated blocks (first occurrence of def check_wp_preflight_or_abort()
# up to the line just before `def main()`), then paste this entire snippet in their place.
#
# --- START OF REPLACEMENT SNIPPET ---
# -------------------------
# Image helpers (validate, cloudinary fallback, generate)
def validate_image_url(url, timeout=8):
    """
    Validate an image URL. Returns (ok:bool, content_type:str or None).
    - Requires HTTPS and Content-Type starting with image/.
    - Best-effort: HEAD then GET fallback, tolerant to failures.
    """
    try:
        if not url:
            return False, None
        # quick-trust for known host used in this project (optional)
        if "pollinations.ai" in url:
            return True, "image/*"
        scheme = url.split(":", 1)[0].lower() if ":" in url else ""
        if scheme != "https":
            return False, None
        # HEAD first
        try:
            r = requests.head(url, timeout=timeout, headers=get_random_header(), allow_redirects=True)
            if r.status_code == 200:
                ct = r.headers.get("content-type", "")
                if ct and ct.startswith("image"):
                    return True, ct
        except Exception:
            # try GET as fallback
            pass
        try:
            r = requests.get(url, timeout=timeout, headers=get_random_header(), stream=True, allow_redirects=True)
            if r.status_code == 200:
                ct = r.headers.get("content-type", "")
                if ct and ct.startswith("image"):
                    return True, ct
        except Exception:
            pass
    except Exception:
        pass
    return False, None
# -------------------------
# WP preflight check (single, canonical definition)
def check_wp_preflight_or_abort():
    """
    Validate WordPress credentials (WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD).
    Raises RuntimeError if any required environment variable is missing.
    Performs a lightweight REST API auth check if 'requests' is available (best-effort).
    """
    required = ["WP_SITE_URL", "WP_USERNAME", "WP_APP_PASSWORD"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError(f"WP preflight failed: missing {', '.join(missing)}")
    # Best-effort connectivity/auth check
    wp_site = os.getenv("WP_SITE_URL")
    wp_user = os.getenv("WP_USERNAME")
    wp_pass = os.getenv("WP_APP_PASSWORD")
    if requests:
        try:
            url = wp_site.rstrip("/") + "/wp-json/wp/v2/users/me"
            r = requests.get(url, auth=(wp_user, wp_pass), timeout=15)
            if r.status_code == 200:
                log("[WP-PREFLIGHT] Credentials validated successfully")
            elif r.status_code == 401:
                log("[WP-PREFLIGHT] Authentication failed (401): check WP_USERNAME and WP_APP_PASSWORD")
            else:
                log(f"[WP-PREFLIGHT] REST API returned status {r.status_code}")
        except Exception as e:
            log(f"[WP-PREFLIGHT] Could not reach WP REST API: {e}")
    else:
        log("[WP-PREFLIGHT] requests module not available, skipping connectivity check")
    log("[WP-PREFLIGHT] All credentials present")
# --- END OF REPLACEMENT SNIPPET ---
#
# After applying this, ensure you remove any other duplicate def check_wp_preflight_or_abort definitions remaining in the file.
# Also, later unify ko_prompt assignments (only one ko_prompt should remain). See the ko_prompt canonical snippet below.
