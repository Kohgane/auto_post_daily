import requests

API_BASE = "https://api.coingecko.com/api/v3"

def fetch_market(coin_id:str="bitcoin", vs_currency:str="usd")->dict:
    """Return {price, market_cap, volume_24h, circ_supply, change_24h} or {} on failure."""
    try:
        url = f"{API_BASE}/coins/markets"
        r = requests.get(url, params={"vs_currency": vs_currency, "ids": coin_id}, timeout=20)
        r.raise_for_status()
        arr = r.json()
        if not arr: return {}
        d = arr[0]
        return {
            "price": d.get("current_price"),
            "market_cap": d.get("market_cap"),
            "volume_24h": d.get("total_volume"),
            "circ_supply": d.get("circulating_supply"),
            "change_24h": d.get("price_change_percentage_24h")
        }
    except Exception:
        return {}
