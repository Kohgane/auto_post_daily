# content_dynamic.py
# ─────────────────────────────────────────────────────────────────
# 카테고리별 '한국어/영어' 본문을 각각 생성 + 길이 보강 + 외부 스니펫 섞기
# ─────────────────────────────────────────────────────────────────
import os, re, json, random
from datetime import datetime
import requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"

def _strip_html(s: str) -> str:
    if not s: return ""
    s = re.sub(r"(?is)<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def _req(url: str, params=None, timeout=12):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

def _ddg_search_snippets(query: str, max_results: int = 5) -> list[dict]:
    url = "https://duckduckgo.com/html/"
    out = []
    try:
        r = _req(url, params={"q": query})
        soup = BeautifulSoup(r.text, "html.parser")
        for res in soup.select("div.result__body"):
            a = res.select_one("a.result__a")
            s = res.select_one("a.result__snippet") or res.select_one("div.result__snippet")
            if not a: continue
            href = a.get("href")
            title = _strip_html(a.get_text(" ", strip=True))
            desc = _strip_html(s.get_text(" ", strip=True) if s else "")
            if href and title:
                out.append({"title": title, "url": href, "desc": desc})
            if len(out) >= max_results: break
    except Exception as e:
        print("[WARN] ddg search failed:", e)
    return out

def _fetch_excerpt(url: str) -> str:
    try:
        r = _req(url, timeout=10)
        html = r.text
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html)
        if m: return _strip_html(m.group(1))[:300]
        soup = BeautifulSoup(html, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 70: return t[:300]
    except Exception as e:
        print("[WARN] fetch excerpt failed:", e)
    return ""

def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"
def _ol(items): return "<ol>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ol>"
def _now_tag():
    d = datetime.utcnow()
    return f"{d.year}-{d.month:02d}"

def _ensure_len(body: str, min_plain: int = 1300) -> str:
    plain = _strip_html(body)
    if len(plain) >= min_plain:
        return body
    # 길이 보강: “추가 팁/체크리스트/실수” 자동 추가
    extra = [
        _h2("추가 체크"), _ul(["핵심만 기록하기","주간 한 번 리셋","과잉 도구 금지","다음 시작을 쉽게"]),
        _h2("실수 줄이기"), _ul(["헤드라인만 보고 결론 내리기 금지","지표는 순서대로","루틴 시간 고정"]),
    ]
    return body + "\n" + "\n".join(extra)

def _append_affiliate_placeholder(body: str) -> str:
    # 끝에 제휴 카드 자리 자동 삽입
    if "{AFFILIATE_ITEMS}" not in body:
        body += "\n\n{AFFILIATE_ITEMS}"
    return body

# 이미지 질의 (짧게)
def pick_img_query(category: str, title: str, seed_kw: list[str] | None = None) -> str:
    cat = (category or "").lower().strip()
    t = re.sub(r"[^A-Za-z0-9 ]+", " ", title or "").strip()
    t_short = " ".join(t.split()[:6]) if t else cat
    suffix = {
        "tech":"productivity desk",
        "economy":"chart trend",
        "crypto":"wallet graph",
        "health":"home workout",
        "books":"reading desk",
        "fashion":"street style",
        "coffee":"coffee drip",
        "koreanbeauty":"skincare routine",
        "photography":"camera shot",
        "self-improvement":"notes journal",
        "travel":"city skyline",
        "kcafes":"korean cafe interior",
        "movies":"movie still",
        "music":"album cover"
    }.get(cat, "simple photo")
    return f"{t_short} {suffix}"

# ─────────────────────────────────────────────────────────────────
# 1) 카테고리별 한국어/영어 빌더 (핵심은 '둘 다' 진짜 한국어/영어로 생성)
#    - 너무 길어지지 않게 대표 6개만 보여주고, 나머지는 generic로 커버
# ─────────────────────────────────────────────────────────────────

def _ko_economy():
    title = f"금리·물가를 쉽게 읽는 방법 ({_now_tag()})"
    steps = [
        "헤드라인 CPI → 근원 CPI 순서로 큰 방향만 먼저 본다",
        "서비스/주거비 항목 분해: 임대료·임금 민감도 체크",
        "국채 2년/10년 금리 스프레드로 경기 선행 신호 참고",
        "실질금리(명목-기대물가)로 금융여건 조이기/풀기 가늠",
    ]
    pitfalls = ["한 달치만 보고 방향 단정","기저효과 무시","정책 이벤트 직후 과해석"]
    body = "\n".join([
        _p("지표를 외우기보다 ‘읽는 순서’를 만들면 훨씬 쉬워집니다."),
        _h2("한 번에 읽는 순서"), _ol(steps),
        _h2("자주 하는 실수"), _ul(pitfalls),
        _p("핵심: 월간 큰 방향만 확인하고, 주간 루틴으로 세부를 보완하세요."),
    ])
    return title, body, ["CPI","CORE","yield","real rate"]

def _en_economy():
    title = f"How to Read Inflation & Rates Quickly ({_now_tag()})"
    steps = [
        "Headline CPI → then Core CPI for sticky pressure",
        "Decompose services/housing (rent & wage-sensitive items)",
        "Watch the 2y/10y spread for early-cycle signals",
        "Use real rate (nominal – expected inflation) as a gauge"
    ]
    pitfalls = ["Over-focusing on one month","Ignoring base effects","Over-reading pre/post-FOMC noise"]
    body = "\n".join([
        _p("A fixed reading order beats memorizing every data point."),
        _h2("Fast reading order"), _ol(steps),
        _h2("Common pitfalls"), _ul(pitfalls),
        _p("Bottom line: decide the monthly direction, then refine via a weekly routine."),
    ])
    return title, body, ["CPI","core","yield curve","real rate"]

def _ko_crypto():
    title = f"암호화폐: 가격 말고 구조부터 읽는 법 ({_now_tag()})"
    checks = ["핫/콜드월렛 분리 + 2FA","브리지/스왑 전 수수료·슬리피지 확인","신규 토큰 락업 해제 일정 확인"]
    onchain = ["활성 지갑 수 추이","거래소 보유량 순증/순감","평균 수수료와 변동성"]
    body = "\n".join([
        _p("가격은 ‘결과’고, 리스크는 ‘과정’에서 드러납니다."),
        _h2("리스크 줄이는 체크리스트"), _ul(checks),
        _h2("온체인에서 볼 것"), _ul(onchain),
        _p("과열 구간에서는 수수료/슬리피지/언락 캘린더를 같이 보세요."),
    ])
    return title, body, ["wallet","fees","bridge","on-chain"]

def _en_crypto():
    title = f"Crypto: Read the Structure, Not Just Price ({_now_tag()})"
    checks = ["Split hot/cold wallets + 2FA","Check bridge/swap fees & slippage","Review token unlock/vesting schedules"]
    onchain = ["Active wallets trend","Exchange reserves up/down","Avg fees & volatility"]
    body = "\n".join([
        _p("Price is an outcome; risk lives in the process."),
        _h2("Risk-reduction checklist"), _ul(checks),
        _h2("On-chain signals to watch"), _ul(onchain),
        _p("In overheated markets: always check fees, slippage, and unlock calendars together."),
    ])
    return title, body, ["wallet","fees","bridge","on-chain"]

def _ko_generic(cat):
    title = f"{cat} — 핵심만 빠르게 정리({datetime.utcnow().year})"
    body = "\n".join([
        _p("도구/정보를 늘리기보다 ‘순서’와 ‘기록 구조’를 만드는 것이 먼저입니다."),
        _h2("핵심 포인트"), _ul(["한 가지씩 먼저 자동화","주간 15분 리셋","태그는 7개 이하","검색 중심 구조"]),
        _h2("빠른 실행 체크"), _ol(["오늘 1개만 끝내기","같은 시간/장소에서 시작","한 줄 기록 남기기"]),
    ])
    return title, body, ["routine","starter","checklist"]

def _en_generic(cat):
    title = f"{cat.capitalize()} — Practical Starter ({datetime.utcnow().year})"
    body = "\n".join([
        _p("Build a simple sequence and a searchable note structure first."),
        _h2("Key points"), _ul(["Automate one thing","Weekly 15-minute reset","≤7 tags","Search-first workflow"]),
        _h2("Quick actions"), _ol(["Finish one tiny task today","Same time/place cue","Leave a single-line note"]),
    ])
    return title, body, ["routine","starter","checklist"]

BUILDERS_KO = {
    "economy": _ko_economy,
    "crypto": _ko_crypto,
}
BUILDERS_EN = {
    "economy": _en_economy,
    "crypto": _en_crypto,
}

def ensure_rich_length(body_html: str, lang: str) -> str:
    import re
    def plain(s):
        s = re.sub(r"(?is)<[^>]+>", " ", s or "")
        return re.sub(r"\s+", " ", s).strip()
    if len(plain(body_html)) >= 1400:
        return body_html
    # 공통 보강
    H2 = "<h2>{}</h2>"
    UL = lambda items: "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"
    extra_en = [
        H2.format("Practical checklist"),
        UL(["One small action today","Weekly 15-minute reset","Keep ≤7 tags","Search-first workflow"]),
        H2.format("Common pitfalls"),
        UL(["Over-fitting to tools","Deciding from one datapoint","Skipping weekly review"])
    ]
    extra_ko = [
        H2.format("실전 체크리스트"),
        UL(["오늘 작은 한 가지","주간 15분 리셋","태그 7개 이하","검색 중심 워크플로"]),
        H2.format("자주 하는 실수"),
        UL(["도구에 과도 적응","한 번의 데이터로 결론","주간 점검 생략"])
    ]
    body_html += "\n" + "\n".join(extra_en if lang=="en" else extra_ko)
    return body_html

def build_dynamic_body(category: str, lang: str = "ko"):
    cat = (category or "").lower().strip()
    if lang == "ko":
        fn = BUILDERS_KO.get(cat, lambda: _ko_generic(cat))
    else:
        fn = BUILDERS_EN.get(cat, lambda: _en_generic(cat))
    title, body, seed_kw = fn()
    body = ensure_rich_length(body, lang)
    body = _append_affiliate_placeholder(body)
    img_q = pick_img_query(category, title, seed_kw)
    return title, body, img_q, seed_kw

def build_dynamic_body_bilingual(category: str):
    # 한국어/영어를 ‘각각’ 별도로 생성해서 불일치 문제 제거
    t_ko, b_ko, iq_ko, kw_ko = build_dynamic_body(category, lang="ko")
    t_en, b_en, iq_en, kw_en = build_dynamic_body(category, lang="en")
    # 이미지 질의는 EN 기준으로 단일화(짧고 안전)
    img_q = pick_img_query(category, t_en, kw_en)
    seed_kw = kw_en or kw_ko or []
    b_ko = ensure_rich_length(b_ko, "ko")
    b_en = ensure_rich_length(b_en, "en")
    return t_en, b_en, t_ko, b_ko, seed_kw, img_q
