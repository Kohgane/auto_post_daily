# reviews_dynamic.py
# ───────────────────────────────────────────────────
# 영화/음악: TMDB/YouTube + 외부 스니펫(DDG) → 길이 보강된 EN/KO 리뷰
# ───────────────────────────────────────────────────
import os, json, random, re, html
from datetime import datetime
from bs4 import BeautifulSoup
import requests

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"
REQ_TIMEOUT = 12

# ========= DuckDuckGo HTML Search Fallback =========
import requests, html
from bs4 import BeautifulSoup

def _ddg(query: str, n: int = 8):
    """DuckDuckGo HTML 검색 (로그인/JS 필요 없는 단순 HTML 크롤링)"""
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get("https://duckduckgo.com/html/", params={"q": query}, headers=headers, timeout=10)
        r.raise_for_status()
    except Exception as e:
        print("[_ddg] request fail:", e)
        return []

    soup = BeautifulSoup(r.text, "html.parser")
    results = []
    for a in soup.select("a.result__a")[:n]:
        href = a.get("href")
        title = a.get_text(strip=True)
        if not href or not href.startswith("http"):
            continue
        results.append({"title": title, "url": href})
        print(f"[_ddg] fetched {len(results)} results for {query}")
    return results

# === DDG HTML 검색 (의존성 없이 동작) ===
def _ddg(q: str, n=6):
    url = "https://duckduckgo.com/html/"
    out = []
    try:
        r = _req(url, params={"q": q}, timeout=12)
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
            if len(out) >= n:
                break
    except Exception as e:
        print("[WARN] _ddg failed:", e)
    return out

def _req(url: str, params=None, timeout=12):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

def _strip_html(t):
    return re.sub(r"(?is)<[^>]+>", " ", t or "").strip()

def _shorten(t, n=900):
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(xs): return "<ul>" + "".join(f"<li>{x}</li>" for x in xs if x) + "</ul>"

def _ddg(q: str, n=8):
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
        htmlt = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', htmlt)
        if m: 
            return _shorten(_strip_html(m.group(1)), 450)
        soup = BeautifulSoup(htmlt, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 80: 
                return _shorten(t, 450)
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

def _ensure_len(body_html: str, target_plain: int = 1200) -> str:
    plain = _strip_html(body_html)
    if len(plain) >= target_plain:
        return body_html
    # 길이 보강(공통 섹션 추가)
    extra = []
    extra.append(_h2("Scene to Note / 장면 한 컷"))
    extra.append(_p("초반부 전개 리듬과 쇼트 연결을 한 번 더 떠올려 보세요. 감정의 진행이 프레이밍에서 어떻게 강조되는지 보입니다."))
    extra.append(_h2("Craft / 제작 관찰 메모"))
    extra.append(_ul(["사운드 큐의 배치가 장면 전환을 어떻게 자연화하는지",
                      "색/의상/프로덕션 디자인이 감정선을 지지하는 포인트"]))
    extra.append(_h2("My Take / 짧은 총평"))
    extra.append(_p("다시 보기 가치가 있고, 장면 단위로 분해해도 견고합니다."))
    return body_html + "\n" + "\n".join(extra)

# ───────────────────────────── MOVIE (TMDB) ─────────────────────────────
def build_movie_review_post_bilingual():
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"

    # 리스트 로드(ko 우선)
    data = _req(f"{base}/list/{list_id}", params={"api_key": key, "language": "ko-KR"}).json()
    items = data.get("items", [])
    if not items:
        raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]

    # 상세(ko → en 폴백)
    title_ko = mv.get("title") or mv.get("original_title") or "제목 미상"
    year = (mv.get("release_date") or "")[:4]
    overview_ko = mv.get("overview") or ""
    if not overview_ko:
        ov_en = _req(f"{base}/movie/{mid}", params={"api_key": key, "language": "en-US"}).json().get("overview","")
        overview_ko = ov_en

    # 포스터
    poster = mv.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster}" if poster else None
    tmdb_url = f"https://www.themoviedb.org/movie/{mid}"

    # 리뷰(영문이 많음)
    revs = _req(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language": "en-US"}).json().get("results", [])
    quotes = []
    for it in random.sample(revs, k=min(3, len(revs))):
        txt = _shorten(_strip_html(it.get("content","")), 800)
        if txt:
            quotes.append((it.get("author","TMDB"), txt))

    # 외부 스니펫(DDG)
    ddg = _ddg(f"{title_ko} review analysis film", 8)
    exts = []
    for it in ddg[:3]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            exts.append((it["title"], it["url"], ex))

    # EN 본문
    en_title = f"Review — {title_ko} ({year})" if year else f"Review — {title_ko}"
    en_parts = []
    en_parts.append(_p(f"This is a grounded take on <b>{title_ko}</b>, focused on structure, motif, and tension cycles."))
    if poster_url:
        en_parts.append(
            f'<p><a href="{html.escape(tmdb_url)}" target="_blank" rel="noopener">'
            f'<img src="{html.escape(poster_url)}" alt="{html.escape(title_ko)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    if overview_ko:
        en_parts.append(_h2("Synopsis (from TMDB)"))
        en_parts.append(_p(html.escape(overview_ko)))
    if quotes:
        en_parts.append(_h2("From Reviews"))
        for who, q in quotes:
            en_parts.append(f'<blockquote>{html.escape(q)}<br><span style="font-size:0.9em;color:#666">Source: TMDB — {html.escape(who)}</span></blockquote>')
    if exts:
        en_parts.append(_h2("From around the web"))
        for t,u,ex in exts:
            en_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">{html.escape(t)}</a></blockquote>')
    en_parts.append(_h2("Why it works"))
    en_parts.append(_ul(["Chapter stakes reset before cooling","Sound motifs and silence as pressure","Agency visible in small decisions"]))
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Rewatchable if you enjoy layered tension and playful structure."))
    en_body = _ensure_len("\n".join(en_parts), 1200)

    # KO 본문(자연어 요약 + 영어 인용은 인용 그대로 두고 코멘트 한국어로)
    ko_title = f"리뷰 — {title_ko} ({year})" if year else f"리뷰 — {title_ko}"
    ko_parts = []
    ko_parts.append(_p(f"<b>{html.escape(title_ko)}</b>를 줄거리 나열이 아니라 구조·모티프·긴장 주기로 정리합니다."))
    if poster_url:
        ko_parts.append(
            f'<p><a href="{html.escape(tmdb_url)}" target="_blank" rel="noopener">'
            f'<img src="{html.escape(poster_url)}" alt="{html.escape(title_ko)}" style="max-width:100%;border-radius:12px"/></a></p>'
        )
    if overview_ko:
        ko_parts.append(_h2("줄거리 (TMDB)"))
        ko_parts.append(_p(html.escape(overview_ko)))
    if quotes:
        ko_parts.append(_h2("리뷰에서"))
        for who, q in quotes:
            ko_parts.append(f'<blockquote>{html.escape(q)}<br><span style="font-size:0.9em;color:#666">출처: TMDB — {html.escape(who)}</span></blockquote>')
    if exts:
        ko_parts.append(_h2("웹에서 발췌"))
        for t,u,ex in exts:
            ko_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">{html.escape(t)}</a></blockquote>')
    ko_parts.append(_h2("좋은 이유"))
    ko_parts.append(_ul(["챕터 단위로 위험·목표가 선명","음향/정적을 압력으로 활용","작은 선택에서 캐릭터 주도성 확인"]))
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("‘겹겹의 긴장’과 장난기 있는 구성 취향이라면 재감상 가치가 큽니다."))
    ko_body = _ensure_len("\n".join(ko_parts), 1200)

    seed_kw = [mv.get("title","movie"), "film review"]
    img_q = f"{title_ko} movie poster"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ───────────────────────────── MUSIC (YouTube) ─────────────────────────────
def build_music_review_post_bilingual():
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    url = "https://www.googleapis.com/youtube/v3/playlistItems"
    data = _req(url, params={
        "part": "snippet,contentDetails",
        "maxResults": 50,
        "playlistId": playlist_id,
        "key": key,
    }).json()
    items = data.get("items", [])
    if not items: raise RuntimeError("Empty YouTube playlist")

    song = random.choice(items)
    snip = song.get("snippet", {})
    title = snip.get("title") or "제목 미상"
    channel = snip.get("videoOwnerChannelTitle") or snip.get("channelTitle") or ""
    vid = (snip.get("resourceId") or {}).get("videoId")
    thumb = ((snip.get("thumbnails") or {}).get("maxres") or {}).get("url") \
         or ((snip.get("thumbnails") or {}).get("high") or {}).get("url")
    yurl = f"https://www.youtube.com/watch?v={vid}" if vid else ""

    # 외부 스니펫(리뷰/해석)
    ddg = _ddg(f"{title} {channel} track review meaning production", 8)
    exts = []
    for it in ddg[:4]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            exts.append((it["title"], it["url"], ex))

    # EN
    en_title = f"Track Review — {title} — {channel}" if channel else f"Track Review — {title}"
    en_parts = []
    en_parts.append(_p(f"<b>{html.escape(title)}</b> — {html.escape(channel)}" if channel else f"<b>{html.escape(title)}</b>"))
    if thumb and yurl:
        en_parts.append(f'<p><a href="{html.escape(yurl)}" target="_blank" rel="noopener">'
                        f'<img src="{html.escape(thumb)}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>')
    en_parts.append(_h2("Production & Structure"))
    en_parts.append(_ul(["Arrangement builds in understated layers; no dead bars",
                         "Percussive choices leave room for the vocal hook",
                         "Breakdown resets the ear before the final lift"]))
    if exts:
        en_parts.append(_h2("From reviews / analysis"))
        for t,u,ex in exts:
            en_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">{html.escape(t)}</a></blockquote>')
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Replay-friendly. Works on commutes and late-night edits alike."))
    en_body = _ensure_len("\n".join(en_parts), 1100)

    # KO
    ko_title = f"트랙 리뷰 — {title} — {channel}" if channel else f"트랙 리뷰 — {title}"
    ko_parts = []
    ko_parts.append(_p(f"<b>{html.escape(title)}</b>를 구조·모티프·재청취 가치로 압축 리뷰합니다."))
    if thumb and yurl:
        ko_parts.append(f'<p><a href="{html.escape(yurl)}" target="_blank" rel="noopener">'
                        f'<img src="{html.escape(thumb)}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko_parts.append(_h2("프로덕션/구성"))
    ko_parts.append(_ul(["잔잔하게 레이어가 쌓이며 비는 마디가 없다",
                         "퍼커션 선택이 보컬 훅 공간을 남긴다",
                         "브레이크다운으로 귀를 리셋한 뒤 마지막 상승"]))
    if exts:
        ko_parts.append(_h2("웹에서 발췌"))
        for t,u,ex in exts:
            ko_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{html.escape(u)}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">{html.escape(t)}</a></blockquote>')
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("반복감상에 강합니다. 이동/작업 BGM으로 모두 적합합니다."))
    ko_body = _ensure_len("\n".join(ko_parts), 1100)

    seed_kw = [title, channel or "artist", "track review"]
    img_q = f"{title} album cover"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw
