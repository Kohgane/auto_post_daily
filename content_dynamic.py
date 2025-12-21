# content_dynamic.py
# ─────────────────────────────────────────────────────────────────
# 카테고리별 '한국어/영어' 본문을 각각 생성 + 길이 보강 + 외부 스니펫 섞기
# ─────────────────────────────────────────────────────────────────
import os, re, json, random
from datetime import datetime
import requests
from bs4 import BeautifulSoup

BUILDERS_KO = {}
BUILDERS_EN = {}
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
        "healthcare":"medical technology smart health device",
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
    title = f"2025 경제 구조 읽기 — 데이터 기반 생존 전략 ({_now_tag()})"
    parts = []
    parts.append(_p("경제를 읽는다는 것은 ‘속도보다 순서’를 이해하는 일입니다. 아래는 거시지표·소비패턴·자산배분 관점에서 보는 핵심 포인트입니다."))
    parts.append(_h2("1) 글로벌 거시 흐름"))
    parts.append(_ul([
        "미국: 금리 피크아웃 → 완만한 인하 예상",
        "중국: 부동산 구조조정 지속, 소비 위축",
        "한국: 수출 회복세, 내수 둔화 — 2025 상반기 변곡점"
    ]))
    parts.append(_h2("2) 소비 및 자산 트렌드"))
    parts.append(_ul([
        "MZ세대: 소비보다 경험 중심 투자(음악·전시·여행)",
        "부동산 → 리츠/조각투자 비중 상승",
        "달러자산 분산: ETF/머니마켓펀드 선호"
    ]))
    parts.append(_h2("3) 투자 포지션 전략"))
    parts.append(_ul([
        "현금비중 30% 이상 유지",
        "기술/에너지 섹터 중심 분산",
        "환율 변동성 대비 — 달러선물 or 금 ETF 활용"
    ]))
    parts.append(_p("핵심: ‘타이밍’보다 ‘구조의 방향’을 잡아라."))
    kw = ["economy","inflation","macro","investment"]
    return title, "\n".join(parts), kw

def _en_economy():
    title = f"Reading 2025 Economy — Data-Driven Survival Playbook ({_now_tag()})"
    parts = []
    parts.append(_p("Economic reading is not about speed but sequence. Here's a macro-to-personal framework."))
    parts.append(_h2("1) Global Macro"))
    parts.append(_ul([
        "US: rate peak-out, mild easing ahead",
        "China: property restructure, muted demand",
        "Korea: export rebound, domestic slowdown — mid-2025 inflection"
    ]))
    parts.append(_h2("2) Consumer & Asset Trends"))
    parts.append(_ul([
        "Gen MZ: experience > ownership",
        "Property → fractional & REIT exposure",
        "USD assets via ETFs and money-market funds"
    ]))
    parts.append(_h2("3) Investment Positioning"))
    parts.append(_ul([
        "Keep >30% cash buffer",
        "Diversify in tech/energy sectors",
        "Hedge FX via USD futures or gold ETF"
    ]))
    parts.append(_p("Principle: structure beats timing."))
    kw = ["macro","economy","investment","strategy"]
    return title, "\n".join(parts), kw

def _ko_crypto():
    title = f"비트코인 이후의 전략 — 실전 암호화폐 운영 가이드 ({_now_tag()})"
    parts = []
    parts.append(_p("단기 시세보다 '현금 흐름과 리스크 관리'를 중심으로 설계해야 합니다. 아래는 실전 트레이더와 장기 투자자 모두가 적용 가능한 운영 루틴입니다."))
    parts.append(_h2("1) 포트폴리오 구분"))
    parts.append(_ul([
        "단기 트레이드 (10~20%) — 변동성 활용, 명확한 손절 규칙",
        "중기 스윙 (30~40%) — 트렌드 추종, 펀더멘털 검증",
        "장기 홀드 (40~60%) — 인플레이션 해지 및 거버넌스 참여"
    ]))
    parts.append(_h2("2) 리스크 매니지먼트"))
    parts.append(_ul([
        "1포지션 당 2% 룰: 손실 허용치 초과 시 포지션 축소",
        "스테이블 코인 분리 보관 — USDT / USDC / DAI 분산",
        "DeFi 이자 수익은 원금 손실 가능성 감안 후 제한적 사용"
    ]))
    parts.append(_h2("3) 자동화 & 데이터 소스"))
    parts.append(_ul([
        "TradingView 알람 → 텔레그램 봇 자동 통보",
        "Coingecko API → Google Sheet 연동해 일일 변동률 기록",
        "포지션 리밸런싱 자동화: 30일 주기 리밸런스 스크립트"
    ]))
    parts.append(_p("핵심: 시장을 예측하려 하지 말고, 구조적 손실을 방지하라."))
    kw = ["bitcoin", "crypto", "defi", "automation"]
    return title, "\n".join(parts), kw

def _en_crypto():
    title = f"Beyond Bitcoin — Practical Crypto Management Guide ({_now_tag()})"
    parts = []
    parts.append(_p("Focus less on prediction and more on protecting structure and liquidity."))
    parts.append(_h2("1) Portfolio Layers"))
    parts.append(_ul([
        "Short-term trades (10–20%) — strict stops, volatility plays",
        "Swing positions (30–40%) — trend-following, fundamental filters",
        "Long-term holds (40–60%) — inflation hedge & governance"
    ]))
    parts.append(_h2("2) Risk Management"))
    parts.append(_ul([
        "2% rule per position",
        "Diversify stablecoins (USDT / USDC / DAI)",
        "DeFi yield farming: limited use, monitor impermanent loss"
    ]))
    parts.append(_h2("3) Automation & Data"))
    parts.append(_ul([
        "TradingView alerts → Telegram bot feed",
        "Coingecko API → Google Sheets daily sync",
        "Auto rebalance every 30 days"
    ]))
    parts.append(_p("Principle: defense first, alpha second."))
    kw = ["bitcoin", "crypto", "defi", "risk management"]
    return title, "\n".join(parts), kw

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

def _ko_kbeauty():
    title = f"K-Beauty 루틴 & 브랜드 전략 — 글로벌 감성 트렌드 ({_now_tag()})"
    parts = []
    parts.append(_p("K-Beauty는 '과학적 감성'을 중심으로 진화하고 있습니다. 아래는 브랜드·셀러·소비자 관점 모두에 적용 가능한 최신 루틴입니다."))
    parts.append(_h2("1) 기본 구조"))
    parts.append(_ul([
        "3단계 루틴: 클렌징 → 토너/앰플 → 보습/UV",
        "성분 중심 트렌드: 레티놀, 펩타이드, 판테놀",
        "패키징/향의 ‘감각적 스토리텔링’ 강화"
    ]))
    parts.append(_h2("2) 해외 시장 확장 포인트"))
    parts.append(_ul([
        "성분 표기 투명성 — INCI 기반",
        "비건 인증 / Cruelty-free 마크 필수",
        "SNS 바이럴은 ‘Before/After’ 시각화 중심"
    ]))
    parts.append(_h2("3) 실전 판매 전략"))
    parts.append(_ul([
        "TikTok Shop: 짧은 사용감 클립 + 자막 강조",
        "Amazon US: A+ 콘텐츠 등록 + 전성분 이미지화",
        "스마트스토어: 리뷰·사진·영상 큐레이션 자동화"
    ]))
    parts.append(_p("핵심: 성분이 아니라 ‘감각의 결과’를 팔아라."))
    kw = ["kbeauty", "skincare", "trend", "branding"]
    return title, "\n".join(parts), kw

def _en_kbeauty():
    title = f"K-Beauty Routine & Brand Playbook — Global Sensory Trend ({_now_tag()})"
    parts = []
    parts.append(_p("K-Beauty evolves through ‘scientific emotion’ — data-backed empathy."))
    parts.append(_h2("1) Core Routine"))
    parts.append(_ul([
        "3 steps: cleanse → tone/serum → moisture/SPF",
        "Ingredient trends: retinol, peptides, panthenol",
        "Packaging/branding: tactile minimalism & scent stories"
    ]))
    parts.append(_h2("2) Global Expansion Tips"))
    parts.append(_ul([
        "Full INCI transparency",
        "Vegan / Cruelty-free labeling mandatory",
        "Viral videos = ‘before/after’ transformation visuals"
    ]))
    parts.append(_h2("3) Sales Execution"))
    parts.append(_ul([
        "TikTok Shop: sensory short clips + captions",
        "Amazon A+: ingredient storytelling in image panels",
        "Naver SmartStore: auto-review curation"
    ]))
    parts.append(_p("Sell results, not routines."))
    kw = ["kbeauty", "skincare", "branding", "global"]
    return title, "\n".join(parts), kw
def _ko_photography():
    title = f"사진가의 루틴 — 감정·빛·기술의 교차점 ({_now_tag()})"
    parts = []
    parts.append(_p("사진은 기술보다 ‘맥락’을 다루는 작업입니다. 장비와 감성의 밸런스를 맞추는 루틴을 아래에 정리했습니다."))
    parts.append(_h2("1) 장비 세팅"))
    parts.append(_ul([
        "RAW 촬영 기본, 화이트밸런스 수동 고정",
        "렌즈별 색감 프로파일 저장 (24-70 / 35 / 85)",
        "Lightroom 프리셋은 ‘톤 커브 기준’으로 설계"
    ]))
    parts.append(_h2("2) 감정·스토리 연출"))
    parts.append(_ul([
        "빛의 방향보다 피사체의 시선 먼저 관찰",
        "도시/인물/정물별 감정 레퍼런스 보드 운영",
        "색감 일관성을 위해 LUT·필름룩 라이브러리 구축"
    ]))
    parts.append(_h2("3) 콘텐츠 수익화"))
    parts.append(_ul([
        "Unsplash / Pexels 업로드 — 포트폴리오 트래픽 확보",
        "Instagram → 프리셋·사진집 판매 연결",
        "스마트스토어 → 오리지널 프린트 판매(리미티드 넘버링)"
    ]))
    parts.append(_p("핵심: ‘찍는 기술’보다 ‘남기는 이유’가 먼저다."))
    kw = ["photography", "lightroom", "preset", "storytelling"]
    return title, "\n".join(parts), kw

def _en_photography():
    title = f"Photographer’s Routine — Where Emotion Meets Light ({_now_tag()})"
    parts = []
    parts.append(_p("Photography is context, not just exposure. Balance technique with intention."))
    parts.append(_h2("1) Technical Setup"))
    parts.append(_ul([
        "Shoot RAW, fix white balance manually",
        "Lens-specific profiles (24–70 / 35 / 85)",
        "Tone-curve-first preset design"
    ]))
    parts.append(_h2("2) Emotion & Story"))
    parts.append(_ul([
        "Observe gaze before light direction",
        "Use emotion boards by subject (street, portrait, still life)",
        "Maintain color consistency via LUT/film emulations"
    ]))
    parts.append(_h2("3) Monetization"))
    parts.append(_ul([
        "Upload to Unsplash/Pexels for reach",
        "Sell presets or photo zines via social links",
        "Offer limited prints on SmartStore or Etsy"
    ]))
    parts.append(_p("Principle: your reason matters more than your ratio."))
    kw = ["photography", "storytelling", "preset", "visual design"]
    return title, "\n".join(parts), kw

def _ko_healthcare():
    title = f"건강관리의 미래를 탐색하다: AHA의 2026 환경 스캔에서 얻은 통찰 ({_now_tag()})"
    parts = []
    parts.append(_p("미국병원협회(AHA)의 2026 환경 스캔 리포트를 바탕으로, 헬스케어 산업의 주요 트렌드와 실전 적용 가능한 인사이트를 정리했습니다. 디지털 헬스케어부터 예방의학, 개인화된 의료 서비스까지 — 미래 건강관리의 핵심을 파악하세요."))
    
    parts.append(_h2("1) 디지털 헬스케어 혁명"))
    parts.append(_ul([
        "AI 기반 진단 시스템 확산 — 영상의학, 병리학 분야 선도",
        "원격의료(Telehealth) 일상화 — 만성질환 관리 중심",
        "웨어러블 헬스 디바이스 — 실시간 바이탈 모니터링",
        "전자건강기록(EHR) 상호운용성 향상으로 환자 중심 데이터 통합"
    ]))
    
    parts.append(_h2("2) 예방의학과 웰빙 트렌드"))
    parts.append(_ul([
        "개인 맞춤형 건강검진 — 유전자 분석 기반 예방 프로그램",
        "정신건강 케어 확대 — 디지털 치료제(DTx) 및 앱 기반 상담",
        "영양관리 자동화 — AI 식단 추천 및 장내 마이크로바이옴 분석",
        "운동처방 디지털화 — 스마트 피트니스 및 가상 트레이닝"
    ]))
    
    parts.append(_h2("3) 헬스케어 접근성과 형평성"))
    parts.append(_ul([
        "소외지역 원격진료 확대 — 모바일 클리닉 및 5G 인프라 활용",
        "다언어 의료 서비스 — AI 통역 시스템 도입",
        "저비용 진단 키트 보급 — 가정용 자가진단 장비 확산",
        "커뮤니티 기반 건강 프로그램 — 지역 맞춤형 예방 캠페인"
    ]))
    
    parts.append(_h2("4) 데이터 보안과 윤리"))
    parts.append(_ul([
        "의료 데이터 암호화 표준 강화 — HIPAA 준수 및 블록체인 활용",
        "환자 동의 관리 시스템 — 투명한 데이터 사용 정책",
        "AI 알고리즘 공정성 검증 — 편향 방지 및 설명 가능한 AI",
        "사이버 보안 투자 확대 — 랜섬웨어 대응 및 의료기관 보호"
    ]))
    
    parts.append(_h2("5) 스마트 헬스 제품 추천"))
    parts.append(_ul([
        "Apple Watch Series 9 / Samsung Galaxy Watch 6 — 심박수, 혈중산소, ECG 측정",
        "Fitbit Charge 6 — 스트레스 관리 및 수면 분석",
        "Omron 혈압계 / 혈당 측정기 — 가정용 만성질환 관리",
        "Philips 공기청정기 — 실내 공기질 개선으로 호흡기 건강",
        "Theragun 마사지건 — 근육 회복 및 통증 완화",
        "Lumen 대사 분석기 — 호흡 분석으로 개인 맞춤 영양 가이드"
    ]))
    
    parts.append(_p("핵심: 미래 헬스케어는 '치료'에서 '예방과 개인화'로 전환됩니다. 데이터 기반 건강관리와 디지털 도구를 활용해 능동적으로 건강을 관리하세요."))
    parts.append(_p(f"<small>출처: American Hospital Association (AHA) 2026 Environmental Scan Report | 최종 업데이트: {_now_tag()}</small>"))
    
    kw = ["healthcare", "AHA 2026", "digital health", "preventive medicine", "wellness", "smart health devices"]
    return title, "\n".join(parts), kw

def _en_healthcare():
    title = f"Navigating the Future of Health Care: Insights from the AHA's 2026 Environmental Scan ({_now_tag()})"
    parts = []
    parts.append(_p("Based on the American Hospital Association's (AHA) 2026 Environmental Scan, this comprehensive guide explores the transformative trends reshaping healthcare delivery, preventive medicine, and patient-centered care. From digital health innovations to personalized wellness strategies, discover actionable insights for navigating the future of healthcare."))
    
    parts.append(_h2("1) Digital Health Revolution"))
    parts.append(_ul([
        "AI-powered diagnostic systems expanding across radiology and pathology",
        "Telehealth normalization for chronic disease management",
        "Wearable health devices enabling real-time vital sign monitoring",
        "Enhanced EHR interoperability for seamless patient data integration"
    ]))
    
    parts.append(_h2("2) Preventive Medicine & Wellness Trends"))
    parts.append(_ul([
        "Personalized health screenings based on genetic analysis",
        "Mental health care expansion through Digital Therapeutics (DTx) and app-based counseling",
        "Automated nutrition management via AI meal recommendations and microbiome analysis",
        "Digitized exercise prescriptions with smart fitness and virtual training"
    ]))
    
    parts.append(_h2("3) Healthcare Access & Equity"))
    parts.append(_ul([
        "Rural telehealth expansion through mobile clinics and 5G infrastructure",
        "Multilingual medical services with AI interpretation systems",
        "Low-cost diagnostic kit distribution for home-based testing",
        "Community-driven health programs tailored to local needs"
    ]))
    
    parts.append(_h2("4) Data Security & Ethics"))
    parts.append(_ul([
        "Strengthened medical data encryption standards with HIPAA compliance and blockchain",
        "Patient consent management systems ensuring transparent data usage",
        "AI algorithm fairness verification to prevent bias and ensure explainability",
        "Increased cybersecurity investments for ransomware defense and hospital protection"
    ]))
    
    parts.append(_h2("5) Smart Health Product Recommendations"))
    parts.append(_ul([
        "Apple Watch Series 9 / Samsung Galaxy Watch 6 — heart rate, SpO2, ECG tracking",
        "Fitbit Charge 6 — stress management and sleep analysis",
        "Omron blood pressure monitors / glucose meters — home chronic disease management",
        "Philips air purifiers — indoor air quality improvement for respiratory health",
        "Theragun massage guns — muscle recovery and pain relief",
        "Lumen metabolic analyzer — breath analysis for personalized nutrition guidance"
    ]))
    
    parts.append(_p("Key Takeaway: The future of healthcare shifts from reactive treatment to proactive prevention and personalization. Embrace data-driven health management and digital tools to take control of your wellness journey."))
    parts.append(_p(f"<small>Source: American Hospital Association (AHA) 2026 Environmental Scan Report | Last Updated: {_now_tag()}</small>"))
    
    kw = ["healthcare", "AHA 2026", "digital health", "preventive medicine", "wellness", "smart health devices"]
    return title, "\n".join(parts), kw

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

BUILDERS_KO.update({
    "crypto": _ko_crypto,
    "kbeauty": _ko_kbeauty,
    "photography": _ko_photography,
    "economy": _ko_economy,
    "healthcare": _ko_healthcare,
    "health": _ko_healthcare,
})

BUILDERS_EN.update({
    "crypto": _en_crypto,
    "kbeauty": _en_kbeauty,
    "photography": _en_photography,
    "economy": _en_economy,
    "healthcare": _en_healthcare,
    "health": _en_healthcare,
})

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
