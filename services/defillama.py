# services/defillama.py
# Minimal DefiLlama fetcher with caching and graceful fallbacks.
# No API key required.
import json, time, urllib.request, urllib.parse

_CACHE = {}
_TTL = 60 * 60  # 60 minutes

def _get(url: str, timeout: int = 12):
    req = urllib.request.Request(url, headers={"User-Agent": "AutoPoster/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def fetch_tvl(protocol_slug: str) -> float | None:
    """Return latest TVL (USD) for a protocol, or None if unavailable."""
    slug = (protocol_slug or "").strip().lower()
    if not slug:
        return None
    now = time.time()
    if slug in _CACHE and (now - _CACHE[slug]["ts"] < _TTL):
        return _CACHE[slug]["val"]
    # Primary: /protocol/{slug} -> try 'tvl' timeseries or 'currentChainTvls'
    url1 = f"https://api.llama.fi/protocol/{urllib.parse.quote(slug)}"
    # Fallback: /tvl/{slug} -> plain number (some protocols support)
    url2 = f"https://api.llama.fi/tvl/{urllib.parse.quote(slug)}"
    val = None
    try:
        data = _get(url1)
        # Option A: explicit 'tvl' timeseries
        ts = data.get("tvl") or []
        if ts:
            val = float(ts[-1].get("totalLiquidityUSD") or ts[-1].get("totalLiquidityUsd") or 0.0)
        # Option B: aggregated current TVL dictionary
        if not val:
            cur = data.get("currentChainTvls") or {}
            if isinstance(cur, dict):
                s = 0.0
                for v in cur.values():
                    try: s += float(v)
                    except Exception: pass
                if s > 0:
                    val = s
    except Exception:
        val = None
    if val is None:
        try:
            data2 = _get(url2)
            # Some endpoints return a number or {tvl: number}
            if isinstance(data2, dict) and "tvl" in data2:
                val = float(data2.get("tvl") or 0.0)
            elif isinstance(data2, (int, float)):
                val = float(data2)
        except Exception:
            val = None
    _CACHE[slug] = {"ts": now, "val": val}
    return val
