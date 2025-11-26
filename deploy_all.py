# -*- coding: utf-8 -*-
"""
deploy_all.py — V7.4 (한글 주석 포함, 통합본)
기능 요약 (한국어)
- Feed 집계(여러 기사 병합) → 영어(EN) 본문 생성 → 한국어(KO) 번역/요약/결론 생성
- 이미지 후보(og/image 태그, article img 등) 수집 → 검증(HTTPS + content-type) → Cloudinary 폴백 → 본문 삽입(클릭 시 출처 이동)
- 제품 추천(product_keywords) 우선 사용, 부족 시 topic-제한 재추출로 5~6개 확보 및 외부 구매 링크(쿠팡/아마존) 연결
- 제목: EN 결론형 제목 생성 → KO 자연스러운 제목(블로거체) 생성 → "EN — KO" 병합(중복 제거)
- WP 사전검사(preflight): APPLY=true인 경우 WP 자격증명/인증 테스트를 수행하고 실패 시 명확한 에러를 내보냄
- Telegram 알림(성공/실패): TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID 환경변수로 요약 로그 전송
- 한국어 문장 폴리싱 강력화(블로거 말투, ~해요)
사용법
- 먼저 DRY-RUN: APPLY=false OPENAI_API_KEY=... python deploy_all.py
- 검증 후 APPLY=true로 실제 퍼블리시
주의: 이 파일에 시크릿 값(키)은 절대 포함하지 마세요.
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

# Optional imports (없으면 일부 기능은 폴백)
try:
    import openai
    import trafilatura
    import requests
    import feedparser
    from fake_useragent import UserAgent
except Exception:
    openai = trafilatura = requests = feedparser = UserAgent = None

# -------------------------
# 설정
TOPICS = [
    "k-beauty","k-cafe","fashion","book","music","movie",
    "blockchain","economy","it/tech","global_affairs","coffee",
    "photo","travel","health","self_improvement"
]
MIN_HTML_TEXT_LEN = int(os.getenv("MIN_HTML_TEXT_LEN", "900"))
MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES", "8"))
IMAGE_PLACEHOLDERS = ["[IMAGE_1]","[IMAGE_2]","[IMAGE_3]"]

# -------------------------
# 로깅 헬퍼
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

# -------------------------
# 제목 관련 헬퍼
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
        return title2.strip()
    except Exception:
        return title

def dedupe_combined_title(title):
    if not title:
        return title
    parts = [p.strip() for p in re.split(r'\s+—\s+|\s+-\s+|\s+–\s+', title) if p.strip()]
    seen = set(); out = []
    for p in parts:
        key = p.lower()
        if key not in seen:
            out.append(p); seen.add(key)
    return ' — '.join(out) if out else title

def today_topic():
    offset = int(os.getenv("ROTATION_OFFSET") or "0")
    day_index = int((time.time() + offset * 86400) / 86400)
    idx = day_index % len(TOPICS)
    log(f"[DBG-TOPIC] ts={int(time.time())} offset_days={offset} idx={idx} topic={TOPICS[idx]}")
    return TOPICS[idx]

def get_feed_url_for_topic(topic):
    q = quote_plus(f"{topic} when:7d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"

# -------------------------
# Telegram 알림 (통합된 함수)
def send_telegram_notification(title, body_text, success=True, max_len=3900):
    """
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID 필요. 메시지 길이 자동 절단.
    기존 코드에서 notify_telegram 호출을 사용했으므로 alias도 제공함.
    """
    bot = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not bot or not chat:
        log("[NOTIFY] Telegram 미설정 - TELEGRAM_BOT_TOKEN 또는 TELEGRAM_CHAT_ID 없음")
        return False
    try:
        status_emoji = "✅" if success else "❌"
        full = f"{status_emoji} {title}\n\n{body_text}"
        if len(full) > max_len:
            full = full[:max_len-200] + "\n\n...[truncated]"
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        payload = {"chat_id": chat, "text": full, "parse_mode": "MarkdownV2"}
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

# alias: 기존 notify_telegram(...) 호출을 호환시키기 위함
def notify_telegram(title, body_text, success=True):
    return send_telegram_notification(title, body_text, success=success)

# -------------------------
# WP 사전 검사 (APPLY=true일 때만)
def check_wp_preflight_or_abort():
    apply_flag = os.getenv("APPLY", "false").lower() == "true"
    if not apply_flag:
        return True
    wp_site = os.getenv("WP_SITE_URL")
    wp_user = os.getenv("WP_USERNAME")
    wp_pass = os.getenv("WP_APP_PASSWORD")
    if not (wp_site and wp_user and wp_pass):
        msg = "[WP_PREFLIGHT] WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD 중 하나가 누락되어 있습니다."
        log(msg)
        raise Exception(msg)
    try:
        url = wp_site.rstrip("/") + "/wp-json"
        r = requests.get(url, timeout=12)
        log("[WP_PREFLIGHT] GET /wp-json status=", r.status_code)
        if r.status_code >= 400:
            raise Exception(f"WP /wp-json 응답 오류 {r.status_code}: {(r.text or '')[:800]}")
        # 간단한 인증 테스트: 임시 draft 생성 후 삭제 시도
        test_payload = {"title":"preflight test","content":"preflight check","status":"draft"}
        rp = requests.post(wp_site.rstrip("/") + "/wp-json/wp/v2/posts", auth=(wp_user, wp_pass), json=test_payload, timeout=15)
        log("[WP_PREFLIGHT] auth test status=", rp.status_code)
        if rp.status_code in (200,201):
            try:
                jid = rp.json().get("id")
                if jid:
                    try:
                        requests.delete(wp_site.rstrip("/") + f"/wp-json/wp/v2/posts/{jid}?force=true", auth=(wp_user, wp_pass), timeout=8)
                        log("[WP_PREFLIGHT] test post 삭제 id=", jid)
                    except Exception:
                        pass
            except Exception:
                pass
            return True
        else:
            raise Exception(f"WP 인증 테스트 실패: status={rp.status_code} resp={(rp.text or '')[:1200]}")
    except Exception as e:
        log("[WP_PREFLIGHT] 예외:", e)
        raise

# -------------------------
# Feed 및 본문 추출
def fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES):
    if not feedparser:
        log("[FEED] feedparser 미설치")
        return []
    try:
        feed = feedparser.parse(get_feed_url_for_topic(topic))
        entries = getattr(feed, "entries", [])[:max_entries]
        log("[FEED] 피드 항목 수:", len(entries))
        return entries
    except Exception as e:
        log("[FEED] 파싱 오류:", e)
        return []

def fetch_and_extract_text(item):
    """
    피드 항목 또는 URL을 받아 텍스트와 메타(og_image, images 리스트, source_title) 반환
    """
    meta = {"og_image": None, "images": [], "source_title": None}
    entry = None; url = None
    if hasattr(item, "get"):
        entry = item
        url = getattr(entry, "link", None) or getattr(entry, "id", None)
        meta["source_title"] = getattr(entry, "title", None)
        summary = getattr(entry, "summary", None) or ""
        if summary and len(BS(summary, "html.parser").get_text()) > 200:
            txt = BS(summary, "html.parser").get_text(separator="\n", strip=True)
            log("[FETCH] feed summary 사용 len=", len(txt))
            return txt, url, meta
    if isinstance(item, str):
        url = item
    if not url:
        return "", None, meta
    # trafilatura 시도
    if trafilatura:
        try:
            raw = trafilatura.fetch_url(url, timeout=20)
            if raw:
                txt = trafilatura.extract(raw, include_comments=False)
                if txt and len(txt) > 200:
                    try:
                        soup = BS(raw, "html.parser")
                        og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                        if og and og.get("content"): meta["og_image"] = og.get("content")
                        imgs = [i.get("src") for i in soup.find_all("img", src=True)]
                        meta["images"] = imgs[:6] if imgs else []
                    except Exception:
                        pass
                    log("[FETCH] trafilatura 추출 len=", len(txt))
                    return txt, url, meta
        except Exception as e:
            log("[FETCH] trafilatura 오류:", e)
    # fallback: 직접 GET 후 p 태그로 추출
    try:
        r = requests.get(url, headers=get_random_header(), timeout=12)
        if r.status_code == 200:
            soup = BS(r.text, "html.parser")
            og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
            if og and og.get("content"): meta["og_image"] = og.get("content")
            imgs = [i.get("src") for i in soup.find_all("img", src=True)]
            meta["images"] = imgs[:6] if imgs else []
            article = soup.find("article") or soup.find("main")
            if article:
                txt = article.get_text(separator="\n", strip=True)
                log("[FETCH] article/main 추출 len=", len(txt)); return txt, url, meta
            ps = [p.get_text() for p in soup.find_all("p")]
            if ps:
                text = "\n\n".join(ps); log("[FETCH] p-tags 추출 len=", len(text)); return text, url, meta
    except Exception as e:
        log("[FETCH] HTTP fetch 오류:", e)
    if entry:
        t = getattr(entry, "title", "") or ""
        return t, url, meta
    return "", url, meta

# -------------------------
# 이미지 처리 (검증, Cloudinary 업로드 폴백, 생성)
def validate_image_url(url, timeout=8):
    if not url:
        return False, None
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
        log("[IMG] validate error:", e, "url=", url)
    return False, None

def generate_ai_image(prompt_text):
    safe = quote_plus(prompt_text)
    return f"https://image.pollinations.ai/prompt/{safe}%20high%20quality%20realistic%204k%20{random.randint(1,9999)}"

def ensure_uploaded_image_url(url):
    """
    이미지가 유효한 https 이미지면 그대로 반환.
    아니면 Cloudinary 업로드 시도(환경변수 필요). 업로드 성공 시 secure_url 반환.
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
        log("[IMG] cloud helper 에러:", e)
    return None

def ensure_uploaded_image_data_from_generated(prompt):
    gen = generate_ai_image(prompt)
    cloud = ensure_uploaded_image_url(gen)
    return cloud or gen

def image_tag(url, alt, link_target=None):
    tgt = link_target or url or "#"
    return f"<div style='text-align:center;margin:16px 0;'><a href='{tgt}' target='_blank' rel='noopener noreferrer'><img src='{url}' alt='{alt}' style='width:100%;max-width:800px;border-radius:8px;'></a></div>"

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
        log("[IMG] make_images_absolute error:", e)
        return html

# -------------------------
# LLM 관련 헬퍼(제품 추출, KO 폴리시, 제목 생성)
def extract_product_keywords_from_text(article_text):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return []
    try:
        prompt = ("From the following article text, extract up to 6 concise physical purchasable product keywords in English (e.g., 'running shoes'). Output comma-separated only.\n\n" + article_text[:5000])
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        kw_text = resp.choices[0].message.content
        kw_list = [k.strip() for k in re.split(r'[,\n]+', kw_text) if k.strip()]
        log("[LLM] extracted product keywords:", kw_list)
        return kw_list
    except Exception as e:
        log("[LLM] product extraction error:", e)
        return []

def reextract_products_with_topic_constraint(content_text, topic, max_try=1):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return []
    try:
        prompt = (f"From the content below, extract up to 6 purchasable product keywords strictly relevant to '{topic}'. Return comma-separated English keywords only.\n\nContent:\n" + content_text[:4000])
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=200)
        kw_text = resp.choices[0].message.content
        kws = [k.strip() for k in re.split(r'[,\n]+', kw_text) if k.strip()]
        log("[LLM] re-extracted:", kws)
        return kws
    except Exception as e:
        log("[LLM] reextract error:", e)
        return []

def polish_korean_section(korean_html_fragment):
    """
    강력한 한글 폴리시: 블로거 말투 (~해요), 문장 흐름 개선, 불필요 반복 제거
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return korean_html_fragment
    try:
        prompt = (
            "다음은 블로그용 한국어 본문(HTML 단락)입니다. 의미를 유지하면서 자연스럽고 친근한 블로거 말투(‘~해요’)로 문장을 다듬어 주세요. "
            "직역투를 제거하고 문장 흐름을 부드럽게 하며, 필요하면 간단한 연결 문장을 추가하세요. 출력은 HTML 형식(단락은 <p>...</p>)만 허용합니다.\n\n"
            + korean_html_fragment
        )
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=1200)
        polished = resp.choices[0].message.content.replace("```","")
        log("[LLM-POLISH] polished KO len:", len(polished))
        return polished
    except Exception as e:
        log("[LLM-POLISH] exception:", e)
        return korean_html_fragment

def generate_ko_title_from_en(en_title):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        return en_title
    try:
        client = openai.OpenAI(api_key=api_key)
        prompt = (
            f"다음 영어 제목을 바탕으로 한국어 블로그에 어울리는 자연스러운 한 줄 제목을 만들어 주세요. "
            f"직역하지 말고 한국 독자에게 매력적으로 들리게 표현하세요. 영어 제목:\n\n{en_title}\n\n한 줄만 출력하세요."
        )
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=32)
        ko_title = clean_title(resp.choices[0].message.content)
        log("[LLM-TITLE] KO title generated:", ko_title)
        return ko_title
    except Exception as e:
        log("[LLM-TITLE] KO generation error:", e)
        return en_title

# -------------------------
# Parse LLM output (EN + KO 분리, JSON 추출, 이미지 자리표 처리)
def parse_llm_output(raw_body, topic, fallback_source_url, fallback_meta):
    if not raw_body:
        raw_body = ""
    json_meta = {}
    # fenced JSON 우선 추출
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw_body, flags=re.S)
    if m:
        try:
            json_meta = json.loads(m.group(1)); raw_body = raw_body.replace(m.group(0), ""); log("[PARSE] json parsed (fenced)")
        except Exception as e:
            log("[PARSE] json parse error:", e); json_meta = {}
    else:
        blocks = re.findall(r"\{(?:[^{}]|\{[^{}]*\})*\}", raw_body, flags=re.S)
        for b in reversed(blocks):
            if '"product_keywords"' in b or '"recommended_cafes"' in b:
                try:
                    json_meta = json.loads(b); raw_body = raw_body.replace(b, ""); log("[PARSE] json parsed (loose)"); break
                except Exception:
                    continue
    # EN/KO 구분: 한글(한글유니코드)이 등장하는 위치 기준으로 분리
    en_part = ""; ko_part = ""
    if re.search(r'[\uac00-\ud7a3]', raw_body):
        m = re.search(r'[\uac00-\ud7a3]', raw_body)
        idx = m.start()
        # 앞부분 일부를 EN으로, 나머지를 KO로 추정
        en_part = raw_body[:max(0, idx-40)].strip()
        ko_part = raw_body[max(0, idx-40):].strip()
    else:
        en_part = raw_body; ko_part = ""
    def wrap_html_fragment(fragment):
        paragraphs = [p.strip() for p in re.split(r'\n{2,}', fragment) if p.strip()]
        out = []
        for p in paragraphs:
            if p.strip().startswith("<") and ("<p" in p or "<h" in p or "<div" in p):
                out.append(p)
            else:
                out.append("<p>" + BS(p, "html.parser").get_text() + "</p>")
        return "\n".join(out)
    en_html = wrap_html_fragment(en_part)
    ko_html = wrap_html_fragment(ko_part)
    # KO 폴리시
    try:
        if ko_html and re.search(r'[\uac00-\ud7a3]', ko_html):
            ko_html = polish_korean_section(ko_html)
    except Exception as e:
        log("[PARSE] polish exception:", e)
    final_html_body = en_html + ("\n<hr/>\n" + ko_html if ko_html else "")
    # 이미지 자리표 처리: product_images, fallback_meta, generated image 우선
    for i in range(1,4):
        patterns = [fr'\[IMAGE_{i}\]', fr'\[IMAGE-{i}\]', fr'\[IMAGE {i}\]', fr'\[image_{i}\]', fr'\[image-{i}\]']
        for pat in patterns:
            if re.search(pat, final_html_body, flags=re.I):
                seed = None
                try:
                    seed = (json_meta.get("product_keywords", [])[i-1]) if json_meta.get("product_keywords") else None
                except Exception:
                    seed = None
                if not seed: seed = topic
                cand_urls = []
                if json_meta.get("product_images") and len(json_meta.get("product_images")) >= i:
                    cand_urls.append(json_meta["product_images"][i-1])
                if fallback_meta and fallback_meta.get("og_image"):
                    cand_urls.append(fallback_meta.get("og_image"))
                if fallback_meta and fallback_meta.get("images"):
                    cand_urls.extend(fallback_meta.get("images"))
                chosen = None
                for c in cand_urls:
                    if not c: continue
                    up = ensure_uploaded_image_url(c)
                    if up:
                        chosen = up; break
                if not chosen:
                    gen = ensure_uploaded_image_data_from_generated(seed)
                    chosen = gen
                img_html = image_tag(chosen, seed, link_target=fallback_source_url or chosen)
                final_html_body = re.sub(pat, img_html, final_html_body, flags=re.I)
    # 제품 섹션 구성 (목표 5~6개)
    products_html = ""
    prod_kw = json_meta.get("product_keywords") or []
    if not prod_kw:
        prod_kw = extract_product_keywords_from_text(BS(final_html_body, "html.parser").get_text())
    if len(prod_kw) < 5:
        more = reextract_products_with_topic_constraint(BS(final_html_body, "html.parser").get_text(), topic)
        for mkw in more:
            if mkw not in prod_kw: prod_kw.append(mkw)
    if prod_kw:
        parts = ["<div style='margin-top:40px;padding-top:20px;border-top:2px dashed #eee;'><h3 style='text-align:center;'>🛒 Recommended Products</h3>"]
        for kw in prod_kw[:6]:
            enc = quote_plus(kw)
            pimg = None
            try:
                if json_meta.get("product_images") and isinstance(json_meta.get("product_images"), list):
                    idx = prod_kw.index(kw)
                    if len(json_meta.get("product_images")) > idx:
                        pimg = ensure_uploaded_image_url(json_meta.get("product_images")[idx])
            except Exception:
                pimg = None
            if not pimg:
                pimg = ensure_uploaded_image_url(generate_ai_image(kw)) or generate_ai_image(kw)
            coupang = f"https://www.coupang.com/np/search?component=&q={enc}"
            amazon = f"https://www.amazon.com/s?k={enc}"
            parts.append("<div style='text-align:center;margin:18px 0;'>")
            parts.append(f"<a href='{coupang}' target='_blank' rel='noopener noreferrer'><img src='{pimg}' style='width:80%;max-width:300px;border-radius:8px;'></a>")
            parts.append("<div><b>" + BS(kw,"html.parser").get_text() + "</b></div>")
            parts.append("<div style='margin-top:6px;'><a href='" + coupang + "' target='_blank' rel='noopener noreferrer' style='color:#e61e25;'>Buy (Coupang)</a> &nbsp;")
            parts.append("<a href='" + amazon + "' target='_blank' rel='noopener noreferrer' style='color:#ff9900;'>Buy (Amazon)</a></div>")
            parts.append("</div>")
        parts.append("</div>")
        products_html = "\n".join(parts)
    # 카페 섹션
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
                parts.append("<b>" + BS(name,"html.parser").get_text() + "</b><br>")
                if note: parts.append("<div style='font-size:0.95em;color:#555;margin-top:6px;'>" + BS(note,"html.parser").get_text() + "</div>")
                if addr: parts.append("<div style='font-size:0.9em;color:#666;'>" + addr + "</div>")
                if maps: parts.append("<div><a href='" + maps + "' target='_blank' rel='noopener noreferrer'>View on map</a></div>")
                parts.append("</div>")
            except Exception as e:
                log("[PARSE-CAFE] error:", e, "item=", cafe); continue
        parts.append("</div)"); cafes_html = "\n".join(parts)
    return final_html_body, json_meta.get("title_ko") if json_meta.get("title_ko") else None, json_meta, cafes_html, products_html

# -------------------------
# 대체 생성(피드 부족 시)
def fallback_generate_by_topic(topic, feed_titles):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or not openai:
        header = "Generated summary for topic: " + topic + "\n\n"
        for t in feed_titles[:6]: header += "- " + t + "\n"
        header += "\nAuto-generated due to missing source."
        return header
    try:
        prompt = ("Using these headlines, write a long English article (HTML fragments) and include placeholders [IMAGE_1..3] and JSON at end with product_keywords and recommended_cafes.\n\nHeadlines:\n" + "\n".join(feed_titles[:12]) + "\n\nTopic: " + topic)
        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=8000)
        return resp.choices[0].message.content
    except Exception as e:
        log("[FALLBACK] error:", e)
        return "Auto-generated summary for " + topic

# -------------------------
# 제목 합성 (EN 선호, KO는 EN에서 생성)
def synthesize_bilingual_title(feed_entries, en_text, topic):
    en_title = None
    for e in (feed_entries or []):
        t = getattr(e, "title", None)
        if t:
            en_title = BS(t, "html.parser").get_text().strip()
            break
    api_key = os.getenv("OPENAI_API_KEY")
    if not en_title and api_key and openai and en_text:
        try:
            client = openai.OpenAI(api_key=api_key)
            prompt = "Synthesize a concise, clickable English headline for this article (one line):\n\n" + en_text[:3000]
            resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":prompt}], max_tokens=32)
            en_title = resp.choices[0].message.content.strip(); log("[TITLE] EN synthesized")
        except Exception as e:
            log("[TITLE] en error:", e)
    if not en_title: en_title = "Today's News"
    ko_title = generate_ko_title_from_en(en_title)
    combined = f"{en_title} — {ko_title}"; combined = dedupe_combined_title(combined); combined = sanitize_title_year(combined)
    return combined, en_title, ko_title

# -------------------------
# 프리 퍼블리시 디버그
def pre_publish_debug(title, html):
    try:
        txt = BS(html, "html.parser").get_text()[:1000].strip()
        log("[PRE-PUB] Title:", title); log("[PRE-PUB] snippet:", txt[:400].replace("\n"," "))
        img_count = len(BS(html, "html.parser").find_all("img"))
        log("[PRE-PUB] images found:", img_count)
        if not txt or len(txt) < 300: log("[PRE-PUB] WARNING: short content len", len(txt))
        return True
    except Exception as e:
        log("[PRE-PUB] debug error:", e); return True

# -------------------------
# 메인 오케스트레이션
def main():
    errors = []; logs = []; wp_link = blog_link = "-"; final_title = "N/A"
    print("!!! deploy_all.py V7.4 STARTED !!!")
    try:
        env_cat = os.getenv("CATEGORY", "auto").strip()
        topic = today_topic() if env_cat == "auto" else (env_cat if env_cat in TOPICS else today_topic())
        logs.append("Topic: " + topic)
        try:
            from content.generators import build_post
            post = build_post(topic, {}) or {}
        except Exception:
            post = {"title":"", "html":""}
        # 피드 수집 및 집계
        feed_entries = fetch_feed_entries(topic, max_entries=MAX_FEED_ENTRIES)
        aggregated_texts = []; candidates = []; feed_titles = []
        for e in feed_entries:
            try:
                txt, url, meta = fetch_and_extract_text(e)
                if txt:
                    candidates.append((len(txt), txt, url, meta))
                    aggregated_texts.append(f"--- SOURCE: {getattr(e,'title','')}\n{txt}\n--- URL: {getattr(e,'link','')}\n")
                feed_titles.append(getattr(e, "title", "") or "")
            except Exception as ex:
                log("[MAIN] entry extract ex", ex)
        # 스텁 안의 앵커도 시도
        try:
            soup = BS(post.get("html","") or "", "html.parser")
            anchors = [a['href'] for a in soup.find_all("a", href=True) if a['href'].startswith("http")]
            for a in anchors[:4]:
                try:
                    txt, url, meta = fetch_and_extract_text(a)
                    if txt: candidates.append((len(txt), txt, url, meta)); aggregated_texts.append(f"--- ANCHOR: {a}\n{txt}\n")
                except:
                    pass
        except Exception:
            pass
        candidates.sort(reverse=True, key=lambda x: x[0])
        best_len = best_text = best_url = best_meta = None
        if candidates:
            best_len, best_text, best_url, best_meta = candidates[0]; log("[MAIN] best len", best_len, "url", best_url)
        else:
            log("[MAIN] no candidates")
        source_insufficient = False
        if not best_text or (best_len or 0) < MIN_HTML_TEXT_LEN:
            source_insufficient = True; log("[MAIN] source insufficient", best_len)
        aggregated_source = "\n\n".join(aggregated_texts) if aggregated_texts else (best_text or "")
        if source_insufficient and not aggregated_source:
            aggregated_source = "\n".join(feed_titles)[:800]
        # LLM 생성(EN 집계 -> KO)
        raw_body = ""; used_source = None; json_meta = {}
        if source_insufficient:
            raw_body = fallback_generate_by_topic(topic, feed_titles); used_source = None
        else:
            api_key = os.getenv("OPENAI_API_KEY")
            if api_key and openai:
                client = openai.OpenAI(api_key=api_key)
                en_prompt = ("You are an expert writer. Using the AGGREGATED SOURCE below (multiple articles), produce a long, in-depth English article HTML fragment. "
                             "Strict: output only HTML fragments. Insert placeholders [IMAGE_1],[IMAGE_2],[IMAGE_3]. Insert [AD] for ad breaks. "
                             "At the VERY END include a fenced JSON with product_keywords, recommended_cafes, product_images (optional). AGGREGATED_START\n"
                             + aggregated_source[:20000] + "\nAGGREGATED_END")
                try:
                    resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":en_prompt}], max_tokens=8000)
                    en_raw = resp.choices[0].message.content or ""
                    log("[LLM] EN raw len:", len(en_raw))
                except Exception as e:
                    log("[LLM] EN generation error:", e); en_raw = best_text or ""
                if len(BS(en_raw, "html.parser").get_text().strip()) < 600:
                    log("[LLM] EN brief => regen stronger")
                    try:
                        stronger = ("Write a very long and detailed English article (HTML) about the AGGREGATED SOURCE. Ensure 800+ words in English section. Insert [IMAGE_1..3] and end with JSON.")
                        resp = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":stronger + "\n\nAGG:\n" + aggregated_source[:24000]}], max_tokens=10000)
                        en_raw = resp.choices[0].message.content or en_raw
                        log("[LLM] EN raw after regen len:", len(en_raw))
                    except Exception as e:
                        log("[LLM] EN regen failed:", e)
                # JSON 추출
                m = re.search(r"```json\s*(\{.*?\})\s*```", en_raw, flags=re.S)
                if m:
                    try:
                        json_meta = json.loads(m.group(1)); en_raw = en_raw.replace(m.group(0), ""); log("[LLM] json_meta parsed")
                    except Exception as e:
                        log("[LLM] json parse error:", e); json_meta = {}
                # KO 생성(번역 + 요약 + 결론)
                ko_html = ""
                try:
                    ko_prompt = ("Translate and rewrite the following English article into natural friendly Korean (~해요). "
                                 "Preserve meaning; add a short Korean summary and conclusion at the end. Output only HTML paragraphs (<p>..</p>).\n\n" + en_raw[:16000])
                    kto = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":ko_prompt}], max_tokens=3000)
                    ko_html = kto.choices[0].message.content or ""
                    log("[LLM] KO len:", len(ko_html))
                except Exception as e:
                    log("[LLM] KO generation failed:", e)
                raw_body = en_raw + ("\n\n<hr/>\n\n" + ko_html if ko_html else ""); used_source = best_url
            else:
                raw_body = best_text or fallback_generate_by_topic(topic, feed_titles); used_source = best_url
        # 파싱
        final_body, title_from_json, parsed_json_meta, cafes_html, products_html = parse_llm_output(raw_body, topic, used_source, best_meta or {})
        if parsed_json_meta:
            json_meta = parsed_json_meta
        # 본문 이미지 최소 2개 확보
        img_count = len(BS(final_body, "html.parser").find_all("img"))
        if img_count < 2:
            inserts = []
            for i in range(2 - img_count):
                gen = ensure_uploaded_image_data_from_generated(topic + " " + str(i))
                inserts.append(image_tag(gen, topic + " image", link_target=used_source or gen))
            final_body = "\n".join(inserts) + "\n" + final_body
        # 제목 합성
        combined_title, en_title, ko_title = synthesize_bilingual_title(feed_entries, final_body, topic)
        if title_from_json:
            combined_title = f"{en_title} — {title_from_json}" if en_title else title_from_json
            combined_title = dedupe_combined_title(combined_title)
        final_title = sanitize_title_year(combined_title or "오늘의 뉴스"); log("[MAIN] final title:", final_title)
        # hero 이미지 구성 (Cloudinary 업로드 우선)
        hero_img = None
        if best_meta and best_meta.get("og_image"):
            hero_img = ensure_uploaded_image_url(best_meta.get("og_image")) or best_meta.get("og_image")
        if used_source and not hero_img:
            try:
                r = requests.get(used_source, headers=get_random_header(), timeout=10)
                if r.status_code == 200:
                    soup = BS(r.text, "html.parser")
                    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name":"og:image"})
                    if og and og.get("content"): hero_img = ensure_uploaded_image_url(og.get("content")) or og.get("content")
            except Exception:
                pass
        if not hero_img:
            hero_img = ensure_uploaded_image_data_from_generated(topic)
        hero_link = used_source or best_url or "#"
        hero_html = f"<div style='margin-bottom:20px;'><a href='{hero_link}' target='_blank' rel='noopener noreferrer'><img src='{hero_img}' alt='hero' style='width:100%;border-radius:12px;'></a></div>"
        # 조립
        post_html = hero_html + final_body
        if cafes_html: post_html += cafes_html
        if products_html: post_html += products_html
        if used_source: post_html += f"<div style='margin-top:10px;font-size:0.85em;color:#666;'>Source: <a href='{used_source}' target='_blank' rel='noopener noreferrer'>{used_source}</a></div>"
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
        out_dir = "out"; os.makedirs(out_dir, exist_ok=True)
        filename = os.path.join(out_dir, f"{slug or 'post'}.html")
        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"<!-- Title: {final_title} -->\n")
            f.write(out_html)
        logs.append("Generated artifact: " + filename)
        pre_publish_debug(final_title, out_html)
        # 실제 게시 전 WP preflight 검사 (APPLY=true일 때만)
        if not apply_flag:
            logs.append("APPLY=false -> dry-run, publishing skipped")
            # 드라이런일 때도 요약 Telegram 전송(선택사항)
            notify_telegram(f"[DRY-RUN] {final_title}", f"Topic: {topic}\nFile: {filename}\nUsed source: {used_source}\nEN_len: {len(BS(raw_body,'html.parser').get_text())}\nKO_len: {len(BS(raw_body,'html.parser').get_text())}")
        else:
            try:
                # WP 사전검사 통과해야만 publish 진행
                check_wp_preflight_or_abort()
                wp_site = os.getenv("WP_SITE_URL")
                wp_user = os.getenv("WP_USERNAME"); wp_app = os.getenv("WP_APP_PASSWORD")
                raw_cat = os.getenv("WP_CATEGORY_ID","")
                cat_ids = [int(x.strip()) for x in raw_cat.split(",") if x.strip().isdigit()] or [1]
                from publishers.wordpress_rest import publish as wp_publish
                res = wp_publish(wp_site, wp_user, wp_app, final_title, out_html, hero_image_url=hero_img, slug=slug, categories=cat_ids)
                wp_link = res.get("link","-")
                logs.append("WP: " + wp_link)
                # 성공 텔레그램
                body_text = f"Topic: {topic}\nTitle: {final_title}\nUsed source: {used_source}\nEN_len: {len(BS(raw_body,'html.parser').get_text())}\nImages: {len(BS(out_html,'html.parser').find_all('img'))}\nWP link: {wp_link}"
                notify_telegram(f"[PUBLISH SUCCESS] {final_title}", body_text, success=True)
            except Exception as e:
                errors.append("WP publish error: " + str(e)); logs.append(traceback.format_exc())
                # 실패 텔레그램 (중요 로그 포함)
                body_text = f"Topic: {topic}\nTitle: {final_title}\nError: {str(e)}\nSee logs for traceback."
                notify_telegram(f"[PUBLISH FAILURE] {final_title}", body_text, success=False)
            # Blogger 게시 (선택)
            try:
                bid = os.getenv("BLOGGER_BLOG_ID")
                if bid:
                    from publishers.blogger_v3 import publish as blogger_publish
                    res = blogger_publish(bid, final_title, out_html, is_draft=False, labels=[topic])
                    blog_link = res.get("url","-"); logs.append("Blog: " + blog_link)
            except Exception as e:
                errors.append("Blog publish error: " + str(e)); logs.append(traceback.format_exc())
    except Exception:
        errors.append("Crash"); logs.append(traceback.format_exc())
    finally:
        ok = len(errors) == 0
        summary = ["✅ Success" if ok else "❌ Fail", f"Title: {final_title if final_title else 'N/A'}", f"WP: {wp_link}", f"Blog: {blog_link}", "\n--- Logs ---"] + logs[-80:]
        if errors: summary.append("Err: " + str(errors))
        # 최종 알림: 실패/성공 모두 텔레그램에 전송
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
