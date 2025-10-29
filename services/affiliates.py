# -*- coding: utf-8 -*-
import os
from urllib.parse import urlparse, urlencode, urlunparse, parse_qsl, quote_plus

def _attach_amazon_tag(url: str) -> str:
    tag = os.getenv("AMAZON_ASSOC_TAG", "").strip()
    if not tag: return url
    parts = list(urlparse(url))
    q = dict(parse_qsl(parts[4], keep_blank_values=True))
    q["tag"] = tag
    parts[4] = urlencode(q, doseq=True)
    return urlunparse(parts)

def _coupang_deeplink(url: str) -> str:
    # 최소 동작: 일단 검색 URL을 그대로 넘기고, 나중에 정식 파트너 API로 바꿔도 됨.
    # Coupang Partners 공식 딥링크 API를 붙일 때 COUPANG_ACCESS_KEY/SECRET_KEY 사용.
    return url

def ensure_affiliate(url: str) -> str:
    if not url: return url
    host = urlparse(url).netloc.lower()
    if "amazon." in host:
        return _attach_amazon_tag(url)
    if "coupang.com" in host:
        return _coupang_deeplink(url)
    return url