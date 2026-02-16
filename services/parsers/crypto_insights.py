# -*- coding: utf-8 -*-
"""
Crypto 전용 파서 — 온체인 데이터/시총/리뷰 크롤링
"""
import re

import requests
from bs4 import BeautifulSoup as BS


def fetch_coin_data(coin_id="bitcoin"):
    try:
        r = requests.get(
            f"https://api.coingecko.com/api/v3/coins/{coin_id}", timeout=10).json()
        desc = r.get("description", {}).get("en", "")
        price = r.get("market_data", {}).get("current_price", {}).get("usd", 0)
        change = r.get("market_data", {}).get("price_change_percentage_24h", 0)
        return {
            "name": r.get("name"),
            "symbol": r.get("symbol").upper(),
            "price": price,
            "change": change,
            "summary": re.sub(r"<.*?>", "", desc)[:500]
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_defillama_tvl(protocol="ethereum"):
    try:
        url = f"https://api.llama.fi/protocol/{protocol}"
        r = requests.get(url, timeout=10).json()
        return {
            "name": r.get("name"),
            "tvl": r.get("tvl"),
            "chain": ", ".join(r.get("chainTvls", {}).keys())[:100],
            "url": r.get("url")
        }
    except Exception:
        return {}


def fetch_top_articles(topic="crypto", limit=3):
    """뉴스기사 크롤링 (구글 뉴스 스크랩)"""
    headers = {"User-Agent": "Mozilla/5.0"}
    res = requests.get(
        f"https://www.google.com/search?q={topic}+market+analysis&tbm=nws", headers=headers)
    soup = BS(res.text, "html.parser")
    links = []
    for a in soup.select("a")[:limit*2]:
        href = a.get("href", "")
        if "url?q=" in href:
            links.append(href.split("url?q=")[1].split("&")[0])
    return links[:limit]
