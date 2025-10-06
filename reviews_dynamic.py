# reviews_dynamic.py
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

def _shorten(t, n=1100):
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"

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
        html = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html)
        if m: return _strip_html(m.group(1))[:320]
        soup = BeautifulSoup(html, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 80: return t[:320]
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

# ───────────────────────────────── movie (TMDB) ─────────────────────────────────
def build_movie_review_post_bilingual():
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"

    # 1) 리스트 → 랜덤 선택 (ko 우선)
    r = requests.get(f"{base}/list/{list_id}",
                     params={"api_key": key, "language": "ko-KR"},
                     timeout=REQ_TIMEOUT)
    r.raise_for_status()
    items = (r.json() or {}).get("items", [])
    if not items: raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]

    # 2) 상세(ko, en 혼합 보정)
    title_ko = mv.get("title") or mv.get("original_title") or "제목 미상"
    overview_ko = mv.get("overview") or ""
    if not overview_ko:
        r_en = requests.get(f"{base}/movie/{mid}",
                            params={"api_key": key, "language": "en-US"},
                            timeout=REQ_TIMEOUT)
        if r_en.ok:
            overview_ko = r_en.json().get("overview") or ""
    release_year = (mv.get("release_date") or "")[:4]
    poster = mv.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster}" if poster else None
    tmdb_url = f"https://www.themoviedb.org/movie/{mid}"

    # 3) 리뷰 API(영문) → 인용 2개
    review_excerpt = []
    rev = requests.get(f"{base}/movie/{mid}/reviews",
                       params={"api_key": key, "language": "en-US"},
                       timeout=REQ_TIMEOUT)
    if rev.ok:
        for it in (rev.json() or {}).get("results", [])[:2]:
            txt = _shorten(_strip_html(it.get("content","")), 640)
            if txt: review_excerpt.append(txt)

    # 4) 외부 스니펫(비 TMDB)
    ex_snippets = []
    for it in _ddg(f"{title_ko} review analysis", 4)[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex: ex_snippets.append((it["title"], it["url"], ex))

    # EN 본문
    en_title = f"Review — {title_ko} ({release_year})" if release_year else f"Review — {title_ko}"
    en = []
    if poster_url:
        # ★ 이미지 클릭 → 본문 이동 (Blogger/WordPress 모두 후처리에서 __SELF_URL__ 치환)
        en.append(f'<p><a href="__SELF_URL__">'
                  f'<img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    en += [
        _p(f"This is a concise review of <b>{title_ko}</b>, focusing on structure, motif, and rewatch value."),
        _h2("Quick context"),
        _ul([f"Release: {release_year or 'N/A'}", f"TMDB: <a href=\"{tmdb_url}\" target=\"_blank\" rel=\"noopener\">open</a>"]),
        _h2("Why it works"),
        _ul(["Clear stakes per sequence", "Silence as pressure", "Agency in small decisions"]),
    ]
    if review_excerpt:
        en.append(_h2("From official/user reviews"))
        for ex in review_excerpt:
            en.append(f"<blockquote>{ex}</blockquote>")
    if ex_snippets:
        en.append(_h2("External takes"))
        for t,u,ex in ex_snippets:
            en.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>')
    en.append(_h2("Verdict"))
    en.append(_p("Highly rewatchable if you like layered tension and playful structure."))
    en.append("{AFFILIATE_ITEMS}")
    en_body = "\n".join(en)

    # KO 본문
    ko_title = f"리뷰 — {title_ko} ({release_year})" if release_year else f"리뷰 — {title_ko}"
    ko = []
    if poster_url:
        ko.append(f'<p><a href="__SELF_URL__">'
                  f'<img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko += [
        _p(f"<b>{title_ko}</b>를 줄거리 나열 대신 ‘구조·모티프·재감상 가치’로 압축 리뷰합니다."),
        _h2("기본 정보"),
        _ul([f"개봉: {release_year or 'N/A'}", f"TMDB: <a href=\"{tmdb_url}\" target=\"_blank\" rel=\"noopener\">열기</a>"]),
        _h2("좋은 지점"),
        _ul(["시퀀스마다 위험·목표가 선명", "정적(침묵)을 압력으로 활용", "작은 선택에서 주도성이 드러남"]),
    ]
    if review_excerpt:
        ko.append(_h2("리뷰에서 한 문단"))
        for ex in review_excerpt:
            ko.append(f"<blockquote>{ex}</blockquote>")
    if ex_snippets:
        ko.append(_h2("외부 관점"))
        for t,u,ex in ex_snippets:
            ko.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>')
    ko.append(_h2("총평"))
    ko.append(_p("‘겹겹의 긴장’과 장난기 있는 구성을 좋아한다면 재감상 가치가 높습니다."))
    ko.append("{AFFILIATE_ITEMS}")
    ko_body = "\n".join(ko)

    seed_kw = [mv.get("title","movie"), "film review"]
    img_q = f"{title_ko} movie poster"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ──────────────────────────────── music (YouTube) ───────────────────────────────
def build_music_review_post_bilingual():
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    # 1) 플레이리스트
    r = requests.get("https://www.googleapis.com/youtube/v3/playlistItems", params={
        "part": "snippet,contentDetails",
        "maxResults": 50,
        "playlistId": playlist_id,
        "key": key,
    }, timeout=REQ_TIMEOUT)
    r.raise_for_status()
    items = (r.json() or {}).get("items", [])
    if not items: raise RuntimeError("Empty YouTube playlist")

    song = random.choice(items)
    sn = song.get("snippet", {}) or {}
    title = sn.get("title") or "Untitled"
    channel = sn.get("videoOwnerChannelTitle") or sn.get("channelTitle") or ""
    vid = (sn.get("resourceId") or {}).get("videoId")
    y_url = f"https://www.youtube.com/watch?v={vid}" if vid else ""
    # 썸네일(가능하면 고해상도)
    th = sn.get("thumbnails") or {}
    thumb = (th.get("maxres") or {}).get("url") or (th.get("standard") or {}).get("url") \
            or (th.get("high") or {}).get("url") or (th.get("medium") or {}).get("url")

    # 외부 스니펫
    ex_snippets = []
    for it in _ddg(f"{title} {channel} review meaning", 5)[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex: ex_snippets.append((it["title"], it["url"], ex))

    # EN 본문
    en_title = f"Track Review — {title} — {channel}" if channel else f"Track Review — {title}"
    en = []
    if thumb:
        en.append(f'<p><a href="__SELF_URL__">'
                  f'<img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    en += [
        _p(f"<b>{title}</b> in one concise frame — structure, motif, re-listen value."),
        _h2("Play first"),
        _p(f'<a href="{y_url}" target="_blank" rel="noopener">Open on YouTube</a>' if y_url else "Link unavailable."),
        _h2("Production & Structure"),
        _ul(["Layered arrangement with no dead bars",
             "Percussive choices leave space for the hook",
             "Breakdown resets the ear before the final lift"]),
    ]
    if ex_snippets:
        en.append(_h2("External takes"))
        for t,u,ex in ex_snippets:
            en.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>')
    en.append(_h2("Verdict"))
    en.append(_p("Replay-friendly; works for commutes and late-night edits alike."))
    en.append("{AFFILIATE_ITEMS}")
    en_body = "\n".join(en)

    # KO 본문
    ko_title = f"트랙 리뷰 — {title} — {channel}" if channel else f"트랙 리뷰 — {title}"
    ko = []
    if thumb:
        ko.append(f'<p><a href="__SELF_URL__">'
                  f'<img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko += [
        _p(f"<b>{title}</b>를 구조·모티프·재청취 가치로 요약 리뷰합니다."),
        _h2("먼저 듣기"),
        _p(f'<a href="{y_url}" target="_blank" rel="noopener">YouTube에서 열기</a>' if y_url else "링크를 찾지 못했습니다."),
        _h2("프로덕션/구성"),
        _ul(["레이어가 차곡차곡 쌓이며 비는 마디가 없다",
             "퍼커션 선택이 보컬 훅의 공간을 남긴다",
             "브레이크다운으로 귀를 리셋하고 마지막 상승"]),
    ]
    if ex_snippets:
        ko.append(_h2("외부 리뷰 한 문단"))
        for t,u,ex in ex_snippets:
            ko.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>')
    ko.append(_h2("총평"))
    ko.append(_p("반복 재생에 강함. 이동/작업 BGM으로 모두 적합합니다."))
    ko.append("{AFFILIATE_ITEMS}")
    ko_body = "\n".join(ko)

    seed_kw = [title, channel, "track review"]
    img_q = f"{title} album cover"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw
