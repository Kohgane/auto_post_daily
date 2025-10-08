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

# --- TECH (KO/EN) 확장 버전 ---
def _ko_tech():
    title = f"업무 자동화로 하루 1시간 절약하기 — 실전 운영 가이드 ({_now_tag()})"
    parts = []
    parts.append(_p("툴을 늘리기보다 ‘흐름을 한 단계 줄이는’ 데서 시작하세요. 아래 순서를 그대로 따라하면 오늘 바로 적용할 수 있습니다."))
    parts.append(_h2("1) 입력 통로 단순화"))
    parts.append(_ul([
        "이메일 → 태그/라벨 3개로만 분류(대기/액션/읽을거리)",
        "회의 노트 → 동일 템플릿(결정/할 일/메모)으로 고정",
        "링크 저장 → 1곳으로 일원화(예: Notion Inbox)"
    ]))
    parts.append(_h2("2) 자동 분류/라우팅(노코드)"))
    parts.append(_ul([
        "Gmail 필터 + 라벨 → To-do로 푸시(Zapier/IFTTT/Make)",
        "캘린더 요약 → 회의 종료 후 5분 리마인더 + 회의노트 링크",
        "파일명 규칙 → 업로드 시 규칙 자동변환(YYYYMMDD_프로젝트)"
    ]))
    parts.append(_h2("3) 주간 15분 리셋"))
    parts.append(_ol([
        "대기/액션 인박스 0 만들기",
        "다음 주 3대 목표만 재정의",
        "자동화가 과도/중복인지 점검(한 번에 한 단계만)"
    ]))
    parts.append(_h2("실전 예시(초보용)"))
    parts.append(_ul([
        "메일 제목에 ‘[액션]’ 포함 → 태그 자동 + Todo로 이동",
        "회의 끝나면 슬랙에 ‘결정/할 일’만 요약 푸시",
        "다운로드 폴더 정리 스크립트: 확장자별/날짜별 이동"
    ]))
    parts.append(_p("핵심: 자동화는 ‘다음 시작을 빠르게’ 만드는 데만 집중합니다."))
    body = "\n".join(parts)
    kw = ["automation","gmail filter","zapier","weekly reset"]
    return title, body, kw

def _en_tech():
    title = f"Save ~1h/day with Practical Automation — Field Guide ({_now_tag()})"
    parts = []
    parts.append(_p("Start by removing a step from your flow, not by adding tools. Follow the sequence below and you can ship it today."))
    parts.append(_h2("1) Collapse intake channels"))
    parts.append(_ul([
        "Email → only 3 labels (Waiting/Action/Read)",
        "Meeting notes → one template (Decisions/Actions/Notes)",
        "Links → a single inbox (e.g., Notion Inbox)"
    ]))
    parts.append(_h2("2) No-code routing"))
    parts.append(_ul([
        "Gmail filter + label → push to to-do (Zapier/IFTTT/Make)",
        "Calendar recap → 5-min post-meeting reminder + note link",
        "Filename rule → normalize on upload (YYYYMMDD_project)"
    ]))
    parts.append(_h2("3) Weekly 15-minute reset"))
    parts.append(_ol([
        "Zero out Waiting/Action inboxes",
        "Re-pick top-3 goals for next week",
        "Check over-automation and duplication (one step at a time)"
    ]))
    parts.append(_h2("Starter recipes"))
    parts.append(_ul([
        "Subject starts with ‘[Action]’ → label + to-do pipe",
        "After meeting, push ‘Decisions/Actions’ to Slack",
        "Downloads folder cleanup: move by date/type"
    ]))
    parts.append(_p("Principle: optimize for ‘faster next start’, not novelty."))
    body = "\n".join(parts)
    kw = ["automation","gmail filter","zapier","weekly reset"]
    return title, body, kw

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

# === [ADD] bilingual builders for travel / kcafes =============================

def build_travel_review_post_bilingual():
    """
    travel_seed.json에서 랜덤 1도시 + DDG 스니펫 → EN/KO 병기
    반환: (t_en, b_en, t_ko, b_ko, img_q, seed_kw)
    """
    import os, json, random, html
    from datetime import datetime

    seed_path = "travel_seed.json"
    if not os.path.exists(seed_path):
        seeds = [{"country":"Japan","city":"Tokyo","themes":["market","museum","cafe"]}]
    else:
        seeds = json.load(open(seed_path,"r",encoding="utf-8"))
    it = random.choice(seeds)
    country = it.get("country","")
    city = it.get("city","")
    month = datetime.utcnow().strftime("%B")

    # DDG
    q = f"{city} {month} travel tips"
    res = _ddg_search_snippets(q, max_results=6)
    ex = []
    for r in res[:2]:
        txt = _fetch_excerpt(r["url"])
        if txt:
            ex.append((r["title"], r["url"], txt))

    # EN
    t_en = f"{city} — Quick Planner ({month})"
    b_en = []
    b_en.append(_p(f"Short and usable notes for <b>{html.escape(city)}</b>, {html.escape(country)}, in {month}."))
    if it.get("themes"):
        b_en.append(_h2("Themes")); b_en.append("<ul>"+ "".join(f"<li>{html.escape(x)}</li>" for x in it["themes"]) +"</ul>")
    if res:
        b_en.append(_h2("Helpful links"))
        b_en.append("<ul>"+ "".join(f'<li><a href="{r["url"]}" target="_blank" rel="noopener">{html.escape(r["title"])}</a> — {html.escape(_shorten(r.get("desc",""),120))}</li>' for r in res[:4]) +"</ul>")
    if ex:
        b_en.append(_h2("From the web"))
        for t,u,txt in ex:
            b_en.append(f"<blockquote>{html.escape(txt)}<br><a href='{u}' target='_blank' rel='noopener' style='font-size:0.9em;color:#666'>Source: {html.escape(t)}</a></blockquote>")
    b_en.append(_h2("Tips")); b_en.append("<ul><li>Local SIM / transit card</li><li>Do signature foods at lunch</li><li>Pick safe areas for night views</li></ul>")

    # KO
    t_ko = f"{city} — {month} 핵심 여행 노트"
    b_ko = []
    b_ko.append(_p(f"{month}에 <b>{html.escape(country)} {html.escape(city)}</b>를 여행할 때 바로 쓸 수 있는 핵심 팁만 모았습니다."))
    if it.get("themes"):
        b_ko.append(_h2("핵심 테마")); b_ko.append("<ul>"+ "".join(f"<li>{html.escape(x)}</li>" for x in it["themes"]) +"</ul>")
    if res:
        b_ko.append(_h2("추천 자료")); 
        b_ko.append("<ul>"+ "".join(f'<li><a href="{r["url"]}" target="_blank" rel="noopener">{html.escape(r["title"])}</a> — {html.escape(_shorten(r.get("desc",""),120))}</li>' for r in res[:4]) +"</ul>")
    if ex:
        b_ko.append(_h2("현장감 한 문단"));
        for t,u,txt in ex:
            b_ko.append(f"<blockquote>{html.escape(txt)}<br><a href='{u}' target='_blank' rel='noopener' style='font-size:0.9em;color:#666'>출처: {html.escape(t)}</a></blockquote>")
    b_ko.append(_h2("여행 팁")); b_ko.append("<ul><li>현지 SIM/교통카드</li><li>대표 음식은 낮 시간대</li><li>야경은 치안 좋은 구역</li></ul>")

    img_q = f"{city} {country} city skyline travel"
    seed_kw = [city, country, month, "travel tips"]
    return t_en, "\n".join(b_en), t_ko, "\n".join(b_ko), img_q, seed_kw


def build_kcafe_review_post_bilingual():
    """
    kcafes.json + DDG 스니펫 → EN/KO 병기
    반환: (t_en, b_en, t_ko, b_ko, img_q, seed_kw)
    """
    import os, json, random, html
    path="kcafes.json"
    if not os.path.exists(path):
        cafes=[{"name":"카페 어니언 안국","address":"서울 종로구","lat":37.5766,"lon":126.9850,"tags":["디저트","브런치"]}]
    else:
        cafes=json.load(open(path,"r",encoding="utf-8"))
    c=random.choice(cafes)
    name=c.get("name","카페"); addr=c.get("address","")
    lat=c.get("lat"); lon=c.get("lon"); tags=c.get("tags") or []
    q=random.choice([f"{name} 리뷰", f"{name} 메뉴", f"{name} 인테리어"])
    res=_ddg_search_snippets(q, max_results=6)
    ex=[]
    for r in res[:2]:
        txt=_fetch_excerpt(r["url"])
        if txt:
            ex.append((r["title"], r["url"], txt))
    nmap=gmap=""
    if lat is not None and lon is not None:
        nmap=f"https://map.naver.com/v5/?c={lon},{lat},16,0,0,0,dh"
        gmap=f"https://www.google.com/maps?q={lat},{lon}"

    # EN
    t_en=f"Cafe — {name}"
    b_en=[]
    b_en.append(_p(f"Quick look at <b>{html.escape(name)}</b> before a visit. Essentials only."))
    info=[]
    if addr: info.append(f"Address: {html.escape(addr)}")
    if tags: info.append("Tags: " + ", ".join(html.escape(x) for x in tags))
    if nmap: info.append(f'NAVER Map: <a href="{nmap}" target="_blank" rel="noopener">open</a>')
    if gmap: info.append(f'Google Maps: <a href="{gmap}" target="_blank" rel="noopener">open</a>')
    if info: b_en.append("<ul>"+"".join(f"<li>{x}</li>" for x in info)+"</ul>")
    if res:
        b_en.append(_h2("References"))
        b_en.append("<ul>"+ "".join(f'<li><a href="{r["url"]}" target="_blank" rel="noopener">{html.escape(r["title"])}</a> — {html.escape(_shorten(r.get("desc",""),140))}</li>' for r in res[:4]) +"</ul>")
    if ex:
        b_en.append(_h2("From the web"))
        for t,u,txt in ex:
            b_en.append(f"<blockquote>{html.escape(txt)}<br><a href='{u}' target='_blank' rel='noopener' style='font-size:0.9em;color:#666'>Source: {html.escape(t)}</a></blockquote>")

    # KO
    t_ko=f"카페 — {name}"
    b_ko=[]
    b_ko.append(_p(f"<b>{html.escape(name)}</b> 방문 전 판단에 필요한 핵심만 모았습니다."))
    info=[]
    if addr: info.append(f"주소: {html.escape(addr)}")
    if tags: info.append("태그: " + ", ".join(html.escape(x) for x in tags))
    if nmap: info.append(f'네이버 지도: <a href="{nmap}" target="_blank" rel="noopener">열기</a>')
    if gmap: info.append(f'Google 지도: <a href="{gmap}" target="_blank" rel="noopener">열기</a>')
    if info: b_ko.append("<ul>"+"".join(f"<li>{x}</li>" for x in info)+"</ul>")
    if res:
        b_ko.append(_h2("참고 자료"))
        b_ko.append("<ul>"+ "".join(f'<li><a href="{r["url"]}" target="_blank" rel="noopener">{html.escape(r["title"])}</a> — {html.escape(_shorten(r.get("desc",""),140))}</li>' for r in res[:4]) +"</ul>")
    if ex:
        b_ko.append(_h2("한 문단 요약"))
        for t,u,txt in ex:
            b_ko.append(f"<blockquote>{html.escape(txt)}<br><a href='{u}' target='_blank' rel='noopener' style='font-size:0.9em;color:#666'>출처: {html.escape(t)}</a></blockquote>")

    img_q=f"{name} korean cafe interior"
    seed_kw=[name,"korean cafe","review"]
    return t_en, "\n".join(b_en), t_ko, "\n".join(b_ko), img_q, seed_kw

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
