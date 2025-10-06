# reviews_dynamic.py
# ───────────────────────────────────────────────────
# 영화/음악: "내 리스트(JSON)"에서 1개 뽑고 + 외부 스니펫 섞어
# 리뷰형식으로 EN/KO 동시 생성
# ───────────────────────────────────────────────────
import os, json, random, re
from datetime import datetime
from bs4 import BeautifulSoup
import requests

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"
REQ_TIMEOUT = 12

def _req(url: str, params=None, timeout=12):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

def _strip_html(t): 
    return re.sub(r"(?is)<[^>]+>", " ", t or "").strip()

def _shorten(t, n=1200):
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"

# ───────────────────────────────── movie (TMDB) ─────────────────────────────────
def build_movie_review_post():
    """
    반환: (title, body_html, img_query)
    - TMDB_LIST_ID에서 랜덤 영화 1편 -> 소개 + 리뷰 한 문단(있으면) + 포스터
    - 언어 우선순위: ko overview → en overview
    """
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"
    headers = {"accept": "application/json"}

    # 리스트 불러오기
    r = requests.get(
        f"{base}/list/{list_id}", 
        params={"api_key": key, "language": "ko-KR"},
        headers=headers, timeout=REQ_TIMEOUT
    )
    r.raise_for_status()
    data = r.json()
    items = data.get("items", [])
    if not items:
        raise RuntimeError("Empty TMDB list")

    mv = random.choice(items)
    mid = mv["id"]
    # ko 우선, 없으면 en
    title_ko = mv.get("title") or mv.get("original_title") or "제목 미상"
    overview_ko = mv.get("overview") or ""
    if not overview_ko:
        r_en = requests.get(
            f"{base}/movie/{mid}", 
            params={"api_key": key, "language": "en-US"},
            timeout=REQ_TIMEOUT
        )
        if r_en.ok:
            overview_ko = r_en.json().get("overview") or ""

    poster = mv.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster}" if poster else None
    year = (mv.get("release_date") or "")[:4]

    # 리뷰 API (영문이 더 많음)
    rev_r = requests.get(
        f"{base}/movie/{mid}/reviews", 
        params={"api_key": key, "language": "en-US"},
        timeout=REQ_TIMEOUT
    )
    review_excerpt = ""
    if rev_r.ok:
        revs = rev_r.json().get("results", [])
        if revs:
            review_excerpt = _shorten(_strip_html(random.choice(revs).get("content","")), 700)

    # 본문 구성
    title = f"{title_ko} ({year}) — 짧은 감상과 리뷰"
    parts = []
    parts.append(_p(f"<b>{title_ko}</b>는 {year}년 작품입니다." if year else f"<b>{title_ko}</b> 소개입니다."))
    if overview_ko:
        parts.append(_p(_shorten(overview_ko, 800)))
    if poster_url:
        parts.append(f'<p><img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></p>')
    parts.append(_h2("리뷰 한 문단"))
    parts.append(_p(review_excerpt or "아직 공식 리뷰가 적습니다. 인상적인 장면과 리듬, 음악이 균형 있는 작품입니다."))
    parts.append(_p("짧게 말하면: 감정선이 분명하고 러닝타임이 지루하지 않습니다. 추천합니다."))

    img_query = f"{title_ko} movie poster"
    return title, "\n".join(parts), img_query

# ──────────────────────────────── music (YouTube) ───────────────────────────────
def build_music_review_post():
    """
    반환: (title, body_html, img_query)
    - YOUTUBE_PLAYLIST_ID에서 랜덤 곡 1개
    - 썸네일/설명/채널명 기반 간단 감상 + 링크
    """
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")   # ★ 변경 반영
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    url = "https://www.googleapis.com/youtube/v3/playlistItems"
    r = requests.get(url, params={
        "part": "snippet,contentDetails",
        "maxResults": 50,
        "playlistId": playlist_id,
        "key": key,
    }, timeout=REQ_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    items = data.get("items", [])
    if not items:
        raise RuntimeError("Empty YouTube playlist")

    song = random.choice(items)
    snip = song.get("snippet", {})
    title = snip.get("title") or "제목 미상"
    channel = snip.get("videoOwnerChannelTitle") or snip.get("channelTitle") or ""
    vid = (snip.get("resourceId") or {}).get("videoId")
    thumb = ((snip.get("thumbnails") or {}).get("high") or {}).get("url") \
            or ((snip.get("thumbnails") or {}).get("standard") or {}).get("url")

    desc = snip.get("description") or ""
    desc_clean = _shorten(_strip_html(desc), 800)

    parts = []
    parts.append(_p(f"<b>{title}</b> — {channel}" if channel else f"<b>{title}</b>"))
    if vid and thumb:
        parts.append(
            '<p><a href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">'
            '<img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>'
            .format(vid=vid, thumb=thumb, title=title)
        )
    elif vid:
        parts.append(
            f'<p><a href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">YouTube 링크 열기</a></p>'
        )

    parts.append(_h2("느낀 점"))
    parts.append(_p(desc_clean or "리듬감과 잔향이 좋아서 작업/집중에 추천합니다."))
    parts.append(_p("짧게 말하면: 반복 재생에도 피로감이 적고, 감정선이 또렷합니다."))

    img_query = f"{title} album cover music"
    return title, "\n".join(parts), img_query

def _ddg(q: str, n=10):
    url = "https://duckduckgo.com/html/"
    out = []
    try:
        r = _req(url, params={"q": q})
        soup = BeautifulSoup(r.text, "html.parser")
        for res in soup.select("div.result__body"):
            a = res.select_one("a.result__a")
            s = res.select_one("a.result__snippet") or res.select_one("div.result__snippet")
            if not a: continue
            out.append({
                "title": _strip_html(a.get_text(" ", strip=True)),
                "url": a.get("href"),
                "desc": _strip_html(s.get_text(" ", strip=True) if s else "")
            })
            if len(out) >= n: break
    except Exception as e:
        print("[WARN] ddg failed:", e)
    return out

def _fetch_excerpt(url: str):
    try:
        r = _req(url, timeout=10)
        html = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html)
        if m: return _strip_html(m.group(1))[:280]
        soup = BeautifulSoup(html, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 70: return t[:280]
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

def _load_list(path: str, sample: list):
    if not os.path.exists(path):
        return sample
    try:
        return json.load(open(path, "r", encoding="utf-8"))
    except Exception as e:
        print("[WARN] load list fail:", e); return sample
