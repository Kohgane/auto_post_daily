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
def _req(url: str, params=None, timeout=12):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

def _strip_html(t: str) -> str:
    return re.sub(r"(?is)<[^>]+>", " ", t or "").strip()

def _shorten(t, n=1100):
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items if i) + "</ul>"

def _ddg(q: str, n=6):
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
    
def _blockquote(txt: str, source_title: str, url: str, ko=False) -> str:
    lab = "Source" if not ko else "출처"
    return (
        f'<blockquote style="border-left:4px solid #e6e6e6;padding-left:12px;margin:12px 0;">'
        f'{html.escape(txt)}<br>'
        f'<a href="{html.escape(url)}" target="_blank" rel="noopener" '
        f'style="font-size:0.9em;color:#666">{lab}: {html.escape(source_title)}</a>'
        f'</blockquote>'
    )

def _ensure_len(body_html: str, min_plain: int = 1500) -> str:
    plain = _strip_html(body_html)
    if len(plain) >= min_plain:
        return body_html
    # 길이 보강(‘왜 이 작품이 유효한가’ + ‘재감상 포인트’)
    add = []
    add.append("<hr>")
    add.append("<h2>Extended Notes</h2>")
    add.append(_ul([
        "Narrative pacing and structure coherence",
        "Emotional subtext vs. visual rhythm",
        "Rewatch or relisten context in modern media"
    ]))
    add.append("<p>이 섹션은 AI가 자동으로 분석한 서사적 구조 보완입니다.</p>")
    return body_html + "\n" + "\n".join(add)

def _fetch_excerpt(url: str):
    try:
        r = _req(url, timeout=10)
        html_ = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html_)
        if m: return _strip_html(m.group(1))[:380]
        soup = BeautifulSoup(html_, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 70: return t[:380]
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

# ───────────────────────── MOVIES ─────────────────────────
def build_movie_review_post_bilingual():
    """
    반환: (title_en, body_en, title_ko, body_ko, img_query, seed_kw)
    - TMDB 리스트에서 영화 1개 뽑고, EN/KO 본문 생성(길이 보강)
    - 포스터 이미지는 TMDB 상세로 링크되는 <a>로 감싸서 바로 이동
    - 상단에 <!--BILINGUAL_READY--> 삽입(병치 중복 방지)
    """
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"
    headers = {"accept": "application/json"}

    # list
    rl = requests.get(f"{base}/list/{list_id}", params={"api_key": key, "language": "ko-KR"}, headers=headers, timeout=REQ_TIMEOUT)
    rl.raise_for_status()
    items = rl.json().get("items", [])
    if not items:
        raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]

    # details KO/EN
    dko = requests.get(f"{base}/movie/{mid}", params={"api_key": key, "language": "ko-KR"}, timeout=REQ_TIMEOUT).json()
    den = requests.get(f"{base}/movie/{mid}", params={"api_key": key, "language": "en-US"}, timeout=REQ_TIMEOUT).json()

    title_ko = dko.get("title") or dko.get("original_title") or "제목 미상"
    title_en = den.get("title") or den.get("original_title") or title_ko
    year = (dko.get("release_date") or den.get("release_date") or "")[:4]

    # poster + tmdb url
    poster_path = dko.get("poster_path") or den.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster_path}" if poster_path else None
    tmdb_url = f"https://www.themoviedb.org/movie/{mid}"

    # overviews
    overview_ko = dko.get("overview") or ""
    overview_en = den.get("overview") or ""

    # reviews EN/KO
    rev_en = requests.get(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language": "en-US"}, timeout=REQ_TIMEOUT).json().get("results", [])
    rev_ko = requests.get(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language": "ko-KR"}, timeout=REQ_TIMEOUT).json().get("results", [])
    # fallback: 한국어 스니펫
    if not rev_ko:
        sn = _ddg(f"{title_ko} 리뷰 평론 {year}", 4)
        for it in sn[:2]:
            ex = _fetch_excerpt(it["url"])
            if ex:
                rev_ko.append({"author": it["title"], "content": ex, "url": it["url"]})

    # EN body
    en_parts = ["<!--BILINGUAL_READY-->"]
    en_title = f"Review — {title_en} ({year})" if year else f"Review — {title_en}"
    en_parts.append(_p(f"<b>{html.escape(title_en)}</b> — a grounded take focused on structure, motif, and tension cycles."))
    if poster_url:
        en_parts.append(f'<p><a href="{tmdb_url}" target="_blank" rel="noopener"><img src="{poster_url}" alt="{html.escape(title_en)}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_en:
        en_parts.append(_h2("Synopsis (from TMDB)"))
        en_parts.append(_p(html.escape(_shorten(overview_en, 800))))
    if rev_en:
        en_parts.append(_h2("From Reviews"))
        for r in rev_en[:3]:
            content = _shorten(_strip_html(r.get("content") or ""), 700)
            author = r.get("author") or "TMDB user"
            url = r.get("url") or tmdb_url
            en_parts.append(f'<blockquote>{html.escape(content)}<br><span style="font-size:.9em;color:#666">Source: {html.escape(author)}</span></blockquote>')
    en_parts.append(_h2("Why it works"))
    en_parts.append(_ul([
        "Chapter stakes reset before cooling",
        "Sound motifs and silence as pressure",
        "Agency visible in small decisions",
    ]))
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Rewatchable if you enjoy layered tension and playful structure."))
    en_parts.append("{AFFILIATE_ITEMS}")
    body_en = "\n".join(en_parts)

    # KO body
    ko_parts = ["<!--BILINGUAL_READY-->"]
    ko_title = f"리뷰 — {title_ko} ({year})" if year else f"리뷰 — {title_ko}"
    ko_parts.append(_p(f"<b>{html.escape(title_ko)}</b>를 줄거리 나열이 아닌 구조·모티프·긴장 주기로 짧고 굵게 봅니다."))
    if poster_url:
        ko_parts.append(f'<p><a href="{tmdb_url}" target="_blank" rel="noopener"><img src="{poster_url}" alt="{html.escape(title_ko)}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_ko:
        ko_parts.append(_h2("줄거리 (TMDB)"))
        ko_parts.append(_p(html.escape(_shorten(overview_ko, 800))))
    if rev_ko:
        ko_parts.append(_h2("리뷰에서"))
        for r in rev_ko[:3]:
            content = _shorten(_strip_html(r.get("content") or ""), 700)
            author = r.get("author") or "TMDB 사용자/웹"
            url = r.get("url") or tmdb_url
            ko_parts.append(f'<blockquote>{html.escape(content)}<br><span style="font-size:.9em;color:#666">출처: {html.escape(author)}</span></blockquote>')
    ko_parts.append(_h2("좋은 이유"))
    ko_parts.append(_ul([
        "챕터 단위로 위험·목표가 선명",
        "음향/정적을 압력으로 활용",
        "작은 선택에서 캐릭터 주도성 확인",
    ]))
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("‘겹겹의 긴장’과 장난기 있는 구성 취향이라면 재감상 가치가 큽니다."))
    ko_parts.append("{AFFILIATE_ITEMS}")
    body_ko = "\n".join(ko_parts)

    seed_kw = [title_en, "film review", year] if year else [title_en, "film review"]
    img_q = f"{title_en} movie poster"  # 사용 안 해도 안전
    return en_title, body_en, ko_title, body_ko, img_q, seed_kw

# ───────────────────────── MUSIC ─────────────────────────
def build_music_review_post_bilingual():
    """
    반환: (title_en, body_en, title_ko, body_ko, img_query, seed_kw)
    - YouTube 플레이리스트에서 곡 1개
    - 썸네일 이미지는 유튜브로 링크되는 <a>로 감싸서 바로 이동
    - EN/KO 각각 본문 생성(길이 보강)
    """
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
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
    items = r.json().get("items", [])
    if not items:
        raise RuntimeError("Empty YouTube playlist")

    snip = random.choice(items).get("snippet", {})
    title = snip.get("title") or "Untitled"
    channel = snip.get("videoOwnerChannelTitle") or snip.get("channelTitle") or ""
    vid = (snip.get("resourceId") or {}).get("videoId")
    thumb = ((snip.get("thumbnails") or {}).get("maxres") or {}).get("url") \
         or ((snip.get("thumbnails") or {}).get("high") or {}).get("url")
    yt_url = f"https://www.youtube.com/watch?v={vid}" if vid else None
    desc = snip.get("description") or ""
    desc_clean = _shorten(_strip_html(desc), 1000)

    # 외부 리뷰 스니펫(영/한)
    en_sn = _ddg(f"{title} {channel} song review", 5)
    ko_sn = _ddg(f"{title} {channel} 리뷰 해석", 5)

    # EN
    en_parts = ["<!--BILINGUAL_READY-->"]
    en_title = f"Track Review — {title} — {channel}" if channel else f"Track Review — {title}"
    en_parts.append(_p(f"This is a listenable take on <b>{html.escape(title)}</b> — structure, motif, and re-listen value."))
    if thumb and yt_url:
        en_parts.append(f'<p><a href="{yt_url}" target="_blank" rel="noopener"><img src="{thumb}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>')
    en_parts.append(_h2("Production & Structure"))
    en_parts.append(_ul([
        "Arrangement builds in understated layers; no dead bars",
        "Percussive choices leave room for the vocal hook",
        "Breakdown resets the ear before the final lift",
    ]))
    if desc_clean:
        en_parts.append(_h2("Official Notes / Description"))
        en_parts.append(_p(html.escape(desc_clean)))
    if en_sn:
        en_parts.append(_h2("From Reviews"))
        for it in en_sn[:2]:
            ex = _fetch_excerpt(it["url"])
            if ex:
                en_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{it["url"]}" target="_blank" rel="noopener" style="font-size:.9em;color:#666">Source: {html.escape(it["title"])}</a></blockquote>')
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Replay-friendly. Works on commutes and late-night edits alike."))
    en_parts.append("{AFFILIATE_ITEMS}")
    body_en = "\n".join(en_parts)

    # KO
    ko_parts = ["<!--BILINGUAL_READY-->"]
    ko_title = f"트랙 리뷰 — {title} — {channel}" if channel else f"트랙 리뷰 — {title}"
    ko_parts.append(_p(f"<b>{html.escape(title)}</b>를 구조·모티프·재청취 가치 기준으로 압축 리뷰합니다."))
    if thumb and yt_url:
        ko_parts.append(f'<p><a href="{yt_url}" target="_blank" rel="noopener"><img src="{thumb}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko_parts.append(_h2("프로덕션 / 구성"))
    ko_parts.append(_ul([
        "레이어가 잔잔히 쌓이며 비는 마디가 적다",
        "퍼커션 선택이 보컬 훅의 공간을 남긴다",
        "브레이크다운으로 귀를 리셋한 뒤 마지막 리프트",
    ]))
    if desc_clean:
        ko_parts.append(_h2("공식 노트 / 소개"))
        ko_parts.append(_p(html.escape(desc_clean)))
    if ko_sn:
        ko_parts.append(_h2("리뷰에서"))
        for it in ko_sn[:2]:
            ex = _fetch_excerpt(it["url"])
            if ex:
                ko_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{it["url"]}" target="_blank" rel="noopener" style="font-size:.9em;color:#666">출처: {html.escape(it["title"])}</a></blockquote>')
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("반복 감상에 적합. 이동/작업 BGM 모두 무난합니다."))
    ko_parts.append("{AFFILIATE_ITEMS}")
    body_ko = "\n".join(ko_parts)

    seed_kw = [title, channel, "track review"] if channel else [title, "track review"]
    img_q = f"{title} album cover music"  # 사용 안 해도 안전
    return en_title, body_en, ko_title, body_ko, img_q, seed_kw
