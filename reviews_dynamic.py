# reviews_dynamic.py
# ───────────────────────────────────────────────────
# 영화/음악: GitHub Secrets의 TMDB/YT 리스트를 기반으로 1개 랜덤 선택
# + DuckDuckGo 스니펫/발췌 섞어서 EN/KO 각각 ‘길게’ 생성
# ───────────────────────────────────────────────────
import os, json, random, re, html
from datetime import datetime
from bs4 import BeautifulSoup
import requests

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"
REQ_TIMEOUT = 12

# ── 공통 유틸 ────────────────────────────────────────────────────────────────
def _req(url: str, params=None, timeout=REQ_TIMEOUT):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

def _strip_html(t):
    return re.sub(r"(?is)<[^>]+>", " ", t or "").strip()

def _shorten(t, n=1400):
    t = (t or "").strip()
    return (t[:n] + "…") if len(t) > n else t

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items if i) + "</ul>"
def _ol(items): return "<ol>" + "".join(f"<li>{html.escape(i)}</li>" for i in items if i) + "</ol>"

def _ensure_len(body: str, min_plain: int = 1200) -> str:
    plain = _strip_html(body)
    if len(plain) >= min_plain:
        return body
    # 길이 보강: 체크/팁/요약 자동 추가
    extra = [
        _h2("추가 노트 / Extra Notes"),
        _ul(["핵심만 기록해 두면 다음에 더 빨라집니다.","과잉 도구보다 ‘순서’ 집중.","주간 리셋 15분을 고정하세요."]),
    ]
    return body + "\n" + "\n".join(extra)

def _ddg(q: str, n=6):
    """DuckDuckGo 경량 HTML 결과에서 상위 n개 추출"""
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
    """대상 페이지에서 meta description 또는 첫 꽤 긴 <p> 1개 가져오기"""
    try:
        r = _req(url, timeout=10)
        html_txt = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html_txt)
        if m:
            return _strip_html(m.group(1))[:420]
        soup = BeautifulSoup(html_txt, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 80:
                return t[:420]
    except Exception as e:
        print("[WARN] excerpt fail:", e)
    return ""

def _render_links_block(title: str, pairs: list[tuple[str,str]]):
    lis = []
    for lab, url in pairs:
        if not url: continue
        lis.append(f'<li><a href="{url}" target="_blank" rel="noopener">{html.escape(lab)}</a></li>')
    if not lis: return ""
    return _h2("Links") + "<ul>" + "".join(lis) + "</ul>"

# ───────── MOVIE (TMDB) ─────────
def build_movie_review_post_bilingual() -> tuple[str,str,str,str,str,list]:
    """
    EN/KO 완전 분리:
    - EN: 영어 개요(en-US) + 리뷰 스니펫(영문) + 포스터/백드롭 2장 모두 TMDB 상세로 링크
    - KO: 한국어 개요(ko-KR) + 같은 스니펫을 한국어 헤더로만 정리 + 포스터/백드롭 2장 모두 TMDB 상세로 링크
    """
    import html
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"
    img_base = "https://image.tmdb.org/t/p"
    headers = {"accept": "application/json"}

    # 리스트(ko 우선으로 제목만 확보)
    rlist = requests.get(f"{base}/list/{list_id}",
                         params={"api_key": key, "language": "ko-KR"},
                         headers=headers, timeout=REQ_TIMEOUT)
    rlist.raise_for_status()
    items = rlist.json().get("items", [])
    if not items:
        raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]

    # 디테일: EN/KO를 따로 가져온다
    det_en = requests.get(f"{base}/movie/{mid}",
                          params={"api_key": key, "language": "en-US"},
                          timeout=REQ_TIMEOUT).json()
    det_ko = requests.get(f"{base}/movie/{mid}",
                          params={"api_key": key, "language": "ko-KR"},
                          timeout=REQ_TIMEOUT).json()

    title_en = det_en.get("title") or det_en.get("original_title") or mv.get("original_title") or "Untitled"
    title_ko = det_ko.get("title") or det_ko.get("original_title") or mv.get("title") or "제목 미상"
    year = (det_en.get("release_date") or det_ko.get("release_date") or "")[:4]

    overview_en = det_en.get("overview") or ""
    overview_ko = det_ko.get("overview") or ""

    poster = det_en.get("poster_path") or det_ko.get("poster_path")
    backdrop = det_en.get("backdrop_path") or det_ko.get("backdrop_path")
    poster_url = f"{img_base}/w780{poster}" if poster else None
    back_url   = f"{img_base}/w1280{backdrop}" if backdrop else None

    tmdb_url = f"https://www.themoviedb.org/movie/{mid}"

    # 리뷰(영문) — TMDB reviews 사용
    rev_r = requests.get(f"{base}/movie/{mid}/reviews",
                         params={"api_key": key, "language": "en-US"},
                         timeout=REQ_TIMEOUT)
    excerpts = []
    if rev_r.ok:
        for it in (rev_r.json().get("results") or [])[:3]:
            author = it.get("author") or "Review"
            content = it.get("content") or ""
            content = _shorten(_strip_html(content), 900)
            if content:
                excerpts.append((author, content))

    # 공통 섹션 생성 유틸
    def _img_pair_block(title_for_alt: str) -> str:
        parts = []
        if poster_url:
            parts.append(
                f'<p><a href="{tmdb_url}" target="_blank" rel="noopener nofollow">'
                f'<img src="{poster_url}" alt="{html.escape(title_for_alt)} poster" '
                f'style="max-width:100%;border-radius:12px"/></a></p>'
            )
        if back_url:
            parts.append(
                f'<p><a href="{tmdb_url}" target="_blank" rel="noopener nofollow">'
                f'<img src="{back_url}" alt="{html.escape(title_for_alt)} still" '
                f'style="max-width:100%;border-radius:12px"/></a></p>'
            )
        return "\n".join(parts)

    # EN 본문
    en_title = f"Review — {title_en} ({year})" if year else f"Review — {title_en}"
    en_parts = []
    en_parts.append(f"<p>This is a grounded take on <b>{html.escape(title_en)}</b>, focusing on structure, motif, and tension cycles.</p>")
    en_parts.append(_img_pair_block(title_en))
    if overview_en:
        en_parts.append("<h2>Synopsis (from TMDB)</h2>")
        en_parts.append(_p(html.escape(overview_en)))
    if excerpts:
        en_parts.append("<h2>From Reviews</h2>")
        for author, ex in excerpts:
            en_parts.append(f"<blockquote>{html.escape(ex)}<br><span style='font-size:0.9em;color:#666'>Source: TMDB — {html.escape(author)}</span></blockquote>")
    en_parts.append("<h2>Why it works</h2><ul>"
                    "<li>Chapter stakes reset before cooling</li>"
                    "<li>Sound motifs and silence as pressure</li>"
                    "<li>Agency visible in small decisions</li>"
                    "</ul>")
    en_parts.append("<h2>Verdict</h2><p>Rewatchable if you enjoy layered tension and playful structure.</p>")
    en_parts.append(f'<p><a href="{tmdb_url}" target="_blank" rel="noopener">Open on TMDB</a></p>')
    en_body = "\n".join(en_parts)

    # KO 본문
    ko_title = f"리뷰 — {title_ko} ({year})" if year else f"리뷰 — {title_ko}"
    ko_parts = []
    ko_parts.append(f"<p><b>{html.escape(title_ko)}</b>를 줄거리 나열이 아닌 구조·모티프·긴장 주기로 짧게 정리합니다.</p>")
    ko_parts.append(_img_pair_block(title_ko))
    if overview_ko:
        ko_parts.append("<h2>줄거리 (TMDB)</h2>")
        ko_parts.append(_p(html.escape(overview_ko)))
    if excerpts:
        ko_parts.append("<h2>리뷰에서</h2>")
        for author, ex in excerpts:
            # 영문 인용은 그대로 두고, 레이블만 한글
            ko_parts.append(f"<blockquote>{html.escape(ex)}<br><span style='font-size:0.9em;color:#666'>출처: TMDB — {html.escape(author)}</span></blockquote>")
    ko_parts.append("<h2>좋은 이유</h2><ul>"
                    "<li>챕터 단위로 위험·목표가 선명</li>"
                    "<li>음향/정적을 압력으로 활용</li>"
                    "<li>작은 선택에서 캐릭터 주도성 확인</li>"
                    "</ul>")
    ko_parts.append("<h2>총평</h2><p>‘겹겹의 긴장’과 장난기 있는 구성 취향이라면 재감상 가치가 큽니다.</p>")
    ko_parts.append(f'<p><a href="{tmdb_url}" target="_blank" rel="noopener">TMDB 상세 보기</a></p>')
    ko_body = "\n".join(ko_parts)

    seed_kw = [title_en, "film review", "TMDB"]
    img_q = f"{title_en} movie poster still"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ───────── MUSIC (YouTube) ─────────
def build_music_review_post_bilingual():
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

    it = random.choice(items)
    sn = it.get("snippet", {}) or {}
    title = sn.get("title") or "Unknown track"
    channel = sn.get("videoOwnerChannelTitle") or sn.get("channelTitle") or ""
    vid = (sn.get("resourceId") or {}).get("videoId")
    thumb = ((sn.get("thumbnails") or {}).get("maxres") or {}).get("url") \
         or ((sn.get("thumbnails") or {}).get("high") or {}).get("url")
    desc = _shorten(_strip_html(sn.get("description") or ""), 1000)

    base = f"{title}" + (f" — {channel}" if channel else "")
    yurl = f"https://www.youtube.com/watch?v={vid}" if vid else None

    # EN
    en_title = f"Track Review — {base}"
    en_parts = []
    if yurl and thumb:
        en_parts.append(
            f'<p><a href="{yurl}" target="_blank" rel="noopener">'
            f'<img src="{thumb}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>')
    en_parts.append(_h2("Production & Structure"))
    en_parts.append("<ul><li>Understated layers; no dead bars</li><li>Percussive choices leave room for the hook</li><li>Breakdown resets the ear before the lift</li></ul>")
    if desc:
        en_parts.append(_h2("Notes")); en_parts.append(_p(html.escape(desc)))
    en_parts.append(_h2("Verdict")); en_parts.append(_p("Replay-friendly; commute and late-night edits alike."))
    if yurl:
        en_parts.append(_p(f'<a href="{yurl}" target="_blank" rel="noopener">Play on YouTube</a>'))

    # KO
    ko_title = f"트랙 리뷰 — {base}"
    ko_parts = []
    if yurl and thumb:
        ko_parts.append(
            f'<p><a href="{yurl}" target="_blank" rel="noopener">'
            f'<img src="{thumb}" alt="{html.escape(title)}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko_parts.append(_h2("프로덕션/구성"))
    ko_parts.append("<ul><li>잔잔한 레이어로 비는 마디가 없다</li><li>퍼커션이 보컬 훅의 공간을 남긴다</li><li>브레이크다운으로 귀를 리셋 후 상승</li></ul>")
    if desc:
        ko_parts.append(_h2("메모")); ko_parts.append(_p(html.escape(desc)))
    ko_parts.append(_h2("총평")); ko_parts.append(_p("반복 감상에 강함. 이동/야간 작업 BGM 모두 적합."))
    if yurl:
        ko_parts.append(_p(f'<a href="{yurl}" target="_blank" rel="noopener">YouTube에서 듣기</a>'))

    img_q = f"{title} album cover music"
    seed_kw = [title, channel or "music", "track review"]
    return en_title, "\n".join(en_parts), ko_title, "\n".join(ko_parts), img_q, seed_kw

# ──────────────────────────────── K-CAFES (seed + Places opt) ─────────────────
def build_kcafe_post_bilingual():
    """
    kcafes.json 에서 1곳(+옵션: GOOGLE_PLACES_API_KEY로 정보 보강)
    kcafes.json 예:
      [
        {"name":"카페 어니언 안국","address":"서울 종로구 ...","lat":37.5766,"lon":126.9850,"tags":["디저트"]},
        ...
      ]
    """
    cafes = _load_json("kcafes.json", fallback=[
        {"name":"카페 어니언 안국","address":"서울 종로구","lat":37.5766,"lon":126.9850,"tags":["디저트"]},
        {"name":"펠트커피 여의도점","address":"서울 영등포구","lat":37.5239,"lon":126.9270,"tags":["스페셜티"]},
    ])
    cf = random.choice(cafes)
    name = cf.get("name") or "카페"
    addr = cf.get("address") or ""
    lat, lon = cf.get("lat"), cf.get("lon")
    tags = cf.get("tags") or []

    # Places(선택)로 전화/영업시간 보강 (키 없으면 패스)
    phone, opening = "", ""
    g_places = os.getenv("GOOGLE_PLACES_API_KEY")
    if g_places and name:
        try:
            # Text Search
            ts = _req("https://maps.googleapis.com/maps/api/place/textsearch/json",
                      params={"query": f"{name} {addr}", "key": g_places}).json()
            results = ts.get("results") or []
            if results:
                place_id = results[0].get("place_id")
                if place_id:
                    det = _req("https://maps.googleapis.com/maps/api/place/details/json",
                               params={"place_id": place_id, "key": g_places, "language":"ko"}).json()
                    res = (det.get("result") or {})
                    phone = res.get("formatted_phone_number") or ""
                    opening_hours = (res.get("opening_hours") or {}).get("weekday_text") or []
                    opening = " / ".join(opening_hours[:2])
        except Exception as e:
            print("[WARN] places enrich fail:", e)

    # 외부 스니펫: 메뉴/후기/인테리어
    q = f"{name} 후기 메뉴 인테리어"
    ddg = _ddg(q, 6)
    excerpts = []
    for it in ddg[:3]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            excerpts.append((it["title"], it["url"], ex))

    nmap = gmap = ""
    if lat is not None and lon is not None:
        nmap = f"https://map.naver.com/v5/?c={lon},{lat},16,0,0,0,dh"
        gmap = f"https://www.google.com/maps?q={lat},{lon}"

    # EN
    en_title = f"Korean Cafe — {name}"
    en_parts = [
        _p(f"A quick but usable profile of <b>{name}</b>."),
        _h2("Basics"),
        _ul([f"Address: {addr}" if addr else "", f"Tags: {', '.join(tags)}" if tags else "",
             f"Phone: {phone}" if phone else "", f"Opening: {opening}" if opening else ""])
    ]
    if nmap or gmap:
        en_parts.append(_render_links_block(name, [("Naver Map", nmap), ("Google Map", gmap)]))
    if excerpts:
        en_parts.append(_h2("From reviews"))
        for t,u,ex in excerpts:
            en_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {html.escape(t)}</a></blockquote>')
    en_parts += [
        _h2("Photo tips"),
        _ul(["Window light table if possible","Keep background simple","Avoid heavy props"]),
        "{AFFILIATE_ITEMS}"
    ]
    en_body = _ensure_len("\n".join(en_parts), 1000)

    # KO
    ko_title = f"한국 카페 — {name}"
    ko_parts = [
        _p(f"<b>{name}</b>를 방문 전 핵심만 보기 좋게 정리했습니다."),
        _h2("기본 정보"),
        _ul([f"주소: {addr}" if addr else "", f"태그: {', '.join(tags)}" if tags else "",
             f"전화: {phone}" if phone else "", f"영업: {opening}" if opening else ""])
    ]
    if nmap or gmap:
        ko_parts.append(_render_links_block(name, [("네이버 지도", nmap), ("Google 지도", gmap)]))
    if excerpts:
        ko_parts.append(_h2("후기에서 발췌"))
        for t,u,ex in excerpts:
            ko_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {html.escape(t)}</a></blockquote>')
    ko_parts += [
        _h2("사진 팁"),
        _ul(["창가 자연광 자리 추천","밝고 단정한 배경 선택","소품은 과하지 않게"]),
        "{AFFILIATE_ITEMS}"
    ]
    ko_body = _ensure_len("\n".join(ko_parts), 1000)

    seed_kw = [name, "korean cafe", "review", "interior"]
    img_q = f"{name} cafe interior"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw
