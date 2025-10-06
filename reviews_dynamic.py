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

def _shorten(t, n=380):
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

def _ddg(q: str, n=5):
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

# ───── 영화 ─────
def build_movie_review_post_bilingual() -> tuple[str,str,str,str,str,list]:
    # 기대 경로: repo 루트에 imdb_list.json
    movies = _load_list("imdb_list.json", [
        {"title": "Inglourious Basterds", "year": 2009, "director": "Quentin Tarantino"},
        {"title": "Blade Runner 2049", "year": 2017, "director": "Denis Villeneuve"},
    ])
    mv = random.choice(movies)
    title_base = f"{mv.get('title','Movie')} ({mv.get('year','')})"

    # 외부 스니펫 (영어 중심 리뷰 + 한글 사이트 혼합 검색)
    q = f"{mv['title']} review analysis"
    sn = _ddg(q, 6)
    excerpts = []
    for it in sn[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex: excerpts.append((it["title"], it["url"], ex))

    # EN
    en_title = f"Review — {title_base}"
    en_parts = []
    en_parts.append(f"<p>This is a quick but grounded take on <b>{title_base}</b>. "
                    f"Rather than plot summary, we focus on structure, motifs, and what makes it rewatchable.</p>")
    en_parts.append("<h2>Why it works</h2><ul>" +
                    "".join(f"<li>{s}</li>" for s in [
                        "Clear stakes per chapter; tension resets before it cools",
                        "Audio motifs and silence used as pressure",
                        "Character ‘agency’ visible in small decisions"
                    ]) + "</ul>")
    if excerpts:
        en_parts.append("<h2>Notable lines from reviews</h2>")
        for t,u,ex in excerpts:
            en_parts.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>')
    en_parts.append("<h2>Verdict</h2><p>Highly rewatchable. If you enjoy layered tension and playful structure, this stands up.</p>")
    en_parts.append("{AFFILIATE_ITEMS}")
    en_body = "\n".join(en_parts)

    # KO
    ko_title = f"리뷰 — {title_base}"
    ko_parts = []
    ko_parts.append(f"<p><b>{title_base}</b>를 줄거리 요약이 아니라 구조·모티프 관점에서 짧고 굵게 봅니다.</p>")
    ko_parts.append("<h2>좋은 이유</h2><ul>" +
                    "".join(f"<li>{s}</li>" for s in [
                        "챕터마다 위험과 목표가 선명하고, 긴장을 식히기 전 다시 조인다",
                        "음향/정적(침묵)을 압력으로 활용",
                        "작은 선택에서 캐릭터의 ‘주도성’이 드러난다"
                    ]) + "</ul>")
    if excerpts:
        ko_parts.append("<h2>리뷰에서 뽑은 한 문단</h2>")
        for t,u,ex in excerpts:
            ko_parts.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>')
    ko_parts.append("<h2>한 줄 평</h2><p>‘겹겹의 긴장’과 장난기 있는 구성 취향이라면 재감상 가치 높음.</p>")
    ko_parts.append("{AFFILIATE_ITEMS}")
    ko_body = "\n".join(ko_parts)

    seed_kw = [mv.get("title","movie"), "film review", mv.get("director","director")]
    img_q = f"{mv.get('title','movie')} movie still poster"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ───── 음악 ─────
def build_music_review_post_bilingual() -> tuple[str,str,str,str,str,list]:
    # 기대 경로: repo 루트에 ytmusic_list.json
    musics = _load_list("ytmusic_list.json", [
        {"title": "Fragment 4 (Love Won’t Leave Me Alone)", "artist": "Kenneth Bager Experience"},
        {"title": "Idioteque", "artist": "Radiohead"},
    ])
    tr = random.choice(musics)
    base = f"{tr.get('title','Track')} — {tr.get('artist','Artist')}"

    q = f"{tr['title']} {tr['artist']} review meaning"
    sn = _ddg(q, 6)
    excerpts = []
    for it in sn[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex: excerpts.append((it["title"], it["url"], ex))

    # EN
    en_title = f"Track Review — {base}"
    en_parts = [
        f"<p><b>{base}</b> in one listenable frame: structure, motif, and re-listen value.</p>",
        "<h2>Production & Structure</h2><ul>" +
        "".join(f"<li>{x}</li>" for x in [
            "Arrangement builds in understated layers; no dead bars",
            "Percussive choices leave room for the vocal hook",
            "Breakdown resets the ear before the final lift",
        ]) + "</ul>"
    ]
    if excerpts:
        en_parts.append("<h2>From reviews</h2>")
        for t,u,ex in excerpts:
            en_parts.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>')
    en_parts += ["<h2>Verdict</h2><p>Replay-friendly. Works on commutes and late-night edits alike.</p>", "{AFFILIATE_ITEMS}"]
    en_body = "\n".join(en_parts)

    # KO
    ko_title = f"트랙 리뷰 — {base}"
    ko_parts = [
        f"<p><b>{base}</b>를 구조·모티프·재청취 가치로 압축 리뷰합니다.</p>",
        "<h2>프로덕션/구성</h2><ul>" +
        "".join(f"<li>{x}</li>" for x in [
            "잔잔하게 레이어가 쌓이며 비는 마디가 없다",
            "퍼커션 선택이 보컬 훅의 공간을 남긴다",
            "브레이크다운으로 귀를 리셋한 뒤 마지막 상승",
        ]) + "</ul>"
    ]
    if excerpts:
        ko_parts.append("<h2>리뷰에서</h2>")
        for t,u,ex in excerpts:
            ko_parts.append(f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>')
    ko_parts += ["<h2>총평</h2><p>반복감상에 강함. 이동/작업 BGM으로 모두 적합.</p>", "{AFFILIATE_ITEMS}"]
    ko_body = "\n".join(ko_parts)

    seed_kw = [tr.get("title","music"), tr.get("artist","artist"), "track review"]
    img_q = f"{tr.get('artist','artist')} {tr.get('title','track')} album cover"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw
