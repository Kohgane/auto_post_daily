# content_dynamic.py
# 카테고리별 동적 본문 엔진 (네트워크 없이도 매번 다른 글 생성)
import random, re
from datetime import datetime

# --- 공통 유틸 ---------------------------------------------------------------
def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"
def _ol(items): return "<ol>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ol>"
def _now_tag():
    d = datetime.utcnow()
    return f"{d.year}-{d.month:02d}"

def _join_inline(parts, sep=" · "):
    return sep.join([p for p in parts if p])

def _rand_pick(seq, k=1):
    seq = list(seq)
    random.shuffle(seq)
    return seq[:k]

def _build_checklist(label, items):
    return _h2(label) + _ul(items)

# --- 이미지 질의(짧고 안전하게) ---------------------------------------------
def pick_img_query(category: str, title: str, seed_kw: list[str] | None = None) -> str:
    cat = (category or "").lower().strip()
    t = re.sub(r"[^A-Za-z0-9 ]+", " ", title or "").strip()
    # 너무 긴 질의는 Openverse 400/503 빈도가 증가 → 4~6 단어 컷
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

# --- 카테고리별 동적 빌더 ----------------------------------------------------
def _build_economy():
    # 금리/물가 ‘쉽게 읽는 법’ — 매회 다른 예시/체크리스트/함정 생성
    title = random.choice([
        "금리·물가를 쉽게 읽는 방법 ({})".format(_now_tag()),
        "초보도 따라 하는 금리/물가 해석 가이드",
        "뉴스 헤드라인에 흔들리지 않는 인플레이션 읽기"
    ])
    lead = random.choice([
        "지표를 외우는 것보다 ‘순서’를 만들면 훨씬 빨라요.",
        "어려운 수식 없이도 흐름만 잡아도 절반은 끝입니다.",
        "두 가지 표만 꾸준히 보면 뉴스 소음이 줄어듭니다."
    ])
    steps = [
        "헤드라인 CPI: 전년동월 대비 YoY 추세만 먼저 확인",
        "근원(CORE) CPI: 에너지/식품 제외한 ‘끈끈한’ 물가 압력 체크",
        "서비스·주거비 분해: 임대료, 임금 민감도 큰 항목에 주목",
        "국채 2년/10년 금리 스프레드: 경기 선행 시그널 대략 판단",
        "실질금리(명목-기대물가): 금융여건의 ‘조이기/풀기’ 방향 가늠"
    ]
    pitfalls = [
        "한 달치 데이터로 방향을 단정",
        "헤드라인만 보고 근원 동학을 무시",
        "정책 이벤트(FOMC 등) 직전/직후의 과도한 해석",
        "전년동월 기저효과를 간과"
    ]
    weekly = [
        "매주 같은 요일에 10분: 헤드라인·근원 CPI 변화폭 체크",
        "국채 금리 2y/10y 스프레드 스냅샷 기록",
        "실질금리 추정치 업데이트(대략치면 충분)"
    ]
    parts = []
    parts.append(_p(lead))
    parts.append(_h2("한 번에 읽는 순서"))
    parts.append(_ol(_rand_pick(steps, 5)))
    parts.append(_build_checklist("자주 나오는 함정", _rand_pick(pitfalls, 3)))
    parts.append(_build_checklist("루틴 예시", _rand_pick(weekly, 3)))
    parts.append(_p("핵심: 한 달/분기 ‘방향’만 확인하고 세부는 주간 루틴에서 보완하세요."))
    body = "\n".join(parts)
    kw = ["CPI","Core","Yield","Real rate"]
    return title, body, kw

def _build_crypto():
    title = random.choice([
        "암호화폐, 가격 말고 ‘구조’부터 읽는 법",
        "초보자를 위한 온체인 신호 읽기 ({})".format(_now_tag()),
        "거래소·지갑·브리지: 위험 줄이는 5가지 체크"
    ])
    openers = [
        "가격은 ‘결과’라면, 리스크는 ‘과정’에서 드러납니다.",
        "지표를 모으기보다 먼저 위험을 줄이는 체크리스트가 필요해요.",
        "알아야 할 건 많지만, 실제로 쓰는 건 몇 가지만 일관되게."
    ]
    checks = [
        "보관: 핫월렛/콜드월렛 분리, 2FA/BYOK(나만의 키) 우선",
        "수수료: 브리지/스왑 전 예상 수수료·슬리피지 확인",
        "체인 혼잡도: 가스 급등 시 대기/대안 경로 택하기",
        "신규 토큰: 배포/락업·베스팅 일정(언락 물량) 확인",
        "거래소: 출금 속도·수수료·보안 공지 이력"
    ]
    onchain = [
        "활성 지갑 수 증감(주간)",
        "거래소 보유량 순증/순감",
        "브리지 유입/유출(체인별)",
        "수수료 평균과 변동성"
    ]
    parts = []
    parts.append(_p(random.choice(openers)))
    parts.append(_h2("리스크 먼저 줄이기"))
    parts.append(_ul(_rand_pick(checks, 5)))
    parts.append(_h2("온체인에서 볼 것"))
    parts.append(_ul(_rand_pick(onchain, 3)))
    parts.append(_p("원칙: 과열 구간에서는 수수료·슬리피지·락업 해제 캘린더를 항상 같이 봅니다."))
    body = "\n".join(parts)
    kw = ["wallet","fees","bridge","on-chain"]
    return title, body, kw

def _build_tech():
    title = random.choice([
        "하루 한 가지 자동화로 1시간 절약하기",
        "메모·태그·검색만 정리해도 생산성 절반은 해결",
        "AI 툴은 ‘붙이는’ 게 아니라 ‘빼는’ 데서 시작"
    ])
    quickwins = [
        "이메일 → to-do 인박스 자동 라우팅",
        "회의 메모 자동 요약 + 액션 추출",
        "반복 파일명/폴더 규칙 스크립트",
        "브라우저 세션 복원 템플릿"
    ]
    rules = [
        "툴 개수보다 연결 규칙이 중요",
        "태그는 7개 이하, 검색을 메인으로",
        "주간 15분 리셋 타임 고정"
    ]
    parts = []
    parts.append(_p("도구를 줄이고 ‘한 단계’만 자동화해도 하루가 가벼워져요."))
    parts.append(_h2("빠른 승리 3가지"))
    parts.append(_ul(_rand_pick(quickwins, 3)))
    parts.append(_h2("운영 원칙"))
    parts.append(_ul(_rand_pick(rules, 3)))
    parts.append(_p("핵심: 자동화는 ‘다음 시작을 빠르게’ 만드는 쪽으로 설계합니다."))
    body = "\n".join(parts)
    kw = ["automation","workflow","notes"]
    return title, body, kw

def _build_health():
    title = random.choice([
        "하루 10분 루틴으로 몸 트기 (무장비)",
        "수면부터 바로잡는 컨디션 회복",
        "초보자 근력 루틴: 3동작만으로 시작"
    ])
    warmup = ["목/어깨 모빌리티 2분","고관절 열기 2분","호흡 1분"]
    moves = ["스쿼트 2세트","푸시업·월푸시 2세트","플랭크 2세트","버드독 2세트"]
    sleep = ["취침 1시간 전 밝은 화면 최소화","기상 시 햇빛 5분","침실 온도 18~20℃"]
    parts=[]
    parts.append(_p("운동은 ‘매일의 마찰’을 낮추면 꾸준해집니다."))
    parts.append(_h2("10분 루틴"))
    parts.append(_ul(_rand_pick(warmup,2)+_rand_pick(moves,2)))
    parts.append(_h2("수면 체크"))
    parts.append(_ul(_rand_pick(sleep,3)))
    parts.append(_p("루틴은 가볍게, 기록은 한 줄로. 내일 시작이 쉬워집니다."))
    body = "\n".join(parts)
    kw = ["mobility","sleep","beginner strength"]
    return title, body, kw

def _build_books():
    title = random.choice([
        "매일 읽고 남기는 독서 루틴",
        "하이라이트 3개만 남겨도 기억은 오래간다",
        "노트-인덱스-검색 구조 만들기"
    ])
    steps = [
        "읽기 시간 15분 슬롯 고정",
        "하이라이트 3개 제한(핵심만)",
        "한 줄 인사이트를 노트 앱 태그로",
        "주간 1회 인덱스 페이지 갱신"
    ]
    parts=[]
    parts.append(_p("독서는 ‘기록-검색’ 구조를 만들면 재사용성이 급상승합니다."))
    parts.append(_h2("운영법"))
    parts.append(_ol(_rand_pick(steps,4)))
    parts.append(_p("핵심: 많이가 아니라, 다시 찾을 수 있게."))
    body = "\n".join(parts)
    kw = ["reading","notes","index"]
    return title, body, kw

def _build_fashion():
    title = random.choice([
        "초보용 캡슐 워드로브: 7피스 스타터",
        "핏·색·소재만 맞추면 실패 확률 급감",
        "계절 전환기: 셋업/아우터 2장으로 끝내기"
    ])
    pieces = ["티셔츠(화이트/블랙)","셔츠(옥스퍼드)","슬랙스","데님","가디건/자켓","화이트 스니커즈","레더/캔버스 벨트"]
    rules = ["어깨선 맞추기","밑단 길이 통일","색은 3톤 이하","소재 대비 만들기"]
    parts=[]
    parts.append(_p("유행보다 ‘맞는 핏’이 시간을 아껴줍니다."))
    parts.append(_h2("7피스 스타터"))
    parts.append(_ul(_rand_pick(pieces,7)))
    parts.append(_h2("실패 줄이는 규칙"))
    parts.append(_ul(_rand_pick(rules,3)))
    body = "\n".join(parts)
    kw = ["capsule wardrobe","fit","colors"]
    return title, body, kw

def _build_coffee():
    title = random.choice([
        "핸드드립 스타터: 물 300g, 3분, 가늘지 않게",
        "집에서 카페처럼: 추출 변수 3개만 관리",
        "원두 신선도/분쇄도/물 온도만 잡자"
    ])
    recipe = [
        "원두 18g / 물 300g / 92~94℃",
        "30초 블루밍(40g) → 두 번에 나눠 붓기",
        "전체 2:30~3:00 내외, 너무 빠르면 분쇄 더 곱게"
    ]
    tips = ["싱글오리진은 산미, 블렌드는 밸런스로 접근","원두 개봉 후 2주 내 소모","홈 그라인더 입자 균일도 체크"]
    parts=[]
    parts.append(_p("가정 드립은 ‘가늘게/빨리’ 실수만 줄여도 급상승합니다."))
    parts.append(_h2("기본 레시피"))
    parts.append(_ol(recipe))
    parts.append(_h2("팁"))
    parts.append(_ul(_rand_pick(tips,3)))
    body = "\n".join(parts)
    kw = ["hand drip","brew ratio","freshness"]
    return title, body, kw

def _build_kbeauty():
    title = random.choice([
        "아침 루틴 최소화, 효과 최대화",
        "장벽 먼저: 수분-에센스-SPF 3스텝",
        "제품 바꾸기 전 기록부터"
    ])
    steps=["미온수 세안/약산성 클렌저","수분 토너 레이어링 2회","에센스/세럼 1종","SPF 지수 충분히"]
    pitfalls=["여드름 중 AHA/BHA 과다병행","신제품 2개 이상 동시 투입","자극 후 즉시 각질 제거"]
    parts=[]
    parts.append(_p("피부는 ‘과잉’보다 ‘일관성’에 반응합니다."))
    parts.append(_h2("AM 3스텝"))
    parts.append(_ol(_rand_pick(steps,4)))
    parts.append(_h2("주의할 점"))
    parts.append(_ul(_rand_pick(pitfalls,3)))
    body="\n".join(parts)
    kw=["SPF","barrier","hydration"]
    return title, body, kw

def _build_photo():
    title = random.choice([
        "자연광 한 방으로 사진 급상승",
        "구도는 간단하게, 결과는 깔끔하게",
        "10분 보정 워크플로"
    ])
    comp=["삼분할 구도 기본","전경-주제-배경 레이어 만들기","수평/수직 라인 정리"]
    light=["창가 측광·역광 실험","골든아워 20분 집중","노이즈보다 흔들림 억제"]
    edit=["노출/대비 먼저","화이트밸런스→색상","샤프닝/노이즈 최소화"]
    parts=[]
    parts.append(_p("촬영 전 30초만 주변 빛을 관찰하세요. 결과가 확 달라집니다."))
    parts.append(_h2("구도 체크"))
    parts.append(_ul(_rand_pick(comp,3)))
    parts.append(_h2("빛"))
    parts.append(_ul(_rand_pick(light,3)))
    parts.append(_h2("보정 10분 루틴"))
    parts.append(_ol(_rand_pick(edit,3)))
    body="\n".join(parts)
    kw=["composition","natural light","editing"]
    return title, body, kw

def _build_travel():
    title = random.choice([
        "2일 도시 루트: 많이 말고 깊게",
        "동네 하나만 정하고 걷는 여행",
        "짐은 가볍게, 경험은 풍성하게"
    ])
    day1=["현지 시장/슈퍼에서 간단한 식료품","대표 동네 1곳 집중 산책","박물관 1곳 + 카페 1곳"]
    day2=["공원/강변 산책","현지식 점심 한 곳만 제대로","선물/엽서/사진 정리"]
    pack=["상하의 2벌 + 가벼운 아우터","워킹화 1켤레","보조배터리/로밍 eSIM","카드+현금 소량"]
    parts=[]
    parts.append(_p("관광지 체크리스트보다 ‘동네의 리듬’을 느끼면 오래 남습니다."))
    parts.append(_h2("2일 루트 예시"))
    parts.append(_ul(_rand_pick(day1,3)+_rand_pick(day2,3)))
    parts.append(_h2("가벼운 짐"))
    parts.append(_ul(_rand_pick(pack,4)))
    body="\n".join(parts)
    kw=["city walk","light packing"]
    return title, body, kw

def _build_kcafes():
    title = random.choice([
        "한국의 큰 예쁜 카페 — 가볼 만한 포인트",
        "자연광/좌석/시그니처 음료 체크",
        "사진 잘 나오는 카페 고르는 법"
    ])
    points=["동선: 주문→좌석→픽업 혼잡도","자연광 시간대","콘센트/와이파이/소음","시그니처 음료/디저트"]
    photo=["창가광이 좋은 테이블","화이트/우드 톤 배경","과도한 소품 피하기","오전 10~11시 추천"]
    parts=[]
    parts.append(_p("예쁜 곳은 많은데 ‘머물기 좋은 곳’은 따로 있습니다."))
    parts.append(_h2("체크 포인트"))
    parts.append(_ul(_rand_pick(points,4)))
    parts.append(_h2("사진 팁"))
    parts.append(_ul(_rand_pick(photo,3)))
    body="\n".join(parts)
    kw=["korean cafe","signature drink","interior"]
    return title, body, kw

# --- 메인 엔트리 -------------------------------------------------------------
BUILDERS = {
    "economy": _build_economy,
    "crypto": _build_crypto,
    "tech": _build_tech,
    "health": _build_health,
    "books": _build_books,
    "fashion": _build_fashion,
    "coffee": _build_coffee,
    "koreanbeauty": _build_kbeauty,
    "photography": _build_photo,
    "travel": _build_travel,
    "kcafes": _build_kcafes,
    "self-improvement": _build_health,  # 자기계발은 건강 루틴 변형 재사용
}

def build_dynamic_body(category: str):
    cat = (category or "").lower().strip()
    fn = BUILDERS.get(cat)
    if not fn:
        raise RuntimeError(f"no dynamic builder for {cat}")
    title, body, seed_kw = fn()
    # 본문 길이 안전장치 (스팸 방지)
    # 너무 짧으면 한 단락 더 추가
    if len(re.sub(r"(?is)<[^>]+>", "", body).strip()) < 400:
        body += _p("마지막으로: 내일 다시 보아도 이해되는 구조로 남겨두세요. 기록은 길게가 아니라 ‘다시 찾기 쉽게’가 핵심입니다.")
    img_query = pick_img_query(category, title, seed_kw)
    return title, body, img_query, seed_kw