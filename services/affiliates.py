# -*- coding: utf-8 -*-
import os, json, time, hmac, hashlib
import urllib.parse as U
import requests

def _amazon_with_tag(url: str) -> str:
    tag = os.environ.get("AMAZON_ASSOC_TAG")
    if not tag or "amazon." not in url:
        return url
    u = U.urlsplit(url)
    q = U.parse_qs(u.query)
    q["tag"] = [tag]
    new_q = U.urlencode({k:v[-1] for k,v in q.items()}, doseq=False)
    return U.urlunsplit((u.scheme, u.netloc, u.path, new_q, u.fragment))

def _coupang_deeplink(url: str) -> str:
    # 쿠팡 파트너스 단축링크 API (있으면 사용, 없으면 원본 유지)
    ak = os.environ.get("COUPANG_ACCESS_KEY")
    sk = os.environ.get("COUPANG_SECRET_KEY")
    if not (ak and sk) or "coupang" not in url:
        return url

    req_path = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
    ts = str(int(time.time() * 1000))
    msg = ts + req_path + ""  # POST body는 querystring으로 들어감
    signature = hmac.new(sk.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()

    headers = {
        "Authorization": f"CEA algorithm=HmacSHA256, access-key={ak}, signed-date={ts}, signature={signature}",
        "Content-Type": "application/json;charset=UTF-8",
    }
    body = {"coupangUrls": [url]}
    try:
        res = requests.post("https://api-gateway.coupang.com"+req_path, headers=headers, data=json.dumps(body), timeout=15)
        res.raise_for_status()
        j = res.json()
        link = (j.get("data") or [{}])[0].get("shortenUrl")
        return link or url
    except Exception:
        return url

def ensure_affiliate(url):
    if "amazon" in url and os.getenv("AMAZON_ASSOC_TAG"):
        u = U.urlparse(url)
        q = U.parse_qs(u.query)
        q["tag"] = [os.getenv("AMAZON_ASSOC_TAG")]
        new_q = U.urlencode(q, doseq=True)
        return U.urlunparse((u.scheme, u.netloc, u.path, u.params, new_q, u.fragment))
    if "coupang" in url and os.getenv("COUPANG_ACCESS_KEY"):
        return f"https://link.coupang.com/a/{U.quote(url)}"
    return url