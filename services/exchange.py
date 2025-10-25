# services/exchange.py
import os, time, json, urllib.request

_CACHE = {"ts": 0, "rate": None}
_TTL = 60 * 60  # 60분 캐시

def _fetch(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "AutoPoster/1.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))

def usdkrw_rate() -> float:
    # 캐시
    now = time.time()
    if _CACHE["rate"] and (now - _CACHE["ts"] < _TTL):
        return _CACHE["rate"]

    # 1) exchangerate.host (무료, 키 없음)
    try:
        data = _fetch("https://api.exchangerate.host/latest?base=USD&symbols=KRW")
        rate = float(data["rates"]["KRW"])
        _CACHE.update({"ts": now, "rate": rate})
        return rate
    except Exception:
        pass

    # 2) Frankfurter (백업)
    try:
        data = _fetch("https://api.frankfurter.app/latest?from=USD&to=KRW")
        rate = float(data["rates"]["KRW"])
        _CACHE.update({"ts": now, "rate": rate})
        return rate
    except Exception:
        pass

    # 3) env 또는 기본값
    try:
        return float(os.environ.get("EXCHANGE_USDKRW", "1400"))
    except Exception:
        return 1400.0

def to_usd(krw: int | float) -> float:
    r = usdkrw_rate()
    try:
        return round(float(krw) / r, 2)
    except Exception:
        return 0.0
