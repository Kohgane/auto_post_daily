# -*- coding: utf-8 -*-
import os, re, logging, base64, json, urllib.parse
from datetime import datetime
from typing import List, Dict, Tuple
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# ---------------- Utils ----------------
def _textify(html_or_text: str) -> str:
    if not html_or_text: return ""
    try: return BS(html_or_text, "html.parser").get_text(" ", strip=True)
    except Exception: return str(html_or_text)

def _strip_code_blocks(html_or_text: str) -> str:
    if not html_or_text: return ""
    s = str(html_or_text)
    s = re.sub(r"```[\s\S]*?```", " ", s)                 # fenced
    s = re.sub(r"`[^`]+`", " ", s)                        # inline
    s = re.sub(r"<pre[^>]*><code[^>]*>[\s\S]*?</code></pre>", " ", s, flags=re.I)
    s = re.sub(r"<code[^>]*>[\s\S]*?</code>", " ", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def _first_img_src_from_html(html: str) -> str | None:
    if not html: return None
    try:
        soup = BS(html, "html.parser")
        im = soup.find("img")
        if not im: return None
        for k in ("src", "data-src", "data-lazy", "data-original"):
            v = im.get(k)
            if v and isinstance(v, str) and v.startswith(("http://", "https://")):
                return v
    except Exception: pass
    return None

def _cloud_fetch(u: str) -> str:
    cloud = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    if not (cloud and u and u.startswith(("http://","https://"))): return u
    enc = urllib.parse.quote(u, safe="")
    return f"https://res.cloudinary.com/{cloud}/image/fetch/f_auto,q_auto,fl_force_strip/{enc}"

def _validate_image_url(img: str) -> str:
    """Validate image URL and return placeholder if invalid."""
    if not img:
        return "https://via.placeholder.com/220x160?text=No+Image"
    if isinstance(img, str) and img.startswith(("http://", "https://")):
        return _cloud_fetch(img)
    return "https://via.placeholder.com/220x160?text=No+Image"

# ---------------- Summarize/Translate ----------------
def _generate_synthetic_summary(crawled: List[Dict], max_titles: int = 10) -> str:
    """Generate synthetic summary from titles when content is sparse."""
    titles = []
    for it in crawled[:max_titles]:
        t = it.get("title") or it.get("og_title") or ""
        if t and len(t) > 10:
            titles.append(t)
    if not titles:
        return ""
    # Create pseudo-article from titles
    pseudo_text = ". ".join(titles) + "."
    return pseudo_text[:1200]

def summarize_text(text: str, sentences: int = 8, max_chars: int = 1200) -> str:
    text = (_textify(text) or "").strip()
    if not text: return ""
    # naive slice (stable, fast)
    parts = re.split(r'(?<=[.!?])\s+', text)
    parts = [p.strip() for p in parts if len(p.strip()) > 25]
    if not parts: return text[:max_chars]
    return " ".join(parts[:sentences])[:max_chars]

def translate_ko(text: str) -> str:
    text = (text or "").strip()
    if not text:
        return "자동 한글 요약: (원문이 충분하지 않습니다.)"
    # Google Cloud if available
    try:
        from google.cloud import translate_v2 as translate  # type: ignore
        from google.oauth2 import service_account            # type: ignore
        b64 = os.getenv("GCP_CREDENTIALS_JSON_B64", "").strip()
        if b64:
            data = json.loads(base64.b64decode(b64))
            creds = service_account.Credentials.from_service_account_info(data)
            client = translate.Client(credentials=creds)
        else:
            client = translate.Client()
        res = client.translate(text, target_language="ko")
        ko = res.get("translatedText") or ""
        if ko: return ko
    except Exception as e:
        logger.info(f"[TRANS] GCP fail: {e}")
    # Papago fallback
    try:
        pid, psec = os.getenv("PAPAGO_CLIENT_ID"), os.getenv("PAPAGO_CLIENT_SECRET")
        if pid and psec:
            import requests
            r = requests.post(
                "https://openapi.naver.com/v1/papago/n2mt",
                headers={"X-Naver-Client-Id": pid, "X-Naver-Client-Secret": psec},
                data={"source": "en", "target": "ko", "text": text},
                timeout=12,
            )
            j = r.json()
            ko = (j.get("message", {}) or {}).get("result", {}).get("translatedText", "")
            if ko: return ko
    except Exception as e:
        logger.info(f"[TRANS] Papago fail: {e}")
    # Final fallback
    base = text[:720]
    return f"자동 한글 요약: {base}…" if base else "자동 한글 요약: (원문이 충분하지 않습니다.)"

# ---------------- Recommendation ----------------
NEWS_DOMAINS = (
    "arstechnica", "theverge", "wired", "techcrunch", "tomshardware", 
    "coindesk", "cointelegraph", "engadget", "cnet", "medium.com", 
    "ycombinator.com", "blog"  # Added blog for generic blog domains
)
PRODUCT_HINTS = (
    "amazon.", "coupang", "store", "shop", "buy.", "cart", "smartstore", 
    "bestbuy", "newegg", "bhphotovideo", "store.naver",
    # Fashion domains
    "billys-tokyo.com", "size.co.uk", "stockx.com", "ebay.com", 
    "rakuten.co.jp", "mercari.com",
    # Additional shopping domains
    "gmarket", "11st", "auction"
)

PRODUCT_TITLE_KEYWORDS = (
    "phone", "iphone", "galaxy", "pixel", "samsung", "xiaomi", "oneplus",
    "tv", "headphone", "earbuds", "charger", "ssd", "nvme", "camera", "dslr",
    "mirrorless", "lens", "monitor", "webcam", "streamer", "set-top", "steam", "deck",
    # robotics/crypto/hardware extended
    "drone", "robot", "robotics", "ai", "gpu", "miner", "rig", "asic", "coin",
    "ledger", "hardware wallet", "vr", "headset", "controller", "speaker",
    # fashion keywords
    "sneaker", "shoe", "fashion", "hoodie", "tee", "cap", "jacket", "pants"
)

def classify_link(url: str | None) -> str:
    u = (url or "").lower()
    if not u: return "출처"
    if any(h in u for h in PRODUCT_HINTS): return "구매하기"
    if any(d in u for d in NEWS_DOMAINS) or ("news" in u): return "기사보기"
    return "출처"

def _construct_amazon_search_link(title: str) -> str:
    q = urllib.parse.quote_plus(title or "product")
    return f"https://www.amazon.com/s?k={q}"

def _construct_coupang_search_link(title: str) -> str:
    q = urllib.parse.quote_plus(title or "상품")
    return f"https://www.coupang.com/np/search?q={q}"

def build_cards(crawled: List[Dict], limit: int = 6) -> Tuple[List[Dict], Dict[str, int]]:
    region = (os.getenv("REGION","").lower() or "us")
    cards = []
    stats = {"product": 0, "article": 0, "source": 0}

    # 1) product-first by title keywords, prefer buy_link
    for it in crawled:
        title_lc = (it.get("product") or it.get("title") or it.get("og_title") or "").lower()
        url = it.get("url")
        img = it.get("image") or it.get("og_image") or ""
        is_product_by_title = any(kw in title_lc for kw in PRODUCT_TITLE_KEYWORDS)
        if is_product_by_title:
            buy_link = it.get("buy_link") or it.get("affiliate_link") or it.get("affiliate")
            if buy_link and isinstance(buy_link, str) and buy_link.startswith("http"):
                final_url = buy_link
            elif url and any(h in (url or "").lower() for h in PRODUCT_HINTS):
                final_url = url
            else:
                final_url = _construct_coupang_search_link(it.get("title") or "") if region == "kr" else _construct_amazon_search_link(it.get("title") or "")
            stats["product"] += 1
            review_src = _strip_code_blocks(_textify(it.get("text") or it.get("html") or ""))[:90]
            cards.append({
                "title": it.get("title") or it.get("product") or "추천 제품",
                "image": _validate_image_url(img),
                "url": final_url, "btn_text": "구매하기", "review": review_src,
                "is_clickable": True  # Mark as clickable
            })

    # 2) remaining (article/source) - make these NON-clickable
    for it in crawled:
        if len(cards) >= limit: break
        u = it.get("url") or ""
        if u and any(c.get("url") == u for c in cards): continue
        title = it.get("title") or "추천"
        url = it.get("url")
        img = it.get("image") or it.get("og_image") or ""
        btn = classify_link(url)
        
        # Check if it's truly a product link
        is_real_product = False
        if btn == "구매하기":
            buy_link = it.get("buy_link") or it.get("affiliate_link") or it.get("affiliate")
            if buy_link and isinstance(buy_link, str) and buy_link.startswith("http"):
                url = buy_link
                stats["product"] += 1
                is_real_product = True
            elif url and any(h in (url or "").lower() for h in PRODUCT_HINTS):
                stats["product"] += 1
                is_real_product = True
            else:
                # not actually a shop → degrade to article, make non-clickable
                btn = "기사보기"
                stats["article"] += 1
                url = None  # Remove URL to make it non-clickable
        elif btn == "기사보기":
            stats["article"] += 1
            url = None  # Make article cards non-clickable
        else:
            stats["source"] += 1
            url = None  # Make source cards non-clickable
        
        review_src = _strip_code_blocks(_textify(it.get("text") or it.get("html") or ""))[:90]
        cards.append({
            "title": title,
            "image": _validate_image_url(img),
            "url": url, "btn_text": btn, "review": review_src,
            "is_clickable": is_real_product  # Only products are clickable
        })

    # 3) Shortage → placeholders (non-clickable)
    if len(cards) < limit:
        words = []
        for it in crawled:
            words += re.findall(r"[A-Za-z0-9가-힣]{3,}", (it.get("title") or "") + " " + (it.get("text") or ""))
        from collections import Counter
        kwc = [k for k,_ in Counter([w.lower() for w in words]).most_common(10)] or ["tech"]
        while len(cards) < limit:
            kw = kwc[len(cards) % len(kwc)]
            cards.append({
                "title": f"{kw.title()} 추천",
                "image": f"https://via.placeholder.com/220x160?text={urllib.parse.quote(kw)}",
                "url": None, "btn_text": "기사보기", "review": "",
                "is_clickable": False  # Placeholder is non-clickable
            })
            stats["article"] += 1

    return cards[:limit], stats

# ---------------- Article building ----------------
def build_article_html(crawled: List[Dict], min_plain_chars: int = 1200) -> Tuple[str, int]:
    parts = []
    total_plain = 0
    imgs_added = 0
    for idx, it in enumerate(crawled):
        title = _strip_code_blocks(it.get("title") or f"섹션 {idx+1}")
        raw = it.get("text") or it.get("html") or ""
        txt = _strip_code_blocks(_textify(raw))
        if not txt: continue
        # insert up to 1-2 images with responsive styling
        img_tag = ""
        if imgs_added < 2:
            img_src = it.get("og_image") or it.get("image") or _first_img_src_from_html(it.get("html") or "")
            if img_src:
                img_tag = f'<p><img src="{_cloud_fetch(img_src)}" alt="{title}" style="max-width:100%;height:auto;" loading="lazy"></p>'
                imgs_added += 1
        chunk = f"<h2>{title}</h2>{img_tag}<p>{txt}</p>"
        parts.append(chunk)
        total_plain += len(txt)
        if total_plain >= min_plain_chars: break

    body = "\n".join(parts)
    
    # Enrichment: if still too short, add more content
    if total_plain < min_plain_chars:
        # Add remaining items as list
        extra_items = []
        for it in crawled[len(parts):]:
            t = _strip_code_blocks(_textify(it.get("title") or ""))
            snippet = _strip_code_blocks(_textify(it.get("text") or it.get("html") or ""))[:200]
            if t:
                extra_items.append(f"<li><strong>{t}</strong>: {snippet}</li>" if snippet else f"<li>{t}</li>")
        if extra_items:
            extra = "<h2>관련 콘텐츠</h2><ul>" + "".join(extra_items[:8]) + "</ul>"
            body = body + "\n" + extra
            total_plain = len(_textify(body))
    
    # Final enrichment: if still short, generate expanded filler from titles and snippets
    if total_plain < min_plain_chars:
        deficit = min_plain_chars - total_plain
        titles_list = []
        for it in crawled[:20]:  # Use more items
            t = _strip_code_blocks(_textify(it.get("title") or ""))
            snippet = _strip_code_blocks(_textify(it.get("text") or it.get("html") or ""))[:100]
            if t:
                # Create expanded description
                desc = f"{t}. {snippet}" if snippet else f"{t}."
                titles_list.append(desc)
        
        if titles_list:
            # Generate enough content to reach minimum
            expanded_text = " ".join(titles_list)
            # If still not enough, repeat the content with variation
            while len(expanded_text) < deficit:
                expanded_text += " " + " ".join(titles_list[:5])
            
            filler = f"<h2>추가 정보 및 관련 내용</h2><p>{expanded_text[:deficit + 200]}</p>"
            body = body + "\n" + filler
            total_plain = len(_textify(body))
    
    return body, total_plain

def build_sections(crawled: List[Dict], min_chars: int = 1200) -> Tuple[str, int, List[str]]:
    """
    Build content sections with enrichment guarantee.
    Returns: (content_html, total_chars, logs)
    """
    logs = []
    content_html, total_chars = build_article_html(crawled, min_plain_chars=min_chars)
    
    if total_chars < min_chars:
        logs.append(f"[ENRICH] Content below minimum ({total_chars} < {min_chars}), enriched with additional content")
    else:
        logs.append(f"[ENRICH] Content meets minimum ({total_chars} >= {min_chars})")
    
    return content_html, total_chars, logs

def _fetch_meta_image_from_url(url: str) -> str | None:
    """Fetch og:image or twitter:image from URL via HTTP GET."""
    if not url or not url.startswith(("http://", "https://")):
        return None
    try:
        import requests
        resp = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        if resp.status_code != 200:
            return None
        soup = BS(resp.text, "html.parser")
        # Try og:image
        for prop in ["og:image", "og:image:url", "og:image:secure_url"]:
            tag = soup.find("meta", property=prop)
            if tag and tag.get("content"):
                img_url = tag.get("content")
                if img_url and img_url.startswith(("http://", "https://")):
                    return img_url
        # Try twitter:image
        for name in ["twitter:image", "twitter:image:src"]:
            tag = soup.find("meta", attrs={"name": name})
            if tag and tag.get("content"):
                img_url = tag.get("content")
                if img_url and img_url.startswith(("http://", "https://")):
                    return img_url
        # Try first img in HTML
        return _first_img_src_from_html(resp.text)
    except Exception as e:
        logger.debug(f"[_fetch_meta_image_from_url] {url} error: {e}")
        return None

def select_hero(crawled: List[Dict]) -> Tuple[str, str]:
    # Priority 1: og_image from crawled data
    for it in crawled:
        img = it.get("og_image")
        if img and isinstance(img, str) and img.startswith(("http://","https://")):
            return _cloud_fetch(img), "og_image"
    
    # Priority 2: image field from crawled data
    for it in crawled:
        img = it.get("image")
        if img and isinstance(img, str) and img.startswith(("http://","https://")):
            return _cloud_fetch(img), "image"
    
    # Priority 3: first img from HTML in crawled data
    for it in crawled:
        first_img = _first_img_src_from_html(it.get("html") or "")
        if first_img:
            return _cloud_fetch(first_img), "first_img_in_html"
    
    # Priority 4: Fetch og:image via HTTP GET from URL
    for it in crawled:
        url = it.get("url")
        if url:
            fetched_img = _fetch_meta_image_from_url(url)
            if fetched_img:
                return _cloud_fetch(fetched_img), "fetched_og_image"
    
    # Final fallback: placeholder
    return "https://via.placeholder.com/800x400?text=No+Image", "placeholder"

# ---------------- Orchestrate ----------------
def build_post(category: str, cfg: dict):
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] category={cat}")

    # Crawl fetch
    try:
        from crawler.generic_crawler import crawl_sources as _crawl  # user-implemented
    except Exception:
        def _crawl(x): return []
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] crawled count={len(crawled)}")

    main_title = _strip_code_blocks(crawled[0].get("title")) if crawled else f"{cat.capitalize()}"

    all_texts = [_strip_code_blocks(_textify(it.get("text") or it.get("html") or "")) for it in crawled]
    all_text = "\n".join([t for t in all_texts if t]).strip()
    
    # Generate English summary with synthetic fallback
    summary_en = summarize_text(all_text, sentences=8, max_chars=1200) if all_text else ""
    if not summary_en and crawled:
        # Synthetic summary from titles if no content
        summary_en = _generate_synthetic_summary(crawled, max_titles=10)
    
    # Korean translation with guarantee
    summary_kr = translate_ko(summary_en) if summary_en else ""
    if not summary_kr:
        base = summary_en[:720] if summary_en else ""
        summary_kr = f"자동 한글 요약: {base}…" if base else "자동 한글 요약: (원문이 충분하지 않습니다.)"

    # Use environment variable or default to 800
    min_chars = int(os.getenv("CRAWL_MIN_CHARS", 800))
    article_html, sections_plain_len = build_article_html(crawled, min_plain_chars=min_chars)
    hero_image_url, hero_reason = select_hero(crawled)
    cards, stats = build_cards(crawled, limit=6)

    post_url = (cfg or {}).get("post_url")
    hero_click = os.getenv("WP_HERO_CLICK", "false").lower() == "true"  # default false

    html_out = env.get_template("base.html").render(
        title=main_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=hero_image_url,
        hero_click=hero_click,
        summary_en=summary_en,
        summary_kr=summary_kr,
        article_html=article_html,
        product_cards=cards,
        post_url=post_url
    )

    meta = {
        "SUMMARY_EN_LEN": len(summary_en or ""),
        "SUMMARY_KR_LEN": len(summary_kr or ""),
        "HERO": hero_image_url,
        "HERO_SRC": hero_reason,
        "SECTIONS_TOTAL_LEN": sections_plain_len,
        "CARDS_STATS": stats,
    }
    logger.info(f"[META] {meta}")

    return {
        "title": main_title,
        "html": html_out,
        "hero_image_url": hero_image_url,
        "product_cards": cards,
        "summary_en": summary_en,
        "summary_kr": summary_kr,
        "post_url": post_url,
        "meta": meta,
    }
