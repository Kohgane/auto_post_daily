# reviews_dynamic.py  — crawling-based bilingual review builders
# --------------------------------------------------------------
# 반환 규격(두 빌더 공통):
#   build_movie_review_post_bilingual() -> (title_en, body_en, title_ko, body_ko, img_query, seed_kw)
#   build_music_review_post_bilingual() -> (title_en, body_en, title_ko, body_ko, img_query, seed_kw)
#
# 비고
# - 영화: TMDB 리스트에서 랜덤 1편 → 상세/리뷰/비디오(예고편) → EN/KO 동시 구성
# - 음악: YouTube 플레이리스트에서 랜덤 1개 → 설명/채널/외부 스니펫(DDG) → EN/KO 동시 구성
# - 이미지: 영화=포스터(클릭 시 TMDB), 음악=썸네일(클릭 시 YouTube)
# - 본문 하단: {AFFILIATE_ITEMS} 플레이스홀더 유지(외부에서 블록 치환)
# - 안전/길이: 인용/스니펫 길이, 총 길이 보강 로직 포함

import os, re, json, random, html
from datetime import datetime
from typing import List, Tuple
import requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"
REQ_TIMEOUT = 12

# ─────────────────────────
# 공통 유틸
# ─────────────────────────
def _req(url: str, params=None, timeout=REQ_TIMEOUT, headers=None):
    h = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    if headers: h.update(headers)
    r = requests.get(url, params=params, timeout=timeout, headers=h)
    r.raise_for_status()
    return r

def _strip_html(t: str) -> str:
    return re.sub(r"(?is)<[^>]+>", " ", t or "").strip()

def _shorten(t: str, n: int) -> str:
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s: str) -> str:
    return f"<p>{s}</p>"

def _h2(s: str) -> str:
    return f"<h2>{s}</h2>"

def _ul(items: List[str]) -> str:
    return "<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items if i) + "</ul>"

def _blockquote(txt: str, source_title: str, url: str, ko=False) -> str:
    lab = "Source" if not ko else "출처"
    return (
        f'<blockquote style="border-left:4px solid #e6e6e6;padding-left:12px;margin:12px 0;">'
        f'{html.escape(txt)}<br>'
        f'<a href="{html.escape(url)}" target="_blank" rel="noopener" '
        f'style="font-size:0.9em;color:#666">{lab}: {html.escape(source_title)}</a>'
        f'</blockquote>'
    )

def _ensure_len(body_html: str, min_plain: int = 1200) -> str:
    plain = _strip_html(body_html)
    if len(plain) >= min_plain:
        return body_html
    # 길이 보강(‘왜 이 작품이 유효한가’ + ‘재감상 포인트’)
    extra = []
    extra.append(_h2("Why it sticks" if "class='ko'" not in body_html else "왜 남는가"))
    extra.append(_ul([
        "Motifs recur with variations" if "class='ko'" not in body_html else "모티프의 반복·변주가 분명함",
        "Pacing leaves air between highs" if "class='ko'" not in body_html else "하이라이트 사이에 숨 쉴 틈이 있다",
        "Emotion lands without over-explanation" if "class='ko'" not in body_html else "과한 설명 없이 감정이 도착한다",
    ]))
    extra.append(_p("Replay-value: high" if "class='ko'" not in body_html else "재감상 가치: 높음"))
    body_html += "\n" + "\n".join(extra)
    return body_html

def _ddg(q: str, n: int = 6) -> List[dict]:
    """DuckDuckGo 경량 HTML에서 제목/링크/스니펫 추출(리뷰 보강용)"""
    url = "https://duckduckgo.com/html/"
    out = []
    try:
        r = _req(url, params={"q": q}, timeout=REQ_TIMEOUT)
        soup = BeautifulSoup(r.text, "html.parser")
        for res in soup.select("div.result__body"):
            a = res.select_one("a.result__a")
            s = res.select_one("a.result__snippet") or res.select_one("div.result__snippet")
            if not a: 
                continue
            out.append({
                "title": _strip_html(a.get_text(" ", strip=True)),
                "url": a.get("href"),
                "desc": _strip_html(s.get_text(" ", strip=True) if s else "")
            })
            if len(out) >= n: break
    except Exception as e:
        print("[WARN] ddg failed:", e)
    return out

def _fetch_excerpt(url: str, min_len: int = 70, max_len: int = 340) -> str:
    """대상 페이지에서 meta description 또는 첫 의미 단락을 캡처"""
    try:
        r = _req(url, timeout=REQ_TIMEOUT)
        htmltxt = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', htmltxt)
        if m:
            return _shorten(_strip_html(m.group(1)), max_len)
        soup = BeautifulSoup(htmltxt, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) >= min_len:
                return _shorten(t, max_len)
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

# ─────────────────────────
# 영화: TMDB
# ─────────────────────────
def build_movie_review_post_bilingual() -> Tuple[str, str, str, str, str, list]:
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"
    # 1) 리스트 로드 (ko 우선)
    data = _req(f"{base}/list/{list_id}", params={"api_key": key, "language": "ko-KR"}).json()
    items = data.get("items", [])
    if not items:
        raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]

    # 2) 상세 / 포스터 / 링크
    #   ko가 비면 en 백업
    det_ko = _req(f"{base}/movie/{mid}", params={"api_key": key, "language": "ko-KR"}).json()
    det_en = _req(f"{base}/movie/{mid}", params={"api_key": key, "language": "en-US"}).json()
    title_ko = det_ko.get("title") or det_ko.get("original_title") or det_en.get("title") or det_en.get("original_title") or "제목 미상"
    title_en = det_en.get("title") or det_en.get("original_title") or det_ko.get("title") or det_ko.get("original_title") or "Untitled"
    overview_ko = det_ko.get("overview") or det_en.get("overview") or ""
    overview_en = det_en.get("overview") or det_ko.get("overview") or ""
    year = (det_en.get("release_date") or det_ko.get("release_date") or "")[:4]
    poster = det_en.get("poster_path") or det_ko.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster}" if poster else None
    tmdb_url = f"https://www.themoviedb.org/movie/{mid}"

    # 3) 리뷰(영문이 풍부) + 2~3개 발췌
    revs = _req(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language": "en-US"}).json().get("results", [])
    quotes_en = []
    random.shuffle(revs)
    for r in revs[:6]:
        txt = _strip_html(r.get("content") or "")
        if len(txt) > 140:
            quotes_en.append(_shorten(txt, 600))
        if len(quotes_en) >= 3: break

    # 4) 예고편(가능하면 YouTube)
    vids = _req(f"{base}/movie/{mid}/videos", params={"api_key": key, "language": "en-US"}).json().get("results", [])
    yt_key = None
    for v in vids:
        if v.get("site") == "YouTube" and v.get("type") in ("Trailer","Teaser"):
            yt_key = v.get("key")
            break
    trailer_a_en = f'<a href="https://www.youtube.com/watch?v={yt_key}" target="_blank" rel="noopener">Watch Trailer</a>' if yt_key else ""
    trailer_a_ko = f'<a href="https://www.youtube.com/watch?v={yt_key}" target="_blank" rel="noopener">예고편 보기</a>' if yt_key else ""

    # 5) EN 본문
    en_parts = []
    en_title = f"Review — {title_en} ({year})" if year else f"Review — {title_en}"
    # 헤더 포스터 (TMDB 링크)
    if poster_url:
        en_parts.append(
            f'<p><a href="{tmdb_url}" target="_blank" rel="noopener">'
            f'<img src="{poster_url}" alt="{html.escape(title_en)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    en_parts.append(_p(f"This is a grounded take on <b>{html.escape(title_en)}</b>, focused on structure, motif, and tension cycles."))
    if overview_en:
        en_parts.append(_h2("Synopsis (from TMDB)"))
        en_parts.append(_p(html.escape(overview_en)))
    if quotes_en:
        en_parts.append(_h2("From Reviews"))
        for q in quotes_en:
            en_parts.append(_blockquote(q, "TMDB Reviews", tmdb_url, ko=False))
    en_parts.append(_h2("Why it works"))
    en_parts.append(_ul([
        "Chapter stakes reset before cooling",
        "Sound motifs and silence as pressure",
        "Agency visible in small decisions",
    ]))
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Rewatchable if you enjoy layered tension and playful structure."))
    links_line = " — ".join([f'<a href="{tmdb_url}" target="_blank" rel="noopener">Open on TMDB</a>', trailer_a_en] if trailer_a_en else [f'<a href="{tmdb_url}" target="_blank" rel="noopener">Open on TMDB</a>'])
    en_parts.append(_p(links_line))
    en_parts.append("{AFFILIATE_ITEMS}")
    body_en = "\n".join(en_parts)
    body_en = _ensure_len(body_en, 1200)

    # 6) KO 본문 (영문 인용은 그대로 두고, 나머지 한국어화)
    ko_parts = []
    ko_title = f"리뷰 — {title_ko} ({year})" if year else f"리뷰 — {title_ko}"
    if poster_url:
        ko_parts.append(
            f'<p><a href="{tmdb_url}" target="_blank" rel="noopener">'
            f'<img src="{poster_url}" alt="{html.escape(title_ko)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    ko_parts.append(_p(f"<b>{html.escape(title_ko)}</b>를 줄거리 나열이 아니라 구조·모티프·긴장 주기 중심으로 짧고 굵게 정리합니다."))
    if overview_ko:
        ko_parts.append(_h2("줄거리 (TMDB)"))
        ko_parts.append(_p(html.escape(overview_ko)))
    if quotes_en:
        ko_parts.append(_h2("리뷰에서"))
        for q in quotes_en:
            # 인용 텍스트는 원문 그대로 두고 주석만 한글
            ko_parts.append(_blockquote(q, "TMDB 리뷰", tmdb_url, ko=True))
    ko_parts.append(_h2("좋은 이유"))
    ko_parts.append(_ul([
        "챕터 단위로 위험·목표가 선명",
        "음향/정적을 압력으로 활용",
        "작은 선택에서 캐릭터 주도성이 드러남",
    ]))
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("‘겹겹의 긴장’과 장난기 있는 구성 취향이라면 재감상 가치가 큽니다."))
    links_line_ko = " — ".join([f'<a href="{tmdb_url}" target="_blank" rel="noopener">TMDB 상세 보기</a>', trailer_a_ko] if trailer_a_ko else [f'<a href="{tmdb_url}" target="_blank" rel="noopener">TMDB 상세 보기</a>'])
    ko_parts.append(_p(links_line_ko))
    ko_parts.append("{AFFILIATE_ITEMS}")
    body_ko = "\n".join(ko_parts)
    body_ko = _ensure_len(body_ko, 1200)

    img_q = f"{title_en} movie poster"
    seed_kw = [title_en, "film review", (det_en.get("director") or det_ko.get("director") or "director")]
    return en_title, body_en, ko_title, body_ko, img_q, seed_kw

# ─────────────────────────
# 음악: YouTube Playlist
# ─────────────────────────
def build_music_review_post_bilingual() -> Tuple[str, str, str, str, str, list]:
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    # 1) 플레이리스트 → 랜덤 1개
    url = "https://www.googleapis.com/youtube/v3/playlistItems"
    data = _req(url, params={
        "part": "snippet,contentDetails",
        "maxResults": 50,
        "playlistId": playlist_id,
        "key": key,
    }).json()
    items = data.get("items", [])
    if not items:
        raise RuntimeError("Empty YouTube playlist")

    song = random.choice(items)
    sn = song.get("snippet", {})
    title = sn.get("title") or "Untitled"
    channel = sn.get("videoOwnerChannelTitle") or sn.get("channelTitle") or ""
    vid = (sn.get("resourceId") or {}).get("videoId")
    thumb = ((sn.get("thumbnails") or {}).get("maxres") or {}).get("url") \
         or ((sn.get("thumbnails") or {}).get("high") or {}).get("url") \
         or ((sn.get("thumbnails") or {}).get("standard") or {}).get("url")

    # 2) 비디오 상세(길이/설명/채널 링크 등)
    vdetail = _req("https://www.googleapis.com/youtube/v3/videos", params={
        "part": "snippet,contentDetails,statistics",
        "id": vid,
        "key": key
    }).json()
    v0 = (vdetail.get("items") or [{}])[0]
    desc = ((v0.get("snippet") or {}).get("description") or "").strip()
    desc_clean = _shorten(_strip_html(desc), 900)
    yt_url = f"https://www.youtube.com/watch?v={vid}" if vid else ""
    ch_url = f"https://www.youtube.com/@{(v0.get('snippet') or {}).get('channelTitle','').replace(' ','')}" if (v0.get("snippet") or {}).get("channelTitle") else ""

    # 3) 외부 리뷰/해석 스니펫 2~3개 (DDG)
    q = f"{title} {channel} review meaning"
    snips = _ddg(q, 6)
    exts = []
    for it in snips[:3]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            exts.append((it["title"], it["url"], ex))

    # 4) EN 본문
    en_title = f"Track Review — {title}" if channel == "" else f"Track Review — {title} — {channel}"
    en_parts = []
    # 헤더 이미지(썸네일) → 클릭 시 YouTube
    if thumb and yt_url:
        en_parts.append(
            f'<p><a href="{yt_url}" target="_blank" rel="noopener">'
            f'<img src="{thumb}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    elif yt_url:
        en_parts.append(_p(f'<a href="{yt_url}" target="_blank" rel="noopener">Open on YouTube</a>'))

    en_parts.append(_p(f"<b>{html.escape(title)}</b>" + (f" — {html.escape(channel)}" if channel else "") +
                       " in one listenable frame: structure, motif, and re-listen value."))
    en_parts.append(_h2("Production & Structure"))
    en_parts.append(_ul([
        "Arrangement builds in understated layers; no dead bars",
        "Percussive choices leave room for the vocal hook",
        "Breakdown resets the ear before the final lift",
    ]))
    if desc_clean:
        en_parts.append(_h2("What the track hints"))
        en_parts.append(_p(html.escape(desc_clean)))
    if exts:
        en_parts.append(_h2("From reviews"))
        for t, u, ex in exts:
            en_parts.append(_blockquote(ex, t, u, ko=False))
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Replay-friendly. Works on commutes and late-night edits alike."))
    link_line = " — ".join(
        [f'<a href="{yt_url}" target="_blank" rel="noopener">Listen on YouTube</a>'] +
        ([f'<a href="{ch_url}" target="_blank" rel="noopener">Artist Channel</a>'] if ch_url else [])
    )
    en_parts.append(_p(link_line))
    en_parts.append("{AFFILIATE_ITEMS}")
    body_en = "\n".join(en_parts)
    body_en = _ensure_len(body_en, 1100)

    # 5) KO 본문 (리뷰 인용 원문 유지, 나머지 한국어 설명)
    ko_title = f"트랙 리뷰 — {title}" if channel == "" else f"트랙 리뷰 — {title} — {channel}"
    ko_parts = []
    if thumb and yt_url:
        ko_parts.append(
            f'<p><a href="{yt_url}" target="_blank" rel="noopener">'
            f'<img src="{thumb}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    elif yt_url:
        ko_parts.append(_p(f'<a href="{yt_url}" target="_blank" rel="noopener">YouTube로 듣기</a>'))

    ko_parts.append(_p(f"<b>{html.escape(title)}</b>" + (f" — {html.escape(channel)}" if channel else "") +
                       " 를 구조·모티프·재청취 가치 프레임으로 압축 리뷰합니다."))
    ko_parts.append(_h2("프로덕션/구성"))
    ko_parts.append(_ul([
        "레이어가 과하지 않게 쌓이며 빈 마디가 없다",
        "퍼커션 선택이 보컬 훅의 공간을 남긴다",
        "브레이크다운으로 귀를 리셋하고 마지막 상승",
    ]))
    if desc_clean:
        ko_parts.append(_h2("트랙이 말하는 것"))
        ko_parts.append(_p(html.escape(desc_clean)))
    if exts:
        ko_parts.append(_h2("리뷰에서"))
        for t, u, ex in exts:
            ko_parts.append(_blockquote(ex, t, u, ko=True))  # 인용은 원문 유지
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("반복 재생 친화적. 이동/야간 작업 BGM 모두 적합."))
    link_line_ko = " — ".join(
        [f'<a href="{yt_url}" target="_blank" rel="noopener">YouTube에서 듣기</a>'] +
        ([f'<a href="{ch_url}" target="_blank" rel="noopener">아티스트 채널</a>'] if ch_url else [])
    )
    ko_parts.append(_p(link_line_ko))
    ko_parts.append("{AFFILIATE_ITEMS}")
    body_ko = "\n".join(ko_parts)
    # KO 텍스트 표식(길이보강 함수에서 KO/EN 구분용)
    body_ko = body_ko.replace("<h2>", "<h2 class='ko'>")
    body_ko = _ensure_len(body_ko, 1100)

    img_q = f"{title} album cover music"
    seed_kw = [title, channel or "artist", "track review"]
    return en_title, body_en, ko_title, body_ko, img_q, seed_kw
