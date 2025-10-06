# reviews_dynamic.py
# ───────────────────────────────────────────────────
# 영화/음악: GitHub Secrets의 TMDB/YT 리스트를 기반으로 1개 랜덤 선택
# + DuckDuckGo 스니펫/발췌 섞어서 EN/KO 각각 ‘길게’ 생성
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
def _ul(items): return "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"
def _ol(items): return "<ol>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ol>"

def _ensure_len(body: str, min_plain: int = 1100) -> str:
    plain = _strip_html(body)
    if len(plain) >= min_plain:
        return body
    # 길이 보강(전문 맛 유지)
    extra = []
    extra.append(_h2("Further Notes"))
    extra.append(_ul([
        "What holds up on rewatch, and why it avoids fatigue.",
        "How arrangement contrasts are used to keep momentum.",
        "Where the emotional anchor sits vs. surface-level hooks.",
        "Practical ‘listen/watch’ scenarios (commute, night edits, weekend).",
    ]))
    extra.append(_h2("Checklist (for future picks)"))
    extra.append(_ol([
        "Identify the core motif in the first 60 seconds",
        "Log one ‘structure trick’ you noticed",
        "Note one mix/scene choice that keeps space clear",
        "Record the moment you wanted to re-listen/replay"
    ]))
    body = body + "\n" + "\n".join(extra)
    return body

# ─────────────────────────── DuckDuckGo 보조 ───────────────────────────
def _ddg(q: str, n=6):
    url = "https://duckduckgo.com/html/"
    out = []
    try:
        r = _req(url, params={"q": q}, timeout=REQ_TIMEOUT)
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
            if len(t) > 70: return t[:320]
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

# ─────────────────────────────── 공통 링크 렌더 ───────────────────────────────
def _render_links_block(title: str, pairs: list[tuple[str, str]]) -> str:
    items = []
    for label, url in pairs:
        if not url: continue
        items.append(f'<li><a href="{url}" target="_blank" rel="noopener">{label}</a></li>')
    if not items:
        return ""
    return _h2(f"Links — {title}") + "<ul>" + "".join(items) + "</ul>"

# ─────────────────────────────── MOVIE (TMDB) ───────────────────────────────
def build_movie_review_post_bilingual():
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"
    headers = {"accept": "application/json"}

    # 리스트에서 1편 랜덤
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

    # 기본 메타
    title_ko = mv.get("title") or mv.get("original_title") or "제목 미상"
    year = (mv.get("release_date") or "")[:4]
    overview_ko = mv.get("overview") or ""
    poster = mv.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster}" if poster else None
    tmdb_link_ko = f"https://www.themoviedb.org/movie/{mid}?language=ko-KR"
    tmdb_link_en = f"https://www.themoviedb.org/movie/{mid}?language=en-US"

    # overview 영문 보완(한글 개요가 빈약할 때)
    if not overview_ko:
        r_en = requests.get(
            f"{base}/movie/{mid}",
            params={"api_key": key, "language": "en-US"},
            timeout=REQ_TIMEOUT
        )
        if r_en.ok:
            overview_ko = r_en.json().get("overview") or ""

    # TMDB 리뷰(영문 위주)
    review_excerpt_en = ""
    try:
        rev_r = requests.get(
            f"{base}/movie/{mid}/reviews",
            params={"api_key": key, "language": "en-US"},
            timeout=REQ_TIMEOUT
        )
        if rev_r.ok:
            revs = rev_r.json().get("results", []) or []
            if revs:
                review_excerpt_en = _shorten(_strip_html(random.choice(revs).get("content", "")), 900)
    except Exception as e:
        print("[WARN] tmdb reviews fail:", e)

    # 외부 스니펫(비평/해석) — EN/KO 혼합 검색
    sn = _ddg(f"{title_ko} review analysis", 6)
    excerpts = []
    for it in sn[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            excerpts.append((it["title"], it["url"], ex))

    # EN 본문
    en_title = f"{title_ko} ({year}) — A Focused Review" if year else f"{title_ko} — A Focused Review"
    en_parts = []
    en_parts.append(_p(f"This is a concise but grounded take on <b>{title_ko}</b>. "
                       f"Rather than a plot summary, we look at structure, motif, and rewatch value."))
    if poster_url:
        en_parts.append(f'<p><a href="{tmdb_link_en}" target="_blank" rel="noopener">'
                        f'<img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_ko:
        en_parts.append(_h2("Synopsis (compact)"))
        en_parts.append(_p(_shorten(overview_ko, 1000)))
    en_parts.append(_h2("Why it works"))
    en_parts.append(_ul([
        "Chaptered stakes keep tension from cooling off.",
        "Silence and sound design are used as pressure devices.",
        "Character agency shows up in small, consequential choices."
    ]))
    if review_excerpt_en:
        en_parts.append(_h2("From critics"))
        en_parts.append(_p(review_excerpt_en))
    if excerpts:
        en_parts.append(_h2("Quoted lines from reviews"))
        for t, u, ex in excerpts:
            en_parts.append(f'<blockquote>{ex}<br>'
                            f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a>'
                            f'</blockquote>')
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Highly rewatchable. If you enjoy layered tension and playful structure, this stands up."))
    en_links = _render_links_block(title_ko, [("TMDB (EN)", tmdb_link_en), ("TMDB (KO)", tmdb_link_ko)])
    if en_links: en_parts.append(en_links)
    en_parts.append("{AFFILIATE_ITEMS}")
    en_body = _ensure_len("\n".join(en_parts), 1200)

    # KO 본문
    ko_title = f"{title_ko} ({year}) — 짧고 명확한 감상" if year else f"{title_ko} — 짧고 명확한 감상"
    ko_parts = []
    ko_parts.append(_p(f"<b>{title_ko}</b>를 줄거리 대신 구조·모티프·재감상 가치 관점으로 정리합니다."))
    if poster_url:
        ko_parts.append(f'<p><a href="{tmdb_link_ko}" target="_blank" rel="noopener">'
                        f'<img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_ko:
        ko_parts.append(_h2("한 줄 시놉시스"))
        ko_parts.append(_p(_shorten(overview_ko, 1000)))
    ko_parts.append(_h2("좋은 점"))
    ko_parts.append(_ul([
        "챕터 구조로 긴장을 식히기 전에 다시 조입니다.",
        "정적/음향을 ‘압력’처럼 활용합니다.",
        "작은 선택에서 캐릭터의 주도성이 드러납니다."
    ]))
    if review_excerpt_en:
        ko_parts.append(_h2("비평에서 한 문단"))
        ko_parts.append(_p(review_excerpt_en))
    if excerpts:
        ko_parts.append(_h2("참고할 리뷰 인용"))
        for t, u, ex in excerpts:
            ko_parts.append(f'<blockquote>{ex}<br>'
                            f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a>'
                            f'</blockquote>')
    ko_parts.append(_h2("한 줄 총평"))
    ko_parts.append(_p("‘겹겹의 긴장’과 장난기 있는 구성이 취향이라면 재감상 가치가 큽니다."))
    ko_links = _render_links_block(title_ko, [("TMDB (한국어)", tmdb_link_ko), ("TMDB (영어)", tmdb_link_en)])
    if ko_links: ko_parts.append(ko_links)
    ko_parts.append("{AFFILIATE_ITEMS}")
    ko_body = _ensure_len("\n".join(ko_parts), 1200)

    seed_kw = [mv.get("title","movie"), "film review", "structure", "motif"]
    img_q = f"{mv.get('title','movie')} official poster"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ─────────────────────────────── MUSIC (YouTube) ───────────────────────────────
def build_music_review_post_bilingual():
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    # 플레이리스트에서 1곡 랜덤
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
    snip = song.get("snippet", {}) or {}
    title = snip.get("title") or "Untitled"
    channel = snip.get("videoOwnerChannelTitle") or snip.get("channelTitle") or ""
    vid = (snip.get("resourceId") or {}).get("videoId")
    thumb = ((snip.get("thumbnails") or {}).get("maxres") or {}).get("url") \
            or ((snip.get("thumbnails") or {}).get("high") or {}).get("url") \
            or ((snip.get("thumbnails") or {}).get("standard") or {}).get("url")
    ylink = f"https://www.youtube.com/watch?v={vid}" if vid else ""

    desc = snip.get("description") or ""
    desc_clean = _shorten(_strip_html(desc), 1000)

    # 외부 스니펫(의미/리뷰) — EN/KO 혼합 검색
    q = f"{title} {channel} review meaning"
    sn = _ddg(q, 6)
    excerpts = []
    for it in sn[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            excerpts.append((it["title"], it["url"], ex))

    # EN 본문
    en_title = f"Track Review — {title} — {channel}" if channel else f"Track Review — {title}"
    en_parts = []
    en_parts.append(_p(f"This review frames <b>{title}</b> in structure, motif, and re-listen value."))
    if thumb:
        en_parts.append(f'<p><a href="{ylink}" target="_blank" rel="noopener">'
                        f'<img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    en_parts.append(_h2("Production & Structure"))
    en_parts.append(_ul([
        "Arrangement builds in understated layers; no dead bars.",
        "Percussive choices leave room for the vocal hook.",
        "A brief breakdown resets the ear before the final lift."
    ]))
    en_parts.append(_h2("Listening Notes"))
    en_parts.append(_ul([
        "Works on late-night edits and commute loops.",
        "Remains fatigue-free thanks to dynamic micro-contrasts.",
        "Shines on headphones with wide stage."
    ]))
    if desc_clean:
        en_parts.append(_h2("From the release notes / description"))
        en_parts.append(_p(desc_clean))
    if excerpts:
        en_parts.append(_h2("Pulled from reviews"))
        for t, u, ex in excerpts:
            en_parts.append(f'<blockquote>{ex}<br>'
                            f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a>'
                            f'</blockquote>')
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Replay-friendly. Clear emotional anchor without over-arranging."))
    en_links = _render_links_block(title, [("YouTube (watch)", ylink)])
    if en_links: en_parts.append(en_links)
    en_parts.append("{AFFILIATE_ITEMS}")
    en_body = _ensure_len("\n".join(en_parts), 1200)

    # KO 본문
    ko_title = f"트랙 리뷰 — {title}" if not channel else f"트랙 리뷰 — {title} — {channel}"
    ko_parts = []
    ko_parts.append(_p(f"<b>{title}</b>를 구조·모티프·재청취 가치로 정리합니다."))
    if thumb:
        ko_parts.append(f'<p><a href="{ylink}" target="_blank" rel="noopener">'
                        f'<img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko_parts.append(_h2("프로덕션/구성"))
    ko_parts.append(_ul([
        "잔잔하게 레이어를 쌓아 ‘빈 마디’가 거의 없습니다.",
        "퍼커션 선택이 보컬 훅의 공간을 남깁니다.",
        "짧은 브레이크다운으로 귀를 리셋한 뒤 마지막 상승을 만듭니다."
    ]))
    ko_parts.append(_h2("감상 포인트"))
    ko_parts.append(_ul([
        "야간 작업/출퇴근 루프 모두에 어울립니다.",
        "미세 대비가 피로감을 줄여 반복 재생에 강합니다.",
        "스테이지가 넓은 헤드폰에서 장점이 도드라집니다."
    ]))
    if desc_clean:
        ko_parts.append(_h2("공식 설명에서"))
        ko_parts.append(_p(desc_clean))
    if excerpts:
        ko_parts.append(_h2("리뷰에서 뽑은 문장"))
        for t, u, ex in excerpts:
            ko_parts.append(f'<blockquote>{ex}<br>'
                            f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a>'
                            f'</blockquote>')
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("과장되지 않은 구성 덕분에 재감상 가치가 높습니다."))
    ko_links = _render_links_block(title, [("YouTube 바로 듣기", ylink)])
    if ko_links: ko_parts.append(ko_links)
    ko_parts.append("{AFFILIATE_ITEMS}")
    ko_body = _ensure_len("\n".join(ko_parts), 1200)

    seed_kw = [title, channel or "artist", "track review", "album art"]
    img_q = f"{title} album cover"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw