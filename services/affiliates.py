# -*- coding: utf-8 -*-
import os
from urllib.parse import urlparse, urlencode, urlunparse, parse_qsl

def _attach_amazon_tag(url: str) -> str:
    tag = (os.getenv("AMAZON_ASSOC_TAG") or "").strip()
    if not tag:
        return url
    parts = list(urlparse(url))
    q = dict(parse_qsl(parts[4], keep_blank_values=True))
    q["tag"] = tag
    parts[4] = urlencode(q, doseq=True)
    return urlunparse(parts)

def _coupang_deeplink(url: str) -> str:
    # 최소 동작: 검색 URL을 그대로 사용. (정식 파트너 API는 필요 시 추가)
    return url

def ensure_affiliate(url: str) -> str:
    if not url:
        return url
    host = urlparse(url).netloc.lower()
    if "amazon." in host:
        return _attach_amazon_tag(url)
    if "coupang.com" in host:
        return _coupang_deeplink(url)
    return url