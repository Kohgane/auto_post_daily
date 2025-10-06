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

def _ensure_len_sections(body_html: str, lang: str, extras: dict) -> str:
    """본문이 짧으면 자동으로 섹션·리스트·FAQ를 덧대 길이/밀도를 보강."""
    import re
    def plain(s): 
        s = re.sub(r"(?is)<[^>]+>", " ", s or "")
        return re.sub(r"\s+", " ", s).strip()
    need = 1400  # 목표 최소 본문 길이(문자)
    if len(plain(body_html)) >= need:
        return body_html

    H2 = "<h2>{}</h2>"
    P  = "<p>{}</p>"
    UL = lambda items: "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"

    if lang == "en":
        # 보강 섹션(영문)
        add = []
        if extras.get("context"):
            add += [H2.format("Context & Background"), P.format(extras["context"])]
        add += [H2.format("What to listen/watch for"),
                UL(extras.get("watch_for", []))]
        if extras.get("compare"):
            add += [H2.format("If you liked this…"), UL(extras["compare"])]
        if extras.get("faq"):
            add += [H2.format("Quick Q&A"), UL(extras["faq"])]
        if extras.get("sources"):
            add += [H2.format("Sources"), UL([f'<a href="{u}" target="_blank" rel="noopener">{t}</a>'
                                              for t,u in extras["sources"]])]
        body_html += "\n" + "\n".join(add)
    else:
        # 보강 섹션(한글)
        add = []
        if extras.get("context_ko"):
            add += [H2.format("맥락/배경"), P.format(extras["context_ko"])]
        add += [H2.format("감상 포인트"),
                UL(extras.get("watch_for_ko", []))]
        if extras.get("compare_ko"):
            add += [H2.format("이런 작품이 좋았다면"), UL(extras["compare_ko"])]
        if extras.get("faq_ko"):
            add += [H2.format("빠른 Q&A"), UL(extras["faq_ko"])]
        if extras.get("sources"):
            add += [H2.format("참고 자료"), UL([f'<a href="{u}" target="_blank" rel="noopener">{t}</a>'
                                              for t,u in extras["sources"]])]
        body_html += "\n" + "\n".join(add)
    return body_html

def build_movie_review_post_bilingual():
    key = os.getenv("TMDB_API_KEY")
    list_id = os.getenv("TMDB_LIST_ID")
    if not key or not list_id:
        raise RuntimeError("TMDB API secrets missing (TMDB_API_KEY / TMDB_LIST_ID)")

    base = "https://api.themoviedb.org/3"

    r = requests.get(f"{base}/list/{list_id}",
                     params={"api_key": key, "language": "ko-KR"},
                     timeout=REQ_TIMEOUT)
    r.raise_for_status()
    items = (r.json() or {}).get("items", [])
    if not items: raise RuntimeError("Empty TMDB list")
    mv = random.choice(items)
    mid = mv["id"]

    # ko 우선 정보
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

    # 리뷰 API(영문) → 인용 3개
    review_excerpt = []
    rev = requests.get(f"{base}/movie/{mid}/reviews",
                       params={"api_key": key, "language": "en-US"},
                       timeout=REQ_TIMEOUT)
    if rev.ok:
        for it in (rev.json() or {}).get("results", [])[:3]:
            txt = _shorten(_strip_html(it.get("content","")), 700)
            if txt: review_excerpt.append(txt)

    # 외부 스니펫 3개
    ddg = _ddg(f"{title_ko} review analysis", 8)[:3]
    ex_snippets = []
    for it in ddg:
        ex = _fetch_excerpt(it["url"])
        if ex: ex_snippets.append((it["title"], it["url"], ex))

    # EN 본문
    en_title = f"Review — {title_ko} ({release_year})" if release_year else f"Review — {title_ko}"
    en = []
    if poster_url:
        en.append(f'<p><a href="__SELF_URL__"><img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    en += [
        _p(f"Concise take on <b>{title_ko}</b>—structure, motifs, and rewatch value."),
        _h2("Quick context"),
        _ul([f"Release year: {release_year or 'N/A'}",
             f"TMDB: <a href=\"{tmdb_url}\" target=\"_blank\" rel=\"noopener\">open</a>"]),
        _h2("Why it works"),
        _ul(["Clear stakes per sequence",
             "Silence used as pressure",
             "Agency visible in small decisions"])
    ]
    if overview_ko:
        en += [_h2("Synopsis (short)"), _p(_shorten(overview_ko, 900))]
    if review_excerpt:
        en.append(_h2("From official/user reviews"))
        en += [f"<blockquote>{ex}</blockquote>" for ex in review_excerpt]
    if ex_snippets:
        en.append(_h2("External takes"))
        en += [f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>'
               for t,u,ex in ex_snippets]
    en.append(_h2("Verdict"))
    en.append(_p("Highly rewatchable if you like layered tension and playful structure."))
    en.append("{AFFILIATE_ITEMS}")
    en_body = "\n".join(en)

    # KO 본문
    ko_title = f"리뷰 — {title_ko} ({release_year})" if release_year else f"리뷰 — {title_ko}"
    ko = []
    if poster_url:
        ko.append(f'<p><a href="__SELF_URL__"><img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko += [
        _p(f"<b>{title_ko}</b>를 ‘구조·모티프·재감상 가치’로 압축 리뷰합니다."),
        _h2("기본 정보"),
        _ul([f"개봉: {release_year or 'N/A'}",
             f"TMDB: <a href=\"{tmdb_url}\" target=\"_blank\" rel=\"noopener\">열기</a>"]),
        _h2("좋은 지점"),
        _ul(["시퀀스마다 위험·목표가 선명",
             "정적(침묵)을 압력으로 활용",
             "작은 선택에서 주도성이 드러남"])
    ]
    if overview_ko:
        ko += [_h2("간단 시놉시스"), _p(_shorten(overview_ko, 900))]
    if review_excerpt:
        ko.append(_h2("리뷰에서 한 문단"))
        ko += [f"<blockquote>{ex}</blockquote>" for ex in review_excerpt]
    if ex_snippets:
        ko.append(_h2("외부 관점"))
        ko += [f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>'
               for t,u,ex in ex_snippets]
    ko.append(_h2("총평"))
    ko.append(_p("‘겹겹의 긴장’과 장난기 있는 구성을 좋아한다면 재감상 가치가 높습니다."))
    ko.append("{AFFILIATE_ITEMS}")
    ko_body = "\n".join(ko)

    # 길이/구성 보강
    extras = {
        "context": "Where the film sits in the director’s style and how tension is layered.",
        "context_ko": "감독의 스타일 안에서 작품이 차지하는 위치와 긴장감의 설계 방식.",
        "watch_for": ["Blocking & camera movement", "Sonic motif vs silence", "How scenes reset the stakes"],
        "watch_for_ko": ["블로킹/카메라 움직임", "사운드 모티프와 정적의 대비", "장면별 긴장 재설정"],
        "compare": ["If you like chaptered narratives", "Fans of dialogue-driven tension"],
        "compare_ko": ["챕터식 내러티브 선호자", "대사 중심 긴장감 선호자"],
        "faq": ["Is it rewatchable? — Yes, layers reveal on rewatch.",
                "Too violent? — More about tension than gore."],
        "faq_ko": ["재감상 가치? — 층위가 드러나 재감상에 유리.",
                   "폭력 수위? — 고어보다는 긴장 설계 중심."],
        "sources": [(t,u) for t,u,_ in ex_snippets][:3]
    }
    en_body = _ensure_len_sections(en_body, "en", extras)
    ko_body = _ensure_len_sections(ko_body, "ko", extras)

    seed_kw = [mv.get("title","movie"), "film review"]
    img_q = f"{title_ko} movie poster"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw


def build_music_review_post_bilingual():
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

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

    th = sn.get("thumbnails") or {}
    thumb = (th.get("maxres") or {}).get("url") or (th.get("standard") or {}).get("url") \
            or (th.get("high") or {}).get("url") or (th.get("medium") or {}).get("url")

    # 외부 스니펫 최대 3개
    ddg = _ddg(f"{title} {channel} review meaning", 8)[:3]
    ex_snippets = []
    for it in ddg:
        ex = _fetch_excerpt(it["url"])
        if ex: ex_snippets.append((it["title"], it["url"], ex))

    # EN
    en_title = f"Track Review — {title} — {channel}" if channel else f"Track Review — {title}"
    en = []
    if thumb:
        en.append(f'<p><a href="__SELF_URL__"><img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    en += [
        _p(f"<b>{title}</b> in one listenable frame: structure, motifs, and re-listen value."),
        _h2("Play first"),
        _p(f'<a href="{y_url}" target="_blank" rel="noopener">Open on YouTube</a>' if y_url else "Link unavailable."),
        _h2("Production & Structure"),
        _ul(["Layered arrangement; no dead bars",
             "Percussive choices leave space for the hook",
             "Breakdown resets the ear before the final lift"]),
    ]
    if ex_snippets:
        en.append(_h2("External takes"))
        en += [f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>'
               for t,u,ex in ex_snippets]
    en.append(_h2("Verdict"))
    en.append(_p("Replay-friendly; works for commutes and late-night edits alike."))
    en.append("{AFFILIATE_ITEMS}")
    en_body = "\n".join(en)

    # KO
    ko_title = f"트랙 리뷰 — {title} — {channel}" if channel else f"트랙 리뷰 — {title}"
    ko = []
    if thumb:
        ko.append(f'<p><a href="__SELF_URL__"><img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    ko += [
        _p(f"<b>{title}</b>를 구조·모티프·재청취 가치로 요약 리뷰합니다."),
        _h2("먼저 듣기"),
        _p(f'<a href="{y_url}" target="_blank" rel="noopener">YouTube에서 열기</a>' if y_url else "링크를 찾지 못했습니다."),
        _h2("프로덕션/구성"),
        _ul(["레이어가 차곡차곡 쌓이며 비는 마디가 없다",
             "퍼커션 선택이 보컬 훅의 공간을 남긴다",
             "브레이크다운으로 귀를 리셋한 뒤 마지막 상승"]),
    ]
    if ex_snippets:
        ko.append(_h2("외부 리뷰 한 문단"))
        ko += [f'<blockquote>{ex}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>'
               for t,u,ex in ex_snippets]
    ko.append(_h2("총평"))
    ko.append(_p("반복 재생에 강함. 이동/작업 BGM으로 모두 적합합니다."))
    ko.append("{AFFILIATE_ITEMS}")
    ko_body = "\n".join(ko)

    # 길이/구성 보강
    extras = {
        "context": "Where the track sits in the artist’s catalog; mood & use cases.",
        "context_ko": "아티스트 디스코그래피 안에서의 위치, 무드/활용 상황.",
        "watch_for": ["Hook placement vs percussion", "How breakdown resets attention", "Stereo field details"],
        "watch_for_ko": ["훅과 퍼커션의 자리 배치", "브레이크다운의 리셋 지점", "스테레오 필드 포인트"],
        "compare": ["If you like minimal groove", "Fans of late-night electronica"],
        "compare_ko": ["미니멀 그루브 선호자", "야간 일렉트로니카 취향"],
        "faq": ["Good for focus? — Yes, low fatigue across repeats.",
                "Best volume? — Slightly lower than pop to keep the space."],
        "faq_ko": ["집중용? — 반복에도 피로감 낮음.",
                   "볼륨? — 팝보다 약간 낮게 유지 추천."],
        "sources": [(t,u) for t,u,_ in ex_snippets][:3]
    }
    en_body = _ensure_len_sections(en_body, "en", extras)
    ko_body = _ensure_len_sections(ko_body, "ko", extras)

    seed_kw = [title, channel, "track review"]
    img_q = f"{title} album cover"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw
