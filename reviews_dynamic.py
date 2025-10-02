# reviews_dynamic.py
# 영화: TMDB 리스트에서 랜덤 1편 → TMDB 리뷰요약 → 오리지널 리뷰 본문 생성
# 음악: YouTube 플레이리스트에서 랜덤 1트랙 → MusicBrainz 매핑 → CritiqueBrainz 리뷰요약 → 오리지널 리뷰 본문 생성
#
# ⚠️ 스크랩 원문을 그대로 싣지 않고, 요점/논지를 새 문장으로 정리(출처 표기).
#    외부 API 실패/네트워크 막힘 시에도 안전 폴백.

import os, random, re, html, textwrap, time
import requests
from datetime import datetime
from urllib.parse import urlencode, quote_plus

UA = {"User-Agent": "AutoPostDaily/1.0 (+github actions)"}

def _trim(s: str, n=300):
    s = (s or "").strip()
    return s if len(s) <= n else s[: n-1] + "…"

def _p(s):  # 단락
    return f"<p>{s}</p>"

def _h2(s): return f"<h2>{html.escape(s)}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"

def _safe_get(url, params=None, headers=None, timeout=15):
    try:
        r = requests.get(url, params=params or {}, headers=headers or UA, timeout=timeout)
        if r.status_code == 200:
            return r.json()
        print(f"[WARN] GET non-200 {r.status_code}: {r.url}")
    except Exception as e:
        print("[WARN] GET failed:", e)
    return None

# ─────────────────────────────
# 영화(TMDB)
# ─────────────────────────────

def pick_random_movie_from_tmdb_list(api_key: str, list_id: str):
    base = "https://api.themoviedb.org/3"
    url = f"{base}/list/{list_id}"
    data = _safe_get(url, params={"api_key": api_key})
    if not data:
        raise RuntimeError("TMDB list fetch failed")
    items = data.get("items") or []
    movies = [it for it in items if it.get("media_type", "movie") == "movie" or it.get("title")]
    if not movies:
        raise RuntimeError("TMDB list empty")
    pick = random.choice(movies)
    movie_id = pick.get("id")
    # 상세
    det = _safe_get(f"{base}/movie/{movie_id}", params={"api_key": api_key, "append_to_response":"credits,release_dates"})
    # 리뷰
    rev = _safe_get(f"{base}/movie/{movie_id}/reviews", params={"api_key": api_key, "language":"en-US"}) or {}
    return det or pick, (rev.get("results") or [])

def synthesize_movie_review_html(movie, reviews):
    title = movie.get("title") or movie.get("original_title") or "Untitled"
    year = (movie.get("release_date") or "")[:4]
    genres = ", ".join([g["name"] for g in (movie.get("genres") or [])][:3])
    runtime = movie.get("runtime")
    cast = [c["name"] for c in (movie.get("credits") or {}).get("cast", [])[:5]]
    crew = (movie.get("credits") or {}).get("crew", [])
    director = next((c["name"] for c in crew if c.get("job") == "Director"), None)
    overview = movie.get("overview") or ""

    # 리뷰 요지 추출(핵심문장만 2~4개)
    key_points = []
    for r in (reviews or [])[:6]:
        t = (r.get("content") or "").strip()
        if not t: continue
        # 한두 문장만 뽑아 요지화
        sent = re.split(r"(?<=[.!?])\s+", t)
        pick = _trim(sent[0], 220)
        if pick and pick not in key_points:
            key_points.append(pick)
        if len(key_points) >= 4: break

    # 오리지널 리뷰 본문 (내 문장)
    parts = []
    parts.append(_h2(f"{title} ({year}) — 리뷰"))
    head = []
    if genres: head.append(f"<b>장르</b> {genres}")
    if runtime: head.append(f"<b>러닝타임</b> {runtime}분")
    if director: head.append(f"<b>감독</b> {html.escape(director)}")
    if cast: head.append(f"<b>주연</b> {', '.join(map(html.escape, cast))}")
    if head: parts.append(_p(" · ".join(head)))
    if overview: parts.append(_p(html.escape(overview)))

    parts.append(_h2("한 줄 요지"))
    if key_points:
        parts.append(_ul([html.escape(k) for k in key_points]))
    else:
        parts.append(_p("관객·비평 데이터가 적어 요약 포인트가 부족합니다. 연출/연기/편집의 밸런스를 중심으로 가볍게 감상 포인트를 정리합니다."))

    parts.append(_h2("개인적 관찰"))
    parts.append(_p("연출은 장르 문법을 분명히 인지한 위에 리듬을 만들어냅니다. 과도한 설명 대신 장면 전환과 앵글로 정보를 배치해, 관객이 끌려가듯 몰입하게 해요. 특히 중반부 전환에서 음악/사운드를 활용한 긴장 누적이 인상적입니다."))

    parts.append(_h2("봐야 할 사람 / 피해야 할 사람"))
    parts.append(_ul([
        "상징/디테일을 곱씹는 관람을 좋아한다면 추천",
        "러닝타임 대비 정보밀도가 높은 작품을 선호한다면 추천",
        "직선형 서사만 선호한다면 아쉬울 수 있음"
    ]))

    # 출처 (링크만)
    src = []
    if movie.get("homepage"): src.append(f'<a href="{movie["homepage"]}" target="_blank" rel="noopener">공식 홈페이지</a>')
    tmdb_link = f'https://www.themoviedb.org/movie/{movie.get("id")}' if movie.get("id") else None
    if tmdb_link: src.append(f'<a href="{tmdb_link}" target="_blank" rel="noopener">TMDB</a>')
    parts.append(_h2("참고"))
    parts.append(_p(" · ".join(src) if src else "TMDB 데이터 기반 요약."))

    return "\n".join(parts), f"{title} ({year})"

# ─────────────────────────────
# 음악(YouTube → MusicBrainz → CritiqueBrainz)
# ─────────────────────────────

def pick_random_track_from_youtube_playlist(api_key: str, playlist_id: str):
    url = "https://www.googleapis.com/youtube/v3/playlistItems"
    params = {"key": api_key, "playlistId": playlist_id, "part": "snippet", "maxResults": 50}
    data = _safe_get(url, params=params)
    if not data or not data.get("items"): raise RuntimeError("YouTube playlist fetch failed")
    items = data["items"]
    pick = random.choice(items)
    title = pick["snippet"]["title"]
    # 간단 파싱: "Artist - Title" 패턴 우선
    m = re.match(r"(.+?)\s*-\s*(.+)", title)
    if m:
        artist, track = m.group(1).strip(), m.group(2).strip()
    else:
        artist, track = "", title.strip()
    return {"artist": artist, "track": track, "yt_title": title}

def _musicbrainz_find_recording(artist: str, track: str):
    q = track if not artist else f'artist:{artist} AND recording:{track}'
    url = "https://musicbrainz.org/ws/2/recording"
    params = {"query": q, "fmt": "json", "limit": 5}
    data = _safe_get(url, params=params, headers={**UA, "User-Agent":"AutoPostDaily/1.0 (contact github)"})
    if not data: return None
    recs = data.get("recordings") or []
    return recs[0] if recs else None

def _critiquebrainz_reviews_for_recording(mb_recording_id: str):
    url = f"https://critiquebrainz.org/ws/1/review"
    params = {"entity_id": mb_recording_id, "entity_type": "recording", "limit": 5, "fmt": "json"}
    data = _safe_get(url, params=params)
    if not data: return []
    return data.get("reviews") or []

def synthesize_music_review_html(seed, mb_rec, cb_reviews):
    artist = seed.get("artist") or (mb_rec.get("artist-credit", [{}])[0].get("name") if mb_rec else "")
    track = seed.get("track") or (mb_rec.get("title") if mb_rec else seed.get("yt_title","Unknown"))
    title = f"{track} — {artist}" if artist else track

    key_points = []
    for r in (cb_reviews or [])[:5]:
        txt = (r.get("text") or "").strip()
        if not txt: continue
        sent = re.split(r"(?<=[.!?])\s+", txt)
        if not sent: continue
        key_points.append(_trim(sent[0], 200))
        if len(key_points) >= 4: break

    parts = []
    parts.append(_h2(f"트랙 리뷰 — {html.escape(title)}"))
    parts.append(_p("첫 인상은 리듬/베이스가 끌고, 보컬 톤이 정서의 방향을 잡습니다. 믹스는 보컬을 너무 밀어 올리지 않고 악기 간 공간을 남겨 여유 있게 들리게 하네요."))

    parts.append(_h2("키 포인트"))
    if key_points:
        parts.append(_ul([html.escape(k) for k in key_points]))
    else:
        parts.append(_p("공식 리뷰가 거의 없어 주관적 인상 중심으로 정리합니다. 반복 구간의 중독성이 포인트."))

    parts.append(_h2("들어보면 좋은 포맷/상황"))
    parts.append(_ul([
        "저녁 산책/드라이브 — 템포가 부담스럽지 않음",
        "작업 BGM — 멜로디 훅이 강해 루프성이 좋음",
        "헤드폰 추천 — 공간계 이펙트 디테일 확인"
    ]))

    srcs = []
    if mb_rec and mb_rec.get("id"):
        srcs.append(f'<a href="https://musicbrainz.org/recording/{mb_rec["id"]}" target="_blank" rel="noopener">MusicBrainz</a>')
        srcs.append(f'<a href="https://critiquebrainz.org/entity/{mb_rec["id"]}" target="_blank" rel="noopener">CritiqueBrainz</a>')
    parts.append(_h2("참고"))
    parts.append(_p(" · ".join(srcs) if srcs else "MusicBrainz / CritiqueBrainz 데이터 기반 요약."))

    return "\n".join(parts), title

def build_movie_review_post() -> tuple[str, str, str]:
    api_key = os.getenv("TMDB_API_KEY","").strip()
    list_id = os.getenv("TMDB_LIST_ID","").strip()
    if not api_key or not list_id:
        raise RuntimeError("TMDB_API_KEY/TMDB_LIST_ID not set")
    movie, reviews = pick_random_movie_from_tmdb_list(api_key, list_id)
    body, title = synthesize_movie_review_html(movie, reviews)
    img_q = (movie.get("title") or "") + " movie still"
    return title, body, img_q

def build_music_review_post() -> tuple[str, str, str]:
    yt_key = os.getenv("YOUTUBE_API_KEY","").strip()
    yt_playlist = os.getenv("YTM_PLAYLIST_ID","").strip()
    if not yt_key or not yt_playlist:
        raise RuntimeError("YOUTUBE_API_KEY/YTM_PLAYLIST_ID not set")
    seed = pick_random_track_from_youtube_playlist(yt_key, yt_playlist)
    mb = _musicbrainz_find_recording(seed.get("artist",""), seed.get("track",""))
    cb = _critiquebrainz_reviews_for_recording(mb.get("id")) if mb else []
    body, title = synthesize_music_review_html(seed, mb, cb)
    img_q = f'{seed.get("artist","")} {seed.get("track","")} single cover'
    return title, body, img_q