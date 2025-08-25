# -*- coding: utf-8 -*-
import os, re, time, json
from datetime import datetime
import yaml, requests
from bs4 import BeautifulSoup
from content_builder import save_markdown

TMDB_KEY = os.getenv("TMDB_API_KEY")  # 선택

def load_conf(path="movie_sources.yaml"):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def md_escape(s):
    return s.replace('"','\\"')

def tmdb_lookup(title):
    if not TMDB_KEY:
        return {}
    try:
        r = requests.get("https://api.themoviedb.org/3/search/movie",
            params={"api_key": TMDB_KEY, "query": title, "language": "ko-KR"})
        j = r.json()
        if j.get("results"):
            m = j["results"][0]
            poster = f"https://image.tmdb.org/t/p/w780{m['poster_path']}" if m.get("poster_path") else ""
            overview = m.get("overview","")
            year = (m.get("release_date","") or "")[:4]
            return {"poster": poster, "overview": overview, "year": year}
    except Exception as e:
        print("[WARN] TMDB lookup fail:", e)
    return {}

def build_movie_md(title, url="", poster="", overview="", category="movies"):
    date = datetime.now().strftime("%Y-%m-%d")
    tags = [w for w in re.findall(r"[A-Za-z0-9가-힣]{2,}", title.lower())][:6]
    hero = poster or "https://images.unsplash.com/photo-1517602302552-471fe67acf66?q=80&w=1600"
    md = f'''---
title: "{md_escape("[Movie] " + title)}"
date: {date}
category: {category}
tags: {tags}
source_url: "{url}"
---

<img src="{hero}" alt="poster" />

### 한줄 감상
- 관람 포인트/취향: 감독/배우/톤/OST 중 포인트 한두 개

### 간단 정보
- 제목: {title}
- 링크: {url}

{"\n### 개요\n" + overview if overview else ""}
'''
    return md

def parse_watcha_list(url, limit):
    # 공개 리스트 페이지에서 카드 타이틀만 추출(구조 변동 가능 → 최소 파싱)
    r = requests.get(url, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    titles = []
    for a in soup.select("a.css-1s3b01l-StyledLink"):  # 클래스는 수시로 바뀔 수 있음 → 실패시 다른 셀렉터 추가
        t = a.get_text(strip=True)
        if t and len(t) > 1:
            titles.append(t)
        if len(titles) >= limit:
            break
    if not titles:
        # 텍스트로 강제 수집(Fallback)
        for t in soup.get_text("\n").splitlines():
            t = t.strip()
            if len(t) > 2 and len(titles) < limit:
                titles.append(t)
    return titles[:limit]

def main():
    conf = load_conf()
    per_day = int(conf.get("max_items_per_day", 1))
    created = []

    # 1) 왓챠 공개 리스트에서 타이틀 수집
    for url in conf.get("watcha_lists", []):
        try:
            titles = parse_watcha_list(url, per_day)
            for t in titles:
                meta = tmdb_lookup(t)
                md = build_movie_md(t, url=url, poster=meta.get("poster",""), overview=meta.get("overview",""))
                path = save_markdown(md, base_dir="posts/movies")
                created.append(path)
                print("CREATED(MOVIE):", path)
        except Exception as e:
            print("[WARN] watcha parse fail:", e)

    # 2) fallback: 수동 텍스트 파일
    if not created and conf.get("fallback_titles_file") and os.path.exists(conf["fallback_titles_file"]):
        line = open(conf["fallback_titles_file"], "r", encoding="utf-8").read().splitlines()
        for t in [x.strip() for x in line if x.strip()][:per_day]:
            meta = tmdb_lookup(t)
            md = build_movie_md(t, poster=meta.get("poster",""), overview=meta.get("overview",""))
            path = save_markdown(md, base_dir="posts/movies")
            created.append(path)
            print("CREATED(MOVIE):", path)

if __name__ == "__main__":
    main()
