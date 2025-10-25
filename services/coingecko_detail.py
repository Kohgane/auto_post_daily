# services/coingecko_detail.py
import json, time, urllib.request

_CACHE = {}
_TTL = 60 * 60

def _get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "AutoPoster/1.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))

def fetch_detail(coin_id: str) -> dict:
    coin_id = (coin_id or "").strip().lower()
    if not coin_id:
        return {}
    now = time.time()
    if coin_id in _CACHE and (now - _CACHE[coin_id]["ts"] < _TTL):
        return _CACHE[coin_id]["data"]
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}?localization=false&tickers=false&market_data=false&community_data=true&developer_data=true&sparkline=false"
    try:
        data = _get(url)
    except Exception:
        return {}
    out = {
        "community": {
            "twitter_followers": (data.get("community_data") or {}).get("twitter_followers") or 0,
            "reddit_subscribers": (data.get("community_data") or {}).get("reddit_subscribers") or 0,
        },
        "developer": {
            "stars": (data.get("developer_data") or {}).get("stars") or 0,
            "commit_count_4_weeks": (data.get("developer_data") or {}).get("commit_count_4_weeks") or 0,
        },
    }
    _CACHE[coin_id] = {"ts": now, "data": out}
    return out
