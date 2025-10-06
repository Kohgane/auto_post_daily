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

    r = _req(f"{base}/list/{list_id}", params={"api_key": key, "language": "ko-KR"}, timeout=REQ_TIMEOUT)
    data = r.json(); items = data.get("items", [])
    if not items: raise RuntimeError("Empty TMDB list")

    mv = random.choice(items); mid = mv["id"]
    # ko 우선 → en 보강
    title_ko = mv.get("title") or mv.get("original_title") or "제목 미상"
    year = (mv.get("release_date") or "")[:4]
    overview_ko = mv.get("overview") or ""
    if not overview_ko:
        r_en = _req(f"{base}/movie/{mid}", params={"api_key": key, "language":"en-US"}, timeout=REQ_TIMEOUT)
        overview_ko = r_en.json().get("overview") or ""
    poster = mv.get("poster_path")
    poster_url = f"https://image.tmdb.org/t/p/w780{poster}" if poster else None
    tmdb_url = f"https://www.themoviedb.org/movie/{mid}"

    # 2) TMDB 리뷰(영문) + DDG 스니펫 2~3개 + 본문 발췌
    review_excerpt = ""
    try:
        rev_r = _req(f"{base}/movie/{mid}/reviews", params={"api_key": key, "language":"en-US"}, timeout=REQ_TIMEOUT)
        revs = rev_r.json().get("results", [])
        if revs: review_excerpt = _shorten(_strip_html(random.choice(revs).get("content","")), 900)
    except Exception as e:
        print("[WARN] tmdb review fail:", e)

    ddg = _ddg(f"{title_ko} {year} review analysis", 6)
    ext = []
    for it in ddg[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex: ext.append((it["title"], it["url"], ex))

    # 3) EN 본문
    en_title = f"Review — {title_ko} ({year})"
    en_parts = []
    en_parts.append(_p(f"This is a grounded take on <b>{title_ko} ({year})</b>. "
                       f"We focus on structure, motifs, and rewatch value rather than plot summary."))
    if poster_url:
        en_parts.append(f'<p><a href="{tmdb_url}" target="_blank" rel="noopener">'
                        f'<img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_ko:
        en_parts.append(_h2("Synopsis (brief)")); en_parts.append(_p(_shorten(overview_ko, 900)))
    if ext:
        en_parts.append(_h2("From reviews"))
        for t,u,ex in ext: en_parts.append(f'<blockquote>{ex}<br>'
                                           f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>')
    if review_excerpt:
        en_parts.append(_h2("A telling paragraph")); en_parts.append(_p(review_excerpt))
    en_parts.append(_h2("Verdict")); en_parts.append(_p("Rewatchable. If you like layered tension and playful structure, this holds up."))
    en_parts.append(_p(f'Official page: <a href="{tmdb_url}" target="_blank" rel="noopener">{tmdb_url}</a>'))
    en_parts.append("{AFFILIATE_ITEMS}")
    en_body = _ensure_len_sections("\n".join(en_parts), "en", {
        "why": ["Clear stakes per chapter", "Sound and silence used as pressure", "Agency visible in small decisions"],
        "watch": ["Opening interrogation", "Midpoint reversal", "Final set-piece framing"],
        "faq": ["Q: Is it violent? A: Stylized more than graphic."]
    })

    # 4) KO 본문
    ko_title = f"리뷰 — {title_ko} ({year})"
    ko_parts = []
    ko_parts.append(_p(f"<b>{title_ko} ({year})</b>를 줄거리 요약보다 ‘구조·모티프·재감상 가치’ 관점에서 봅니다."))
    if poster_url:
        ko_parts.append(f'<p><a href="{tmdb_url}" target="_blank" rel="noopener">'
                        f'<img src="{poster_url}" alt="{title_ko}" style="max-width:100%;border-radius:12px"/></a></p>')
    if overview_ko:
        ko_parts.append(_h2("짧은 소개")); ko_parts.append(_p(_shorten(overview_ko, 900)))
    if ext:
        ko_parts.append(_h2("리뷰에서 뽑은 문단"))
        for t,u,ex in ext: ko_parts.append(f'<blockquote>{ex}<br>'
                                           f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>')
    if review_excerpt:
        ko_parts.append(_h2("요지를 담은 한 문단")); ko_parts.append(_p(review_excerpt))
    ko_parts.append(_h2("총평")); ko_parts.append(_p("‘겹겹의 긴장’과 장난기 있는 구성을 좋아한다면 재감상 가치 높습니다."))
    ko_parts.append(_p(f'공식 페이지: <a href="{tmdb_url}" target="_blank" rel="noopener">{tmdb_url}</a>'))
    ko_parts.append("{AFFILIATE_ITEMS}")
    ko_body = _ensure_len_sections("\n".join(ko_parts), "ko", {
        "why": ["챕터마다 위험과 목표 선명", "음향/정적을 압력으로 활용", "작은 선택에서 주도성 드러남"],
        "watch": ["오프닝 심문", "중반 반전", "클라이맥스 구도"],
        "faq": ["Q: 수위 높은가요? A: 과도한 고어보단 연출형 긴장감."]
    })

    seed_kw = [title_ko, "film review", year]
    img_q = f"{title_ko} movie poster"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw

def build_music_review_post_bilingual():
    key = os.getenv("YOUTUBE_API_KEY")
    playlist_id = os.getenv("YOUTUBE_PLAYLIST_ID")
    if not key or not playlist_id:
        raise RuntimeError("YouTube API secrets missing (YOUTUBE_API_KEY / YOUTUBE_PLAYLIST_ID)")

    url = "https://www.googleapis.com/youtube/v3/playlistItems"
    r = _req(url, params={
        "part": "snippet,contentDetails",
        "maxResults": 50,
        "playlistId": playlist_id,
        "key": key,
    }, timeout=REQ_TIMEOUT)
    items = r.json().get("items", [])
    if not items: raise RuntimeError("Empty YouTube playlist")

    song = random.choice(items); snip = song.get("snippet", {})
    title = snip.get("title") or "제목 미상"
    channel = snip.get("videoOwnerChannelTitle") or snip.get("channelTitle") or ""
    vid = (snip.get("resourceId") or {}).get("videoId")
    yurl = f"https://www.youtube.com/watch?v={vid}" if vid else ""
    thumb = ((snip.get("thumbnails") or {}).get("maxres") or {}).get("url") \
         or ((snip.get("thumbnails") or {}).get("standard") or {}).get("url") \
         or ((snip.get("thumbnails") or {}).get("high") or {}).get("url")

    desc = snip.get("description") or ""
    desc_clean = _shorten(_strip_html(desc), 1100)

    # 외부 리뷰 스니펫
    ddg = _ddg(f"{title} {channel} review meaning", 6)
    ext = []
    for it in ddg[:2]:
        ex = _fetch_excerpt(it["url"])
        if ex: ext.append((it["title"], it["url"], ex))

    base = f"{title}" + (f" — {channel}" if channel else "")

    # EN
    en_title = f"Track Review — {base}"
    en_parts = []
    en_parts.append(_p(f"<b>{base}</b> in one listenable frame: structure, motif, and re-listen value."))
    if thumb and yurl:
        en_parts.append(f'<p><a href="{yurl}" target="_blank" rel="noopener">'
                        f'<img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    if desc_clean:
        en_parts.append(_h2("Artist’s notes / description")); en_parts.append(_p(desc_clean))
    en_parts.append(_h2("Production & Structure"))
    en_parts.append(_ul([
        "Arrangement builds in understated layers; no dead bars",
        "Percussive choices leave room for the vocal hook",
        "Breakdown resets the ear before the final lift",
    ]))
    if ext:
        en_parts.append(_h2("From reviews"))
        for t,u,ex in ext:
            en_parts.append(f'<blockquote>{ex}<br>'
                            f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">Source: {t}</a></blockquote>')
    en_parts.append(_h2("Verdict"))
    en_parts.append(_p("Replay-friendly. Works on commutes and late-night edits alike."))
    en_parts.append(_p(f'Listen: <a href="{yurl}" target="_blank" rel="noopener">{yurl}</a>'))
    en_parts.append("{AFFILIATE_ITEMS}")
    en_body = _ensure_len_sections("\n".join(en_parts), "en", {
        "why": ["Hook placement and space", "Subtle dynamic lift", "Mix leaves headroom"],
        "listen": ["First hook entry", "Bridge textures", "Outro decay"]
    })

    # KO
    ko_title = f"트랙 리뷰 — {base}"
    ko_parts = []
    ko_parts.append(_p(f"<b>{base}</b>를 구조·모티프·재청취 가치로 압축 리뷰합니다."))
    if thumb and yurl:
        ko_parts.append(f'<p><a href="{yurl}" target="_blank" rel="noopener">'
                        f'<img src="{thumb}" alt="{title}" style="max-width:100%;border-radius:12px"/></a></p>')
    if desc_clean:
        ko_parts.append(_h2("아티스트/공식 설명")); ko_parts.append(_p(desc_clean))
    ko_parts.append(_h2("프로덕션/구성"))
    ko_parts.append(_ul([
        "잔잔하게 레이어가 쌓이며 비는 마디가 없다",
        "퍼커션 선택이 보컬 훅의 공간을 남긴다",
        "브레이크다운으로 귀를 리셋한 뒤 마지막 상승",
    ]))
    if ext:
        ko_parts.append(_h2("리뷰에서"))
        for t,u,ex in ext:
            ko_parts.append(f'<blockquote>{ex}<br>'
                            f'<a href="{u}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {t}</a></blockquote>')
    ko_parts.append(_h2("총평"))
    ko_parts.append(_p("반복감상에 강함. 이동/작업 BGM으로 모두 적합."))
    ko_parts.append(_p(f'듣기: <a href="{yurl}" target="_blank" rel="noopener">{yurl}</a>'))
    ko_parts.append("{AFFILIATE_ITEMS}")
    ko_body = _ensure_len_sections("\n".join(ko_parts), "ko", {
        "why": ["훅 배치/여백", "절제된 다이내믹 상승", "믹스 헤드룸 확보"],
        "listen": ["첫 훅 진입", "브리지 질감", "아웃트로 잔향"]
    })

    seed_kw = [title, channel, "track review"]
    img_q = f"{title} album cover"
    return en_title, en_body, ko_title, ko_body, img_q, seed_kw
