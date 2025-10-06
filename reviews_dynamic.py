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

def _req(url: str, params=None, timeout=12):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

def _strip_html(s: str) -> str:
    s = re.sub(r"(?is)<[^>]+>", " ", s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s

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
