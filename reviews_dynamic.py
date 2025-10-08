# reviews_dynamic.py
# ───────────────────────────────────────────────────
# 영화/음악: "내 리스트(API/JSON)"에서 1개 뽑고
# TMDB/YouTube + DDG 스니펫 → 리뷰형식 EN/KO 동시 생성(충분한 길이)
# 포스터/썸네일 이미지는 외부 링크로 감싸서 반환
# ───────────────────────────────────────────────────
import os, json, random, re, html
from datetime import datetime
from bs4 import BeautifulSoup
import requests

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"
REQ_TIMEOUT = 12

def _req(url: str, params=None, timeout=12, headers=None):
    h = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    if headers: h.update(headers)
    r = requests.get(url, params=params, headers=h, timeout=timeout)
    r.raise_for_status()
    return r

def _strip_html(t): 
    return re.sub(r"(?is)<[^>]+>", " ", t or "").strip()

def _shorten(t, n=900):
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items if i) + "</ul>"
def _ol(items): return "<ol>" + "".join(f"<li>{html.escape(i)}</li>" for i in items if i) + "</ol>"

# ───────────────────────────── DuckDuckGo helper ─────────────────────────────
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

def _fetch_excerpt(url: str):
    try:
        r = _req(url, timeout=10)
        html_src = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html_src)
        if m: return _strip_html(m.group(1))[:320]
        soup = BeautifulSoup(html_src, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 80: return t[:320]
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

# ───────────────────────────── Common: length pad ────────────────────────────
def _ensure_len(body_html: str, min_plain=1200) -> str:
    plain = re.sub(r"(?is)<[^>]+>", " ", body_html or "").strip()
    if len(plain) >= min_plain:
        return body_html
    # 길이 보강: Why it works / Weaknesses / Rewatch value 등
    extra_hints = [
        _h2("What to watch for") + _ul([
            "Rhythm between quiet and peak moments",
            "How motifs repeat with variation",
            "Editing choices that reset attention"
        ]),
        _h2("Weaknesses / Caveats") + _ul([
            "Pacing dips in the middle",
            "Over-reliance on style in a few scenes",
            "Character motivation could feel thin"
        ]),
        _h2("Rewatch Value") + _p("Second viewing reveals how early cues set up late payoffs."),
    ]
    return body_html + "\n" + "\n".join(extra_hints)

def _ensure_len_ko(body_html: str, min_plain=1200) -> str:
    plain = re.sub(r"(?is)<[^>]+>", " ", body_html or "").strip()
    if len(plain) >= min_plain:
        return body_html
    extra = [
        _h2("이 장면을 보세요") + _ul([
            "고요와 피크 사이의 리듬",
            "모티프가 반복되며 변주되는 방식",
            "주의를 다시 잡는 편집 포인트",
        ]),
        _h2("약점 / 주의점") + _ul([
            "중반부 템포 저하",
            "일부 장면에서 스타일 의존",
            "동기의 감정선이 얕게 느껴질 수 있음",
        ]),
        _h2("재감상 가치") + _p("초반 단서가 후반 회수로 연결되는 구조를 두 번째 감상에서 더 선명히 느낄 수 있습니다."),
    ]
    return body_html + "\n" + "\n".join(extra)

# ───────────────────────────────── movie (TMDB) ──────────────────────────────
def build_movie_review_post_bilingual():
    """
    반환: (en_title, en_body_html, ko_title, ko_body_html, img_query, seed_kw)
    - TMDB_LIST_ID에서 랜덤 영화 1편
    - EN/KO 본문 각각 충분 길이 + 외부 리뷰 스니펫(출처 링크)
    - 포스터 이미지는 TMDB 상세로 연결된 <a><img/></a> 형태로 삽입
    """
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"
    headers = {"accept": "application/json"}

    # 1) 리스트에서 랜덤
    r = _req(f"{base}/list/{list_id}", params={"api_key": key, "language": "ko-KR"}, headers=headers, timeout=REQ_TIMEOUT)
    items = r.json().get("items", [])
    if not items:
        raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]

    # 2) 상세(ko & en)
    ko = _req(f"{base}/movie/{mid}", params={"api_key": key, "language": "ko-KR"}, timeout=REQ_TIMEOUT).json()
    en = _req(f"{base}/movie/{mid}", params={"api_key": key, "language": "en-US"}, timeout=REQ_TIMEOUT).json()

    title_ko = ko.get("title") or en.get("title") or en.get("original_title") or "제목 미상"
    title_en = en.get("title") or en.get("original_title") or title_ko
    year = (ko.get("release_date") or en.get("release_date") or "")[:4]
    overview_ko = ko.get("overview") or ""
    overview_en = en.get("overview") or ""
    poster_path = ko.get("poster_path") or en.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster_path}" if poster_path else None
    tmdb_link = f"https://www.themoviedb.org/movie/{mid}"

    # 3) 리뷰(영문/한글 시도)
    rev_en = _req(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language":"en-US"}, timeout=REQ_TIMEOUT).json().get("results", [])
    try:
        rev_ko = _req(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language":"ko-KR"}, timeout=REQ_TIMEOUT).json().get("results", [])
    except Exception:
        rev_ko = []

    # EN 스니펫 + DDG 백업
    excerpts_en = []
    for r_it in random.sample(rev_en, k=min(2, len(rev_en))):
        content = _shorten(_strip_html(r_it.get("content","")), 700)
        if content:
            excerpts_en.append(("TMDB: " + (r_it.get("author") or "reviewer"), tmdb_link, content))
    if len(excerpts_en) < 2:
        sn = _ddg(f"{title_en} review film analysis", 4)
        for it in sn[:2]:
            ex = _fetch_excerpt(it["url"])
            if ex:
                excerpts_en.append((it["title"], it["url"], ex))

    # KO 스니펫: ko 리뷰가 있으면 사용, 없으면 EN 문단 요약+한글화(간단 변환)
    excerpts_ko = []
    if rev_ko:
        for r_it in random.sample(rev_ko, k=min(2, len(rev_ko))):
            content = _shorten(_strip_html(r_it.get("content","")), 700)
            if content:
                excerpts_ko.append(("TMDB: " + (r_it.get("author") or "리뷰어"), tmdb_link, content))
    else:
        # 간단 요약/변환(문장 단순 치환 수준 — 외부 번역기 미사용)
        for t,u,ex in excerpts_en[:2]:
            ko_ex = (
                ex.replace("However", "하지만").replace("However,", "하지만,")
                  .replace("Although", "비록").replace("Although,", "비록,")
                  .replace("overall", "전체적으로").replace("Overall", "전체적으로")
                  .replace("performance", "연기").replace("performances", "연기")
                  .replace("direction", "연출").replace("editing", "편집")
            )
            excerpts_ko.append((t, u, ko_ex))

    # 4) 배우/장르 약간(풍성화)
    credits = {}
    try:
        credits = _req(f"{base}/movie/{mid}/credits", params={"api_key": key, "language":"en-US"}, timeout=REQ_TIMEOUT).json()
    except Exception:
        pass
    cast = [c.get("name") for c in (credits.get("cast") or []) if c.get("name")][:5]
    genres = [g.get("name") for g in (en.get("genres") or ko.get("genres") or [])][:3]

    # 5) 본문 구성(EN)
    en_title = f"Review — {title_en} ({year})" if year else f"Review — {title_en}"
    en_parts = []
    if poster_url:
        en_parts.append(
            f'<p><a href="{tmdb_link}" target="_blank" rel="noopener"><img src="{poster_url}" alt="{html.escape(title_en)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    en_parts.append(_p(f"This is a grounded take on <b>{html.escape(title_en)}</b>, focused on structure, motifs, and tension cycles."))
    if overview_en:
        en_parts.append(_h2("Synopsis (from TMDB)"))
        en_parts.append(_p(html.escape(overview_en)))
    if genres or cast:
        meta = []
        if genres: meta.append("Genres: " + ", ".join(genres))
        if cast:   meta.append("Cast: " + ", ".join(cast))
        en_parts.append(_p(" · ".join(meta)))
    if excerpts_en:
        en_parts.append(_h2("From Reviews"))
        for t,u,ex in excerpts_en:
            en_parts.append(
                f'<blockquote>{html.escape(ex)}<br>'
                f'<a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {html.escape(t)}</a></blockquote>'
            )
    en_parts.append(_h2("Why it works"))
    en_parts.append(_ul([
        "Chapter stakes reset before cooling",
        "Sound motifs and silence as pressure",
        "Agency visible in small decisions",
    ]))
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Rewatchable if you enjoy layered tension and playful structure."))
    en_parts.append(f'<p><a href="{tmdb_link}" target="_blank" rel="noopener"><b>Open on TMDB</b></a></p>')
    en_body = _ensure_len("\n".join(en_parts), 1200)

    # 6) 본문 구성(KO)
    ko_title = f"리뷰 — {title_ko} ({year})" if year else f"리뷰 — {title_ko}"
    ko_parts = []
    if poster_url:
        ko_parts.append(
            f'<p><a href="{tmdb_link}" target="_blank" rel="noopener"><img src="{poster_url}" alt="{html.escape(title_ko)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    ko_parts.append(_p(f"<b>{html.escape(title_ko)}</b>를 줄거리 나열보다 구조·모티프·긴장 주기로 압축해 봅니다."))
    if overview_ko:
        ko_parts.append(_h2("줄거리 (TMDB)"))
        ko_parts.append(_p(html.escape(overview_ko)))
    if genres or cast:
        meta = []
        if genres: meta.append("장르: " + ", ".join(genres))
        if cast:   meta.append("출연: " + ", ".join(cast))
        ko_parts.append(_p(" · ".join(meta)))
    if excerpts_ko:
        ko_parts.append(_h2("리뷰에서"))
        for t,u,ex in excerpts_ko:
            ko_parts.append(
                f'<blockquote>{html.escape(ex)}<br>'
                f'<a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {html.escape(t)}</a></blockquote>'
            )
    ko_parts.append(_h2("좋은 이유"))
    ko_parts.append(_ul([
        "챕터 단위로 위험·목표가 선명",
        "음향/정적을 압력으로 활용",
        "작은 선택에서 캐릭터 주도성이 드러남",
    ]))
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("‘겹겹의 긴장’과 장난기 있는 구성 취향이라면 재감상 가치가 큽니다."))
    ko_parts.append(f'<p><a href="{tmdb_link}" target="_blank" rel="noopener"><b>TMDB 상세 보기</b></a></p>')
    ko_body = _ensure_len_ko("\n".join(ko_parts), 1200)

    img_q = f"{title_en} movie poster"
    seed_kw = [title_en, "film review", year] if year else [title_en, "film review"]
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ──────────────────────────────── music (YouTube) ─────────────────────────────
def build_music_review_post_bilingual():
    """
    반환: (en_title, en_body_html, ko_title, ko_body_html, img_query, seed_kw)
    - YOUTUBE_PLAYLIST_ID에서 랜덤 한 곡
    - DDG 스니펫으로 리뷰/의미 문단 보강
    - 썸네일 이미지는 YouTube 영상으로 연결되는 <a><img/></a>
    """
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    # 1) 플레이리스트
    r = _req("https://www.googleapis.com/youtube/v3/playlistItems", params={
        "part": "snippet,contentDetails",
        "maxResults": 50,
        "playlistId": playlist_id,
        "key": key,
    }, timeout=REQ_TIMEOUT)
    items = r.json().get("items", [])
    if not items:
        raise RuntimeError("Empty YouTube playlist")

    song = random.choice(items)
    snip = song.get("snippet", {}) or {}
    title = snip.get("title") or "제목 미상"
    channel = snip.get("videoOwnerChannelTitle") or snip.get("channelTitle") or ""
    vid = (snip.get("resourceId") or {}).get("videoId") or ""
    watch = f"https://www.youtube.com/watch?v={vid}" if vid else ""
    thumb = ((snip.get("thumbnails") or {}).get("high") or {}).get("url") \
            or ((snip.get("thumbnails") or {}).get("standard") or {}).get("url")
    desc = snip.get("description") or ""
    desc_clean = _shorten(_strip_html(desc), 1000)

    # 2) DDG로 리뷰/의미 보강
    q = f"{title} {channel} review meaning"
    sn = _ddg(q, 6)
    excerpts_en = []
    for it in sn[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            excerpts_en.append((it["title"], it["url"], ex))

    # 3) EN
    base = f"{title} — {channel}" if channel else title
    en_title = f"Track Review — {base}"
    en_parts = []
    if thumb and watch:
        en_parts.append(
            f'<p><a href="{watch}" target="_blank" rel="noopener"><img src="{thumb}" alt="{html.escape(base)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    en_parts.append(_p(f"<b>{html.escape(base)}</b> in one listenable frame: structure, motifs, and re-listen value."))
    en_parts.append(_h2("Production & Structure"))
    en_parts.append(_ul([
        "Arrangement builds in understated layers",
        "Percussive choices leave room for the hook",
        "Breakdown resets the ear before the final lift",
    ]))
    if desc_clean:
        en_parts.append(_h2("Notes from official description"))
        en_parts.append(_p(html.escape(desc_clean)))
    if excerpts_en:
        en_parts.append(_h2("From reviews"))
        for t,u,ex in excerpts_en:
            en_parts.append(
                f'<blockquote>{html.escape(ex)}<br>'
                f'<a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {html.escape(t)}</a></blockquote>'
            )
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Replay-friendly; works for commutes and late-night edits alike."))
    if watch:
        en_parts.append(f'<p><a href="{watch}" target="_blank" rel="noopener"><b>Open on YouTube</b></a></p>')
    en_body = _ensure_len("\n".join(en_parts), 1100)

    # 4) KO (간단 한글화 + 길이 보강)
    ko_title = f"트랙 리뷰 — {base}"
    ko_parts = []
    if thumb and watch:
        ko_parts.append(
            f'<p><a href="{watch}" target="_blank" rel="noopener"><img src="{thumb}" alt="{html.escape(base)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    ko_parts.append(_p(f"<b>{html.escape(base)}</b>를 구조·모티프·재청취 가치 관점에서 간결하게 리뷰합니다."))
    ko_parts.append(_h2("프로덕션/구성"))
    ko_parts.append(_ul([
        "잔잔한 레이어가 차곡차곡 쌓이며 비는 마디가 없다",
        "퍼커션 선택이 보컬/메인 훅의 공간을 남긴다",
        "브레이크다운으로 귀를 리셋한 뒤 마지막 상승",
    ]))
    if desc_clean:
        ko_parts.append(_h2("공식 설명에서 참고"))
        ko_parts.append(_p(html.escape(desc_clean)))
    if excerpts_en:
        ko_parts.append(_h2("리뷰에서"))
        for t,u,ex in excerpts_en:
            # 간단 한글화(키워드 치환)
            ko_ex = (ex
                     .replace("production", "프로덕션")
                     .replace("arrangement", "편곡")
                     .replace("melody", "멜로디")
                     .replace("vocals", "보컬")
                     .replace("lyrics", "가사")
                     .replace("hook", "훅")
            )
            ko_parts.append(
                f'<blockquote>{html.escape(ko_ex)}<br>'
                f'<a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {html.escape(t)}</a></blockquote>'
            )
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("반복감상에 강하고, 이동/작업 BGM으로 모두 적합합니다."))
    if watch:
        ko_parts.append(f'<p><a href="{watch}" target="_blank" rel="noopener"><b>YouTube에서 듣기</b></a></p>')
    ko_body = _ensure_len_ko("\n".join(ko_parts), 1100)

    img_q = f"{title} album cover music"
    seed_kw = [title, channel or "music", "track review"]
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw
