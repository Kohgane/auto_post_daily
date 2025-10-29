# -*- coding: utf-8 -*-
"""
Music / Movie 전용 파서
- TMDB / YouTube 기반 추천 + 외부 리뷰 크롤링
- 추천제품 대신 AdSense만 노출
"""
import os, random, requests
from bs4 import BeautifulSoup as BS

def get_tmdb_movies(api_key, list_id, limit=5):
    try:
        url = f"https://api.themoviedb.org/3/list/{list_id}?api_key={api_key}&language=en-US"
        res = requests.get(url, timeout=10).json()
        items = res.get("items", [])
        random.shuffle(items)
        return [{
            "title": i.get("title") or i.get("name"),
            "overview": i.get("overview",""),
            "poster": f"https://image.tmdb.org/t/p/w500{i.get('poster_path')}" if i.get("poster_path") else None,
            "url": f"https://www.themoviedb.org/movie/{i.get('id')}"
        } for i in items[:limit]]
    except Exception:
        return []

def get_youtube_items(api_key, playlist_id, limit=5):
    try:
        url = f"https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults={limit}&playlistId={playlist_id}&key={api_key}"
        res = requests.get(url, timeout=10).json()
        vids = []
        for i in res.get("items", []):
            sn = i.get("snippet", {})
            vids.append({
                "title": sn.get("title"),
                "thumb": sn.get("thumbnails", {}).get("medium", {}).get("url"),
                "url": f"https://www.youtube.com/watch?v={sn.get('resourceId',{}).get('videoId','')}"
            })
        return vids
    except Exception:
        return []

def fetch_external_reviews(topic_kw, limit=3):
    """리뷰성 기사 크롤링"""
    search_url = f"https://www.google.com/search?q={topic_kw}+review&tbm=nws"
    headers = {"User-Agent":"Mozilla/5.0"}
    res = requests.get(search_url, headers=headers, timeout=10)
    soup = BS(res.text, "html.parser")
    links = []
    for a in soup.select("a")[:limit*3]:
        href = a.get("href","")
        if "url?q=" in href:
            links.append(href.split("url?q=")[1].split("&")[0])
    return links[:limit]