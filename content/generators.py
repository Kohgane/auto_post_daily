import logging
import os
import re
import urllib.parse
from datetime import datetime
from typing import Dict, List

from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

from utils.translate_pipeline import translate_ko

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

NEWS_DOMAINS = ("arstechnica", "theverge", "wired", "techcrunch",
                "tomshardware", "coindesk", "cointelegraph")
PRODUCT_HINTS = (
    "amazon.", "coupang", "store", "shop", "buy.", "cart", "smartstore", "bestbuy", "newegg",
    "bhphotovideo", "store.naver", "stockx.com", "ebay.com", "rakuten.co.jp", "mercari.com",
    "billys-tokyo", "billys-tokyo.com", "size.co.uk", "goat.com", "musinsa.com", "musinsa"
)
PRODUCT_TITLE_KEYWORDS = (
    "phone", "iphone", "galaxy", "pixel", "samsung", "xiaomi", "oneplus", "tv", "headphone", "earbuds",
    "charger", "ssd", "nvme", "camera", "dslr", "mirrorless", "lens", "monitor", "webcam", "streamer",
    "set-top", "steam", "deck", "drone", "robot", "robotics", "ai", "gpu", "miner", "rig", "asic", "ledger",
    "wallet", "vr", "headset", "controller", "sneaker", "shoe", "fashion", "hoodie", "tee", "cap", "speaker",
    "musinsa"
)


def _textify(h):
    if not h:
        return ""
    try:
        return BS(h, "html.parser").get_text(" ", strip=True)
    except:
        return str(h)


def _strip_code(s):
    if not s:
        return ""
    s = re.sub(r"```[\s\S]*?```", " ", str(s))
    s = re.sub(r"`[^`]+`", " ", s)
    s = re.sub(r"<pre[^>]*><code[^>]*>[\s\S]*?</code></pre>",
               " ", s, flags=re.I)
    s = re.sub(r"<code[^>]*>[\s\S]*?</code>", " ", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _first_img(html):
    if not html:
        return None
    try:
        soup = BS(html, "html.parser")
        im = soup.find("img")
        if im:
            for k in ("src", "data-src", "data-original", "data-lazy"):
                v = im.get(k)
                if v and v.startswith(("http://", "https://")):
                    return v
    except:
        pass
    return None


def _meta_img(html):
    try:
        soup = BS(html or "", "html.parser")
        for sel in [
            ("meta", {"property": "og:image"}),
            ("meta", {"name": "twitter:image"}),
            ("meta", {"name": "twitter:image:src"}),
            ("meta", {"name": "image"}),
            ("link", {"rel": "image_src"})
        ]:
            t = soup.find(*sel)
            if t:
                v = t.get("content") or t.get("href")
                if v and v.startswith(("http://", "https://")):
                    return v
    except:
        pass
    return None


def _cloud(u):
    cloud = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    if not (cloud and u and u.startswith(("http://", "https://"))):
        return u
    from urllib.parse import quote
    return f"https://res.cloudinary.com/{cloud}/image/fetch/f_auto,q_auto,fl_force_strip/{quote(u,safe='')}"


def _crop_if_needed(url):
    if os.getenv("CROP_IMAGES", "false").lower() != "true":
        return url
    # 실제 이미지 크롭은 별도 fetch+Pillow 필요. 여기서는 URL 그대로(간단화).
    return url


def _construct_search(title, region):
    title = title or "product"
    q = urllib.parse.quote_plus(title)
    # sneaker 등 패션일 때 StockX/eBay 추가 고려
    tlc = title.lower()
    is_fashion = any(k in tlc for k in ("sneaker", "shoe",
                     "fashion", "hoodie", "tee", "cap", "musinsa"))
    if region == "kr":
        if is_fashion:
            return f"https://www.musinsa.com/search/musinsa?q={q}"
        return f"https://www.coupang.com/np/search?q={q}"
    else:
        if is_fashion:
            return f"https://stockx.com/search?s={q}"
        return f"https://www.amazon.com/s?k={q}"


def classify(url):
    u = (url or "").lower()
    if not u:
        return "출처"
    if any(h in u for h in PRODUCT_HINTS):
        return "구매하기"
    if any(d in u for d in NEWS_DOMAINS) or "news" in u:
        return "기사보기"
    return "출처"


def _synthetic_paragraphs(cat, crawled):
    titles = [it.get("title") for it in crawled if it.get("title")]
    if not titles:
        today = datetime.now().strftime("%Y-%m-%d")
        base = f"{cat} update on {today}. Market signals and aggregated highlights."
        synth = [
            base] + [f"Bullet {i+1}: {cat} trend shaping global sentiment." for i in range(7)]
        return " ".join(synth)
    return " ".join(f"{i+1}. {t}." for i, t in enumerate(titles[:12]))


def _article_sections(crawled, min_plain):
    from slugify import slugify
    parts = []
    total = 0
    imgs = 0
    section_id = 0
    for it in crawled:
        raw = it.get("text") or it.get("html") or it.get("extra_text") or ""
        txt = _strip_code(_textify(raw))
        if not txt:
            continue
        title = _strip_code(it.get("title") or "섹션")

        # Generate ID for anchor navigation
        section_id += 1
        anchor_id = slugify(title[:50]) or f"section-{section_id}"

        img_src = None
        if imgs < 2:
            img_src = it.get("og_image") or it.get("image") or _meta_img(
                it.get("html") or "") or _first_img(it.get("html") or "")
        img_tag = f"<p><img src='{_cloud(_crop_if_needed(img_src))}' alt='{title}'></p>" if img_src else ""
        parts.append(f"<h2 id='{anchor_id}'>{title}</h2>{img_tag}<p>{txt}</p>")
        total += len(txt)
        imgs += 1 if img_src else 0
        if total >= min_plain:
            break
    body = "\n".join(parts)
    return body, total


def build_cards(crawled: List[Dict], limit=6):
    region = (os.getenv("REGION", "").lower() or "us")
    cards = []
    stats = {"product": 0, "article": 0, "source": 0}
    # Product first
    for it in crawled:
        title = it.get("title") or it.get("product") or ""
        url = it.get("url")
        buy_link = it.get("buy_link")
        tlc = title.lower()
        is_prod = bool(buy_link) or any(k in tlc for k in PRODUCT_TITLE_KEYWORDS) or (
            url and any(h in url.lower() for h in PRODUCT_HINTS))
        if is_prod:
            if buy_link and buy_link.startswith("http"):
                final = buy_link
            elif url and any(h in url.lower() for h in PRODUCT_HINTS):
                final = url
            else:
                final = _construct_search(title, region)
            img = it.get("image") or it.get(
                "og_image") or _meta_img(it.get("html") or "")
            review_src = _strip_code(
                _textify(it.get("text") or it.get("extra_text") or ""))[:90]
            cards.append({
                "title": title or "제품",
                "image": _cloud(img) if img else "https://via.placeholder.com/220x160?text=No+Image",
                "url": final,
                "btn_text": "구매하기",
                "review": review_src
            })
            stats["product"] += 1
    # Fill with static article/source if needed
    for it in crawled:
        if len(cards) >= limit:
            break
        title = it.get("title") or "추천"
        if any(c["title"] == title for c in cards):
            continue
        url = it.get("url")
        img = it.get("image") or it.get(
            "og_image") or _meta_img(it.get("html") or "")
        btn = classify(url)
        if btn == "기사보기":
            stats["article"] += 1
        else:
            stats["source"] += 1
        review_src = _strip_code(
            _textify(it.get("text") or it.get("extra_text") or ""))[:90]
        cards.append({
            "title": title,
            "image": _cloud(img) if img else "https://via.placeholder.com/220x160?text=No+Image",
            "url": url,  # Include the URL for all cards
            "btn_text": btn,
            "review": review_src
        })
    while len(cards) < limit:
        cards.append({
            "title": "추천",
            "image": "https://via.placeholder.com/220x160?text=tech",
            "url": None,
            "btn_text": "기사보기",
            "review": ""
        })
        stats["article"] += 1
    return cards, stats


def build_post(category, cfg=None, enrich=False):
    cat = (category or "auto").strip().lower()
    try:
        from crawler.generic_crawler import crawl_sources as _crawl
    except:
        def _crawl(x): return []

    crawled = _crawl(cat) or []

    # If no crawled data, use dynamic content generation as fallback
    if not crawled:
        try:
            from content_dynamic import build_dynamic_body_bilingual
            t_en, b_en, t_ko, b_ko, seed_kw, img_q = build_dynamic_body_bilingual(
                cat)

            # Create synthetic crawled items from dynamic content
            crawled = [{
                "title": t_en,
                "text": b_en[:1000],
                "html": b_en,
                "url": f"https://example.com/{cat}",
                "og_image": None,
                "extra_text": b_ko[:500]
            }]
        except Exception as e:
            print(f"[build_post] Dynamic content generation failed: {e}")

    min_chars = int(os.getenv("CRAWL_MIN_CHARS", "800"))
    # Collect raw text
    texts = [_strip_code(_textify(it.get("text") or it.get(
        "html") or it.get("extra_text") or "")) for it in crawled]
    all_text = "\n".join([t for t in texts if t]).strip()
    if all_text:
        summary_en = all_text[:4000]
        # 간단 요약(문장 나누기)
        parts = re.split(r'(?<=[.!?])\s+', summary_en)
        summary_en = " ".join(parts[:8])[:1600]
    else:
        pseudo = _synthetic_paragraphs(cat, crawled)
        summary_en = pseudo[:1600]
    summary_kr = translate_ko(
        summary_en) if summary_en else "자동 한글 요약: (원문이 충분하지 않습니다.)"

    article_html, plain_len = _article_sections(crawled, min_chars)
    if plain_len < min_chars:
        # 1차 enrich
        extra = _synthetic_paragraphs(cat, crawled)
        article_html += f"<h2>추가 요약</h2><p>{_strip_code(extra)}</p>"
        plain_len = len(_textify(article_html))
    if enrich and plain_len < min_chars:
        # 2차 synth
        filler = " ".join([f"{cat} trend insight {i+1}." for i in range(30)])
        article_html += f"<h2>추가 확장</h2><p>{filler}</p>"
        plain_len = len(_textify(article_html))
    # Hero
    hero = None
    reason = "placeholder"
    for it in crawled:
        for candidate in [it.get("og_image"), it.get("image"), _meta_img(it.get("html") or ""), _first_img(it.get("html") or "")]:
            if candidate and candidate.startswith(("http://", "https://")):
                hero = _cloud(candidate)
                reason = "found"
                break
        if hero:
            break
    if not hero:
        hero = "https://via.placeholder.com/800x400?text=No+Image"
    cards, stats = build_cards(crawled, limit=6)

    # Generate better title
    post_title = f"{cat.capitalize()}"
    if crawled and crawled[0].get("title"):
        first_title = _strip_code(crawled[0].get("title"))
        # Avoid using domain names as titles
        if first_title and not any(x in first_title.lower() for x in [".com", ".org", ".net", "http"]):
            post_title = first_title
        elif len(crawled) > 1 and crawled[1].get("title"):
            post_title = _strip_code(crawled[1].get("title"))

    # Build source citations list
    sources = []
    for it in crawled:
        url = it.get("url")
        title = _strip_code(it.get("title") or "")
        if url and title and url not in [s["url"] for s in sources]:
            sources.append({"url": url, "title": title})

    html_out = env.get_template("base.html").render(
        title=post_title,
        category=cat,
        date_str=datetime.now().strftime("%Y-%m-%d"),
        hero_image_url=hero,
        summary_en=summary_en,
        summary_kr=summary_kr,
        article_html=article_html,
        product_cards=cards,
        sources=sources,
        post_url=None
    )
    meta = {
        "SUMMARY_EN_LEN": len(summary_en),
        "SUMMARY_KR_LEN": len(summary_kr),
        "HERO": hero,
        "HERO_SRC": reason,
        "SECTIONS_TOTAL_LEN": plain_len,
        "CARDS_STATS": stats
    }
    return {
        "title": post_title,
        "html": html_out,
        "hero_image_url": hero,
        "product_cards": cards,
        "summary_en": summary_en,
        "summary_kr": summary_kr,
        "meta": meta
    }
