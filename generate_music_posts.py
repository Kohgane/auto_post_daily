# -*- coding: utf-8 -*-
import os, re, json, time
from datetime import datetime
import yaml
from bs4 import BeautifulSoup

# YouTube API
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# 백업 메타 파서
import yt_dlp

from content_builder import save_markdown  # 기존 세이버 재사용

def load_conf(path="music_sources.yaml"):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def md_escape(s):
    return s.replace('"','\\"')

def build_music_markdown(title, channel, url, thumb, category="music"):
    date = datetime.now().strftime("%Y-%m-%d")
    tags = [w for w in re.findall(r"[A-Za-z0-9가-힣]{2,}", title.lower())][:6]
    hero = thumb or ""
    md = f'''---
title: "{md_escape("[Music] " + title)}"
date: {date}
category: {category}
tags: {tags}
source_url: "{url}"
---

<img src="{hero}" alt="album" />

### 한줄 감상
- 이 곡을 듣는 상황/분위기: 아침 루틴 · 카페 작업 · 야간 드라이브
- 추천 이유: 멜로디/보컬/프로덕션 중 1~2개 포인트를 강조

### 정보
- 아티스트/채널: {channel}
- 원문: [{url}]({url})

'''
    return md

def fetch_youtube_playlist_items(api_key, playlist_id, limit=1):
    svc = build("youtube", "v3", developerKey=api_key, cache_discovery=False)
    # playlistItems → videoId, title, channel
    res = svc.playlistItems().list(
        part="snippet",
        playlistId=playlist_id,
        maxResults=min(limit, 50)
    ).execute()
    items = []
    for it in res.get("items", []):
        sn = it["snippet"]
        vid = sn["resourceId"]["videoId"]
        items.append({
            "title": sn.get("title","(제목없음)"),
            "channel": sn.get("videoOwnerChannelTitle") or sn.get("channelTitle",""),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "thumb": (sn.get("thumbnails",{}).get("high") or sn.get("thumbnails",{}).get("default") or {}).get("url","")
        })
    return items

def fallback_parse_video(url):
    # yt_dlp로 제목/썸네일만 가져오는 백업(쿼터/에러 대비)
    ydl_opts = {"quiet": True, "skip_download": True, "nocheckcertificate": True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        return {
            "title": info.get("title","(제목없음)"),
            "channel": info.get("uploader") or "",
            "url": url,
            "thumb": info.get("thumbnail","")
        }

def main():
    conf = load_conf()
    api_key = os.getenv("YOUTUBE_API_KEY")
    created = []

    # 1) YouTube 재생목록 경로
    for pl in conf.get("youtube_playlists", []):
        pid = pl["id"]
        n = int(pl.get("max_items_per_day", 1))
        items = []
        if api_key:
            try:
                items = fetch_youtube_playlist_items(api_key, pid, limit=n)
            except HttpError as e:
                print("[WARN] YouTube API error:", e)
        # 백업: API 실패 시 재생목록을 바로 파싱할 수 없으므로, fallback_text_file 사용
        if not items and conf.get("fallback_text_file") and os.path.exists(conf["fallback_text_file"]):
            lines = [l.strip() for l in open(conf["fallback_text_file"], "r", encoding="utf-8") if l.strip()]
            for url in lines[:n]:
                try:
                    items.append(fallback_parse_video(url))
                except Exception as e:
                    print("[WARN] yt_dlp failed:", e)

        for it in items[:n]:
            md = build_music_markdown(it["title"], it["channel"], it["url"], it["thumb"], category="music")
            path = save_markdown(md, base_dir="posts/music")
            created.append(path)
            print("CREATED(MUSIC):", path)

    # 2) 텍스트 파일만 사용하는 완전 간단 경로
    if not created and conf.get("fallback_text_file") and os.path.exists(conf["fallback_text_file"]):
        lines = [l.strip() for l in open(conf["fallback_text_file"], "r", encoding="utf-8") if l.strip()]
        for url in lines[:1]:
            try:
                it = fallback_parse_video(url)
                md = build_music_markdown(it["title"], it["channel"], it["url"], it["thumb"], category="music")
                path = save_markdown(md, base_dir="posts/music")
                created.append(path)
                print("CREATED(MUSIC):", path)
                break
            except Exception as e:
                print("[WARN] fallback failed:", e)

if __name__ == "__main__":
    main()
