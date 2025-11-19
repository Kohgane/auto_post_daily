# -*- coding: utf-8 -*-
import os, re, logging, json, base64, urllib.parse
from datetime import datetime
from typing import List, Dict, Tuple
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader
from utils.translate_pipeline import translate_ko, summarize_then_translate

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

def _textify(html_or_text):
    if not html_or_text: return ""
    try: return BS(html_or_text, "html.parser").get_text(" ", strip=True)
    except Exception: return str(html_or_text)

def _strip_code_blocks(s):
    if not s: return ""
    s = str(s)
    s = re.sub(r"```[\s\S]*?```", " ", s)
    s = re.sub(r"`[^`]+`", " ", s)
    s = re.sub(r"<pre[^>]*><code[^>]*>[\s\S]*?</code></pre>", " ", s, flags=re.I)
    s = re.sub(r"<code[^>]*>[\s\S]*?</code>", " ", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def _first_img_src_from_html(html):
    if not html: return None
    try:
        soup = BS(html, "html.parser")
        im = soup.find("img")
        if not im: return None
        for k in ("src","data-src","data-lazy","data-original"):
            v = im.get(k)
            if v and isinstance(v,str) and v.startswith(("http://","https://")):
                return v
    except Exception: pass
    return None

def _cloud_fetch(u):
    cloud = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    if not (cloud and u and u.startswith(("http://","https://"))): return u
    enc = urllib.parse.quote(u, safe="")
    return f"https://res.cloudinary.com/{cloud}/image/fetch/f_auto,q_auto,fl_force_strip/{enc}"

def summarize_text(text, sentences=8):
    text = (_textify(text) or "").strip()
    if not text: return ""
    parts = re.split(r'(?<=[.!?])\s+', text)
    parts = [p.strip() for p in parts if len(p.strip()) > 25]
    if not parts: return text[:1200]
    return " ".join(parts[:sentences])[:1200]

# Product classification
NEWS_DOMAINS = ("arstechnica","theverge","wired","techcrunch","tomshardware","coindesk","cointelegraph")
PRODUCT_HINTS = (
    "amazon.", "coupang", "store", "shop", "buy.", "cart", "smartstore", "bestbuy", "newegg",
    "bhphotovideo", "store.naver", "stockx.com", "ebay.com", "rakuten.co.jp", "mercari.com",
    "billys-tokyo", "billys-tokyo.com", "billys-tokyo.net", "size.co.uk", "goat.com"
)
PRODUCT_TITLE_KEYWORDS = (
    "phone","iphone","galaxy","pixel","samsung","xiaomi","oneplus",
    "tv","headphone","earbuds","charger","ssd","nvme","camera","dslr",
    "mirrorless","lens","monitor","webcam","streamer","set-top","steam","deck",
    "drone","robot","robotics","ai","gpu","miner","rig","asic","ledger","wallet",
    "vr","headset","controller","sneaker","shoe","fashion","hoodie","tee","cap","speaker"
)

def classify_link(url):
    u = (url or "").lower()
    if not u: return "출처"
    if any(h in u for h in PRODUCT_HINTS): return "구매하기"
    if any(d in u for d in NEWS_DOMAINS) or ("news" in u): return "기사보기"
    return "출처"

def _construct_amazon_search_link(title):
    q = urllib.parse.quote_plus(title or "product")
    return f"https://www.amazon.com/s?k={q}"

def _construct_coupang_search_link(title):
    q = urllib.parse.quote_plus(title or "상품")
    return f"https://www.coupang.com/np/search?q={q}"

def _hero_from_meta_html(html):
    try:
        soup = BS(html or "", "html.parser")
        for sel in [
            ("meta", {"property":"og:image"}),
            ("meta", {"name":"image"}),
            ("meta", {"name":"twitter:image"}),
            ("meta", {"name":"twitter:image:src"}),
            ("link", {"rel":"image_src"})
        ]:
            t = soup.find(*sel)
            if t:
                v = t.get("content") or t.get("href")
                if v and v.startswith(("http://","https://")):
                    return v
    except Exception:
        pass
    return None

def build_cards(crawled: List[Dict], limit=6):
    region = (os.getenv("REGION","").lower() or "us")
    cards, stats = [], {"product":0,"article":0,"source":0}

    # 1) product-first
    for it in crawled:
        title = it.get("title") or it.get("product") or ""
        title_lc = (title or "").lower()
        url = it.get("url")
        img = it.get("image") or it.get("og_image") or ""
        review_src = _strip_code_blocks(_textify(it.get("text") or it.get("html") or it.get("extra_text") or ""))[:90]
        is_product = any(kw in title_lc for kw in PRODUCT_TITLE_KEYWORDS) or \
                     (url and any(h in url.lower() for h in PRODUCT_HINTS)) or \
                     bool(it.get("buy_link"))
        if is_product:
            buy_link = it.get("buy_link")
            if buy_link and isinstance(buy_link, str) and buy_link.startswith("http"):
                final_url = buy_link
            elif url and any(h in (url or "").lower() for h in PRODUCT_HINTS):
                final_url = url
            else:
                final_url = _construct_coupang_search_link(title) if region=="kr" else _construct_amazon_search_link(title)
            stats["product"] += 1
            cards.append({
                "title": title or "추천 제품",
                "image": _cloud_fetch(img) if img else "https://via.placeholder.com/220x160?text=No+Image",
                "url": final_url,
                "btn_text": "구매하기",
                "review": review_src
            })

    # 2) non-product (article/source) → render as static (non-click)
    for it in crawled:
        if len(cards) >= limit: break
        title = it.get("title") or "추천"
        img = it.get("image") or it.get("og_image") or ""
        review_src = _strip_code_blocks(_textify(it.get("text") or it.get("html") or it.get("extra_text") or ""))[:90]
        # Force non-click
        btn = "기사보기" if any(d in (it.get("url") or "").lower() for d in NEWS_DOMAINS) else "출처"
        if any(c.get("title")==title for c in cards):  # avoid dup by title
            continue
        if len(cards) < limit:
            if btn == "기사보기":
                stats["article"] += 1
            else:
                stats["source"] += 1
            cards.append({
                "title": title,
                "image": _cloud_fetch(img) if img else "https://via.placeholder.com/220x160?text=No+Image",
                "url": None, "btn_text": btn, "review": review_src
            })

    # 3) placeholders
    while len(cards) < limit:
        cards.append({
            "title": "추천",
            "image": "https://via.placeholder.com/220x160?text=tech",
            "url": None, "btn_text": "기사보기", "review": ""
        })
        stats["article"] += 1

    return cards[:limit], stats

def _article_with_images(crawled, min_plain_chars=1200):
    parts, total_plain, imgs_added = [], 0, 0
    for idx, it in enumerate(crawled):
        title = _strip_code_blocks(it.get("title") or f"섹션 {idx+1}")
        raw = it.get("text") or it.get("html") or it.get("extra_text") or ""
        txt = _strip_code_blocks(_textify(raw))
        if not txt: continue
        img_tag = ""
        if imgs_added < 2:
            img_src = it.get("og_image") or it.get("image") or _hero_from_meta_html(it.get("html") or "") or _first_img_src_from_html(it.get("html") or "")
            if img_src:
                img_tag = f"<p><img src='{_cloud_fetch(img_src)}' alt='{title}'></p>"
                imgs_added += 1
        parts.append(f"<h2>{title}</h2>{img_tag}<p>{txt}</p>")
        total_plain += len(txt)
        if total_plain >= min_plain_chars: break
    body = "\n".join(parts)
    return body, total_plain

def _synthetic_from_titles(crawled, fallback_cat):
    titles = [it.get("title") for it in crawled if it.get("title")]
    if not titles:
        today = datetime.now().strftime("%Y-%m-%d")
        base = f"{fallback_cat} roundup on {today}. Key updates, trends, and signals summarized for quick reading."
        # build ~6-8 sentences
        sent = [base] + [f"Insight {i+1}: {fallback_cat} market shows mixed signals." for i in range(6)]
        return " ".join(sent)
    # join top-N titles into a pseudo article
    return " ".join(f"{i+1}. {t}." for i,t in enumerate(titles[:10]))

def _build_post_internal(crawled, cat, min_plain_chars=1200, enrich=False):
    main_title = _strip_code_blocks(crawled[0].get("title")) if crawled else f"{cat.capitalize()}"
    all_texts = [_strip_code_blocks(_textify(it.get("text") or it.get("html") or it.get("extra_text") or "")) for it in crawled]
    all_text = "\n".join([t for t in all_texts if t]).strip()

    if all_text:
        summary_en = summarize_text(all_text, sentences=8)
    else:
        pseudo = _synthetic_from_titles(crawled, cat)
        summary_en = summarize_text(pseudo, sentences=8) or pseudo[:1200]
    summary_kr = translate_ko(summary_en) if summary_en else "자동 한글 요약: (원문이 충분하지 않습니다.)"

    article_html, sections_plain_len = _article_with_images(crawled, min_plain_chars=min_plain_chars)
    # Enrichment inside single pass if requested
    if enrich and sections_plain_len < min_plain_chars:
        # add synthetic paragraphs from titles
        extra = _synthetic_from_titles(crawled, cat)
        article_html += f"\n<h2>추가 요약</h2><p>{_strip_code_blocks(extra)}</p>"
        sections_plain_len = len(_textify(article_html))

    # hero
    hero_image_url, hero_reason = None, "placeholder"
    for it in crawled:
        for k in ("og_image","image"):
            img = it.get(k)
            if img and isinstance(img,str) and img.startswith(("http://","https://")):
                hero_image_url, hero_reason = _cloud_fetch(img), k
                break
        if not hero_image_url:
            m = _hero_from_meta_html(it.get("html") or "")
            if m:
                hero_image_url, hero_reason = _cloud_fetch(m), "meta"
        if not hero_image_url:
            f = _first_img_src_from_html(it.get("html") or "")
            if f:
                hero_image_url, hero_reason = _cloud_fetch(f), "first_img"
        if hero_image_url:
            break
    if not hero_image_url:
        hero_image_url = "https://via.placeholder.com/800x400?text=No+Image"

    cards, stats = build_cards(crawled, limit=6)
    html_out = env.get_template("base.html").render(
        title=main_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=hero_image_url,
        summary_en=summary_en,
        summary_kr=summary_kr,
        article_html=article_html,
        product_cards=cards,
        post_url=None
    )
    meta = {
        "SUMMARY_EN_LEN": len(summary_en or ""),
        "SUMMARY_KR_LEN": len(summary_kr or ""),
        "HERO": hero_image_url,
        "HERO_SRC": hero_reason,
        "SECTIONS_TOTAL_LEN": sections_plain_len,
        "CARDS_STATS": stats,
    }
    return {
        "title": main_title, "html": html_out, "hero_image_url": hero_image_url,
        "product_cards": cards, "summary_en": summary_en, "summary_kr": summary_kr, "post_url": None, "meta": meta
    }

def build_post(category, cfg=None, enrich=False):
    cat = (category or "auto").strip().lower()
    logger.info(f"[BUILD_POST] category={cat}")
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
    except Exception:
        def _crawl(x): return []
    crawled = _crawl(cat) or []
    logger.info(f"[BUILD_POST] crawled count={len(crawled)}")
    min_chars = int(os.getenv("CRAWL_MIN_CHARS","800"))
    return _build_post_internal(crawled, cat, min_plain_chars=min_chars, enrich=enrich)
