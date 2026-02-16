# auto_post_daily/utils/seo.py
import datetime
import re


def _plain_text(html: str, max_len=300):
    if not html:
        return ""
    # 태그 제거 (아주 얌전한 정규식)
    txt = re.sub(r"<[^>]+>", " ", html)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:max_len]


def meta_excerpt(title: str, html_en: str, html_kr: str, max_len=160):
    base = _plain_text(html_kr or html_en, 600)
    if not base:
        return f"{title} — 핵심 요약과 이미지, 추천 제품을 한눈에."
    return (base[:max_len] + "…") if len(base) > max_len else base


def build_article_ld(title: str, url: str, hero: str, description: str, category: str):
    now = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    return {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title,
        "description": description,
        "image": [hero] if hero else [],
        "datePublished": now,
        "dateModified": now,
        "articleSection": category.capitalize(),
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "author": {"@type": "Organization", "name": "AutoPoster"},
        "publisher": {"@type": "Organization", "name": "AutoPoster",
                      "logo": {"@type": "ImageObject", "url": hero or "https://placehold.co/600x315"}}
    }
