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

# ──────────────────────────────── MUSIC (YouTube) ─────────────────────────────
def build_music_review_post_bilingual():
    """
    YOUTUBE_PLAYLIST_ID에서 랜덤 1곡 → EN/KO 리뷰 본문 + 썸네일 + YouTube 링크
    외부 스니펫: DuckDuckGo → Genius/Lyrics/Last.fm 등 발췌
    """
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    r = requests.get(
        "https://www.googleapis.com/youtube/v3/playlistItems",
        params={"part": "snippet,contentDetails", "maxResults": 50, "playlistId": playlist_id, "key": key},
        timeout=REQ_TIMEOUT
    )
    r.raise_for_status()
    items = r.json().get("items", [])
    if not items:
        raise RuntimeError("Empty YouTube playlist")

    song = random.choice(items)
    sn = song.get("snippet", {}) or {}
    title = sn.get("title") or "Untitled"
    artist = sn.get("videoOwnerChannelTitle") or sn.get("channelTitle") or ""
    vid = (sn.get("resourceId") or {}).get("videoId")
    ylink = f"https://www.youtube.com/watch?v={vid}" if vid else ""
    thumb = ((sn.get("thumbnails") or {}).get("maxres") or {}).get("url") \
         or ((sn.get("thumbnails") or {}).get("high") or {}).get("url") \
         or ((sn.get("thumbnails") or {}).get("standard") or {}).get("url")

    # 외부 스니펫
    queries = [
        f"{title} {artist} review",
        f"{title} {artist} lyrics meaning",
        f"{title} {artist} interpretation",
        f"{title} {artist} site:genius.com",
        f"{title} {artist} site:last.fm",
    ]
    excerpts = []
    for q in queries:
        for res in _ddg(q, 4):
            ex = _fetch_excerpt(res["url"])
            if ex and ex not in [x[2] for x in excerpts]:
                excerpts.append((res["title"], res["url"], ex))
        if len(excerpts) >= 4: break

    # EN
    en_title = f"Track Review — {title} — {artist}" if artist else f"Track Review — {title}"
    en_parts = [
        _p(f"This review of <b>{title}</b> by {artist or 'the artist'} focuses on structure, motif, and replay value."),
    ]
    if thumb:
        en_parts.append(f'<p><a href="{ylink}" target="_blank" rel="noopener"><img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    en_parts += [
        _h2("Structure & Texture"),
        _ul([
            "Layered arrangement without dead space.",
            "Percussive choices leave room for the vocal hook.",
            "The drop is restrained yet decisive."
        ]),
        _h2("From Reviews")
    ]
    if excerpts:
        for t,u,ex in excerpts[:3]:
            en_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {html.escape(t)}</a></blockquote>')
    else:
        en_parts.append(_p("External excerpts unavailable; summarized via arrangement analysis."))
    en_parts += [
        _h2("Verdict"),
        _p("A low-key anthem balancing melancholy and clarity. Strong replay value."),
        _render_links_block(title, [("YouTube (Watch)", ylink)]),
        "{AFFILIATE_ITEMS}"
    ]
    en_body = _ensure_len("\n".join(en_parts), 1300)

    # KO
    ko_title = f"트랙 리뷰 — {title} — {artist}" if artist else f"트랙 리뷰 — {title}"
    ko_parts = [
        _p(f"<b>{title}</b>({artist})를 구조·모티프·재감상 가치 관점에서 간결하게 정리했습니다."),
    ]
    if thumb:
        ko_parts.append(f'<p><a href="{ylink}" target="_blank" rel="noopener"><img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko_parts += [
        _h2("구조와 질감"),
        _ul([
            "빈틈이 적은 레이어링으로 명료함이 유지됩니다.",
            "퍼커션 톤이 보컬 훅을 가리지 않으며 긴장을 줍니다.",
            "절제된 드롭으로 완급 조절이 인상적입니다."
        ]),
        _h2("리뷰에서")
    ]
    if excerpts:
        for t,u,ex in excerpts[:3]:
            ko_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {html.escape(t)}</a></blockquote>')
    else:
        ko_parts.append(_p("외부 리뷰가 부족하여 편곡/청취 피드백을 바탕으로 요약했습니다."))
    ko_parts += [
        _h2("총평"),
        _p("잔잔한 멜랑콜리와 선명한 질감의 균형이 매력적입니다. 반복 재생에 적합합니다."),
        _render_links_block(title, [("YouTube 바로 듣기", ylink)]),
        "{AFFILIATE_ITEMS}"
    ]
    ko_body = _ensure_len("\n".join(ko_parts), 1300)
    seed_kw = [title, artist or "artist", "track review", "lyrics meaning"]
    img_q = f"{title} album cover {artist}"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ──────────────────────────────── MOVIE (TMDB) ────────────────────────────────
def build_movie_review_post_bilingual():
    """
    TMDB 리스트에서 1편 랜덤 → 포스터/개요/영문 리뷰 발췌 + EN/KO 본문
    링크: TMDB 영화 상세, 포스터 클릭시 TMDB 이동
    """
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"
    # 리스트 가져오기 (ko 우선)
    r = requests.get(f"{base}/list/{list_id}", params={"api_key": key, "language": "ko-KR"}, timeout=REQ_TIMEOUT)
    r.raise_for_status()
    items = r.json().get("items", [])
    if not items:
        raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]
    title_ko = mv.get("title") or mv.get("original_title") or "제목 미상"
    overview_ko = mv.get("overview") or ""
    poster = mv.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster}" if poster else ""
    year = (mv.get("release_date") or "")[:4]
    tmdb_link = f"https://www.themoviedb.org/movie/{mid}"

    # en overview 보강
    r_en = requests.get(f"{base}/movie/{mid}", params={"api_key": key, "language": "en-US"}, timeout=REQ_TIMEOUT)
    overview_en = ""
    if r_en.ok:
        overview_en = r_en.json().get("overview") or ""

    # TMDB 리뷰(영문)
    rev_r = requests.get(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language": "en-US"}, timeout=REQ_TIMEOUT)
    excerpts = []
    if rev_r.ok:
        for rv in (rev_r.json().get("results", []) or [])[:3]:
            content = _shorten(_strip_html(rv.get("content","")), 420)
            if content:
                author = rv.get("author") or "review"
                url = rv.get("url") or tmdb_link
                excerpts.append((f"TMDB: {author}", url, content))

    # DDG 보조(비평/해석)
    for res in _ddg(f"{title_ko} {year} review analysis", 4):
        ex = _fetch_excerpt(res["url"])
        if ex:
            excerpts.append((res["title"], res["url"], ex))
        if len(excerpts) >= 5: break

    # EN
    en_title = f"Review — {title_ko} ({year})" if year else f"Review — {title_ko}"
    en_parts = [
        _p(f"This is a grounded take on <b>{title_ko}</b>, focusing on structure, motif, and tension cycles."),
    ]
    if poster_url:
        en_parts.append(f'<p><a href="{tmdb_link}" target="_blank" rel="noopener"><img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_en:
        en_parts.append(_p(_shorten(overview_en, 900)))
    en_parts += [
        _h2("From Reviews")
    ]
    if excerpts:
        for t,u,ex in excerpts[:3]:
            en_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {html.escape(t)}</a></blockquote>')
    en_parts += [
        _h2("Verdict"),
        _p("Rewatchable if you enjoy layered tension and playful structure."),
        _render_links_block(title_ko, [("TMDB", tmdb_link)]),
        "{AFFILIATE_ITEMS}"
    ]
    en_body = _ensure_len("\n".join(en_parts), 1300)

    # KO
    ko_title = f"리뷰 — {title_ko} ({year})" if year else f"리뷰 — {title_ko}"
    ko_parts = [
        _p(f"<b>{title_ko}</b>를 줄거리 나열이 아닌 구조·모티프·긴장 주기로 정리합니다."),
    ]
    if poster_url:
        ko_parts.append(f'<p><a href="{tmdb_link}" target="_blank" rel="noopener"><img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_ko:
        ko_parts.append(_p(_shorten(overview_ko, 900)))
    ko_parts += [
        _h2("리뷰에서")
    ]
    if excerpts:
        for t,u,ex in excerpts[:3]:
            ko_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {html.escape(t)}</a></blockquote>')
    ko_parts += [
        _h2("총평"),
        _p("‘겹겹의 긴장’과 장난기 있는 구성 취향이라면 재감상 가치가 큽니다."),
        _render_links_block(title_ko, [("TMDB 상세 보기", tmdb_link)]),
        "{AFFILIATE_ITEMS}"
    ]
    ko_body = _ensure_len("\n".join(ko_parts), 1300)

    seed_kw = [title_ko, "movie review", year or ""]
    img_q = f"{title_ko} movie poster still {year}"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

# ──────────────────────────────── TRAVEL (seed JSON) ──────────────────────────
def build_travel_post_bilingual():
    """
    travel_seed.json에서 (country, city, themes) 1개 랜덤 → EN/KO 추천/팁 + 외부 스니펫
    파일 예:
      [
        {"country":"일본","city":"도쿄","themes":["시장","카페","뮤지엄"]},
        {"country":"프랑스","city":"파리","themes":["루브르","세느강"]}
      ]
    """
    seeds = _load_json("travel_seed.json", fallback=[
        {"country":"일본", "city":"도쿄", "themes":["시장","카페","패스 교통"]},
        {"country":"프랑스", "city":"파리", "themes":["루브르","세느강"]}
    ])
    sd = random.choice(seeds)
    country, city = sd.get("country") or "", sd.get("city") or ""
    themes = sd.get("themes") or []
    month = datetime.utcnow().strftime("%B")

    # 외부 스니펫 (현지 팁)
    q = f"{city} {country} {month} travel tips"
    ddg = _ddg(q, 6)
    excerpts = []
    for it in ddg[:3]:
        ex = _fetch_excerpt(it["url"])
        if ex:
            excerpts.append((it["title"], it["url"], ex))

    gmap = f"https://www.google.com/maps/search/{city}+{country}"
    # EN
    en_title = f"{city} — {month} Notes & Essentials"
    en_parts = [
        _p(f"A compact guide to <b>{city}</b> ({country}) in {month}. Focus on what’s actionable."),
        _h2("Essentials"),
        _ul([
            "Transit pass or city card (buy ahead if possible).",
            "One focused neighborhood walk per day.",
            "Local lunch in daytime; popular spots have shorter queues.",
        ])
    ]
    if themes:
        en_parts += [_h2("Themes"), _ul(themes)]
    if excerpts:
        en_parts.append(_h2("From guides"))
        for t,u,ex in excerpts:
            en_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {html.escape(t)}</a></blockquote>')
    en_parts += [
        _render_links_block(city, [("Google Maps (search)", gmap)]),
        "{AFFILIATE_ITEMS}"
    ]
    en_body = _ensure_len("\n".join(en_parts), 1200)

    # KO
    ko_title = f"{city} — {month} 핵심 팁"
    ko_parts = [
        _p(f"{month}의 <b>{city}</b>({country})를 효율적으로 즐기는 핵심만 모았습니다."),
        _h2("핵심 준비"),
        _ul([
            "교통 패스/도시 카드(가능하면 사전 구매).",
            "하루에 동네 하나만 깊게 걷기.",
            "인기 맛집은 낮 시간대 대기 짧을 때 공략.",
        ])
    ]
    if themes:
        ko_parts += [_h2("테마"), _ul(themes)]
    if excerpts:
        ko_parts.append(_h2("참고 자료"))
        for t,u,ex in excerpts:
            ko_parts.append(f'<blockquote>{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {html.escape(t)}</a></blockquote>')
    ko_parts += [
        _render_links_block(city, [("Google 지도 검색", gmap)]),
        "{AFFILIATE_ITEMS}"
    ]
    ko_body = _ensure_len("\n".join(ko_parts), 1200)

    seed_kw = [city, country, "travel tips", month]
    img_q = f"{city} {country} skyline travel {month}"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

def _load_json(path: str, fallback):
    if not os.path.exists(path):
        return fallback
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print("[WARN] load json fail:", e)
        return fallback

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
