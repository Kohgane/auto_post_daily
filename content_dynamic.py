# content_dynamic.py
# 카테고리별 동적 본문 엔진 (네트워크 없이도 매번 다른 글 생성)
import os, re, json, random, time
from datetime import datetime
import requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"

# ---------------------------------------------
# 0) 유틸
# ---------------------------------------------
def _strip_html(s: str) -> str:
    if not s: return ""
    s = re.sub(r"(?is)<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def _shorten(txt: str, n: int = 400) -> str:
    txt = (txt or "").strip()
    if len(txt) <= n: return txt
    return txt[: n - 1].rstrip() + "…"

def _req(url: str, params=None, timeout=10):
    headers = {"User-Agent": UA, "Accept-Language": "ko,en;q=0.9"}
    r = requests.get(url, params=params, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r

# --- 공통 유틸 ---------------------------------------------------------------
def _p(s): return f"<p>{s}</p>"
def _h2(s): return f"<h2>{s}</h2>"
def _ul(items): return "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"
def _ol(items): return "<ol>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ol>"
def _now_tag():
    d = datetime.utcnow()
    return f"{d.year}-{d.month:02d}"

def _rand_pick(seq, k=1):
    seq = list(seq)
    random.shuffle(seq)
    return seq[:k]

# === (NEW) Google Places helpers ===========================================
def _gmaps_text_search(query: str, region: str = "kr", limit: int = 6) -> list[dict]:
    """
    Google Places Text Search: 이름으로 바로 찾기
    - https://maps.googleapis.com/maps/api/place/textsearch/json
    """
    api_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    if not api_key:
        return []
    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    try:
        r = _req(url, params={"query": query, "region": region, "key": api_key}, timeout=10)
        data = r.json()
        out = []
        for it in data.get("results", [])[:limit]:
            out.append({
                "name": it.get("name"),
                "address": it.get("formatted_address"),
                "lat": (it.get("geometry", {}).get("location", {}) or {}).get("lat"),
                "lon": (it.get("geometry", {}).get("location", {}) or {}).get("lng"),
                "rating": it.get("rating"),
                "user_ratings_total": it.get("user_ratings_total"),
                "place_id": it.get("place_id"),
                "source": "places_text"
            })
        return out
    except Exception as e:
        print("[WARN] gmaps text search failed:", e)
        return []

def _gmaps_nearby(lat: float, lon: float, keyword: str = "cafe", radius: int = 1200, limit: int = 8) -> list[dict]:
    """
    Google Places Nearby Search: 좌표 주변의 카페 찾기
    - https://maps.googleapis.com/maps/api/place/nearbysearch/json
    """
    api_key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    if not api_key or lat is None or lon is None:
        return []
    url = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
    try:
        r = _req(url, params={
            "location": f"{lat},{lon}",
            "radius": radius,
            "keyword": keyword,
            "type": "cafe",
            "key": api_key
        }, timeout=10)
        data = r.json()
        out = []
        for it in data.get("results", [])[:limit]:
            out.append({
                "name": it.get("name"),
                "address": it.get("vicinity"),
                "lat": (it.get("geometry", {}).get("location", {}) or {}).get("lat"),
                "lon": (it.get("geometry", {}).get("location", {}) or {}).get("lng"),
                "rating": it.get("rating"),
                "user_ratings_total": it.get("user_ratings_total"),
                "place_id": it.get("place_id"),
                "source": "places_nearby"
            })
        return out
    except Exception as e:
        print("[WARN] gmaps nearby failed:", e)
        return []

def _merge_cafe_sources(seed_list: list[dict], gmaps_list: list[dict]) -> list[dict]:
    """
    네이버 JSON 시드 + Google Places 결과를 병합 (이름 기반 중복 제거, 좌표/평점 보강)
    """
    def _norm(s): return re.sub(r"\s+", "", (s or "").lower())
    by_name = {}

    # 1) 시드 우선 등록
    for c in seed_list or []:
        name = c.get("name")
        if not name: continue
        by_name[_norm(name)] = {**c, "source":"naver_seed"}

    # 2) Places 보강/추가
    for g in gmaps_list or []:
        name = g.get("name")
        if not name: continue
        k = _norm(name)
        if k in by_name:
            base = by_name[k]
            # 좌표/평점 등 비어 있는 필드 보강
            if base.get("lat") is None: base["lat"] = g.get("lat")
            if base.get("lon") is None: base["lon"] = g.get("lon")
            if not base.get("address"): base["address"] = g.get("address", "")
            if g.get("rating"): base["rating"] = g.get("rating")
            if g.get("user_ratings_total"): base["user_ratings_total"] = g.get("user_ratings_total")
            if g.get("place_id"): base["place_id"] = g.get("place_id")
            base.setdefault("tags", [])
            # source tag 남기기
            if "source" not in base or base["source"] == "naver_seed":
                base["source"] = "seed+places"
        else:
            by_name[k] = g

    merged = list(by_name.values())
    # 평점/리뷰수 기준으로 살짝 정렬(있으면 위로)
    merged.sort(key=lambda x: (x.get("rating") or 0, x.get("user_ratings_total") or 0), reverse=True)
    return merged


# ---------------------------------------------
# 1) 네이버 지도 “저장한 카페” JSON 시드 로더
#    repo 루트에 kcafes.json 파일로 보관 (수동 1회 추출)
#    예시 구조:
#    [
#      {"name":"카페 어니언 안국","address":"...","lat":37.5766,"lon":126.9850,"tags":["브런치","디저트"]},
#      ...
#    ]
# ---------------------------------------------
def _load_kcafe_seed(path: str = "kcafes.json") -> list:
    if not os.path.exists(path):
        # 파일이 없어도 전체 파이프라인이 죽지 않게, 최소 샘플 2~3건
        return [
            {"name": "펠트커피 여의도점", "address": "서울 영등포구", "lat": 37.5239, "lon": 126.9270, "tags": ["스페셜티"]},
            {"name": "카페 어니언 안국", "address": "서울 종로구", "lat": 37.5766, "lon": 126.9850, "tags": ["브런치","디저트"]},
        ]
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # 방어: 문자열 잘못 들어온 경우를 리스트로 정규화 시도
        if isinstance(data, dict): data = [data]
        out = []
        for it in data:
            if isinstance(it, dict) and it.get("name"):
                out.append({
                    "name": it.get("name"),
                    "address": it.get("address", ""),
                    "lat": it.get("lat"),
                    "lon": it.get("lon"),
                    "tags": it.get("tags", []),
                })
        return out or []
    except Exception as e:
        print("[WARN] kcafes.json parse failed:", e)
        return []

# ---------------------------------------------
# 2) DuckDuckGo HTML 검색 → 상위 결과 스니펫 수집 (API 불필요)
#    - GitHub Actions 같은 제한 환경에서도 동작할 확률 높음
# ---------------------------------------------
def _ddg_search_snippets(query: str, max_results: int = 5) -> list[dict]:
    """
    DuckDuckGo HTML 결과(경량 페이지)에서 제목/링크/스니펫을 추출
    """
    url = "https://duckduckgo.com/html/"
    snippets = []
    try:
        r = _req(url, params={"q": query}, timeout=12)
        soup = BeautifulSoup(r.text, "html.parser")
        for res in soup.select("div.result__body"):
            a = res.select_one("a.result__a")
            s = res.select_one("a.result__snippet") or res.select_one("div.result__snippet")
            if not a: continue
            href = a.get("href")
            title = _strip_html(a.get_text(" ", strip=True))
            desc = _strip_html(s.get_text(" ", strip=True) if s else "")
            if href and title:
                snippets.append({"title": title, "url": href, "desc": desc})
            if len(snippets) >= max_results: break
    except Exception as e:
        print("[WARN] ddg search failed:", e)
    return snippets

def _fetch_page_excerpt(url: str, timeout: int = 10) -> str:
    """
    결과 1~2개 본문 페이지에 직접 가서 <meta>나 첫 p문단을 짧게 뽑기
    """
    try:
        r = _req(url, timeout=timeout)
        html = r.text
        # meta description
        m = re.search(r'(?is)<meta\s+name=["\']description["\']\s+content=["\']([^"\']+)', html)
        if m:
            return _shorten(_strip_html(m.group(1)), 300)
        # 첫 번째 의미있는 문단
        soup = BeautifulSoup(html, "html.parser")
        for p in soup.select("p"):
            t = _strip_html(p.get_text(" ", strip=True))
            if len(t) > 60:  # 너무 짧은 문장 제외
                return _shorten(t, 300)
    except Exception as e:
        print("[WARN] fetch excerpt failed:", e)
    return ""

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

# ---------------------------------------------
# 3) travel 자동 국가/도시 시드 (API→실패시 내부백업)
# ---------------------------------------------
_BACKUP_COUNTRY_CITIES = {
    "Japan": ["Tokyo","Osaka","Kyoto","Fukuoka","Sapporo"],
    "France": ["Paris","Lyon","Nice","Bordeaux","Marseille"],
    "USA": ["New York","Chicago","San Francisco","Austin","Seattle"],
    "Spain": ["Barcelona","Madrid","Valencia","Seville","Granada"],
    "UK": ["London","Edinburgh","Manchester","Bath","Oxford"],
    "Italy": ["Rome","Milan","Florence","Venice","Naples"],
    "Germany": ["Berlin","Munich","Hamburg","Cologne","Dresden"]
}

def _auto_country_city_seed() -> dict:
    """위키데이터 SPARQL로 랜덤 국가 1개와 그 나라 주요 도시 중 1개 선택.
       네트워크/차단 시 내부 백업으로 대체."""
    try:
        # 국가 목록
        url = "https://query.wikidata.org/sparql"
        q_country = """
        SELECT ?c ?cLabel WHERE {
          ?c wdt:P31 wd:Q6256 .
          SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
        } LIMIT 200
        """
        r = _req(url, params={"format":"json","query":q_country}, timeout=12)
        countries = [b["cLabel"]["value"] for b in r.json()["results"]["bindings"] if "cLabel" in b]
        random.shuffle(countries)
        target = None
        for cand in countries[:40]:
            # 주요 도시 10개
            q_city = f"""
            SELECT ?city ?cityLabel WHERE {{
              ?city wdt:P31/wdt:P279* wd:Q515 .
              ?city wdt:P17 ?c .
              ?c rdfs:label "{cand}"@en .
              SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
            }} LIMIT 10
            """
            rr = _req(url, params={"format":"json","query":q_city}, timeout=12)
            cities = [b["cityLabel"]["value"] for b in rr.json()["results"]["bindings"] if "cityLabel" in b]
            if cities:
                target = {"country": cand, "city": random.choice(cities)}
                break
        if not target:
            raise RuntimeError("no target from SPARQL")
        return target
    except Exception as e:
        print("[WARN] wikidata failed, fallback:", e)
        c = random.choice(list(_BACKUP_COUNTRY_CITIES))
        return {"country": c, "city": random.choice(_BACKUP_COUNTRY_CITIES[c])}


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
    # 자동 국가/도시 시드(위키데이터) → 실패 시 백업 목록
    seed = _auto_country_city_seed()
    month = datetime.utcnow().strftime("%B")
    country = seed["country"]
    city = seed["city"]

    themes = random.choice([
        ["현지 시장", "카페 문화", "도보 루트"],
        ["공원/강변 산책", "미술관 1곳", "야경 포인트"],
        ["로컬 푸드", "포토 스폿", "대중교통 패스"]
    ])

    q = f"{city} {month} travel tips"
    results = _ddg_search_snippets(q, max_results=5)
    excerpts = []
    for it in results[:2]:
        ex = _fetch_page_excerpt(it["url"])
        if ex:
            excerpts.append({"title": it["title"], "url": it["url"], "ex": ex})

    parts = []
    title = f"{month} {city} — 2일 루트와 핵심 팁"
    parts.append(_p(f"<b>{city}</b>({country})를 {month}에 여행할 때, 과한 욕심보다 ‘집중 루트’가 효율적입니다."))
    parts.append(_h2("핵심 테마"))
    parts.append(_ul(themes))
    if results:
        parts.append(_h2("추천 자료"))
        parts.append("<ul>" + "".join(
            [f'<li><a href="{it["url"]}" target="_blank">{it["title"]}</a> — {_shorten(it["desc"],120)}</li>'
             for it in results[:3]]) + "</ul>"
        )
    if excerpts:
        parts.append(_h2("현장감 있는 한 문단"))
        for ex in excerpts:
            parts.append(
                f'<blockquote>{ex["ex"]}<br>'
                f'<a href="{ex["url"]}" target="_blank" style="font-size:0.9em;color:#666">출처: {ex["title"]}</a>'
                f'</blockquote>'
            )
    parts.append(_h2("2일 루트 예시"))
    parts.append(_ul([
        "Day1: 대표 동네 1곳 집중 산책 + 박물관 1곳 + 카페 1곳",
        "Day2: 공원/강변 산책 + 로컬 식당 1곳 제대로 + 야경 포인트"
    ]))
    parts.append(_h2("가볍게 챙길 것"))
    parts.append(_ul(["상하의 2벌 + 가벼운 아우터","워킹화 1켤레","보조배터리/로밍 eSIM","카드+현금 소량"]))

    body = "\n".join(parts)
    kw = [city, country, "city walk", "itinerary"]
    return title, body, kw

def _build_kcafes():
    # 1) 네이버 JSON 시드 로드
    seeds = _load_kcafe_seed()
    if not seeds:
        # 최소 예비 2건
        seeds = [
            {"name": "펠트커피 여의도점", "address": "서울 영등포구", "lat": 37.5239, "lon": 126.9270, "tags": ["스페셜티"]},
            {"name": "카페 어니언 안국", "address": "서울 종로구", "lat": 37.5766, "lon": 126.9850, "tags": ["브런치","디저트"]},
        ]

    # 2) 랜덤 시드 1곳 선택
    seed = random.choice(seeds)
    s_name = seed.get("name", "")
    s_addr = seed.get("address", "")
    s_lat, s_lon = seed.get("lat"), seed.get("lon")

    # 3) Google Places 검색(선택) — 이름 기반 + 좌표 주변 병행
    g_text = _gmaps_text_search(s_name) if s_name else []
    g_near = _gmaps_nearby(s_lat, s_lon, keyword="카페") if (s_lat and s_lon) else []

    # 4) 병합(중복 제거 + 정보 보강)
    merged = _merge_cafe_sources([seed], g_text + g_near)

    # 5) 최종 후보 중 1곳 픽
    cafe = merged[0] if merged else seed
    name = cafe.get("name") or s_name or "카페"
    addr = cafe.get("address") or s_addr
    lat  = cafe.get("lat") if cafe.get("lat") is not None else s_lat
    lon  = cafe.get("lon") if cafe.get("lon") is not None else s_lon
    tags = cafe.get("tags") or seed.get("tags") or []
    rating = cafe.get("rating")
    reviews = cafe.get("user_ratings_total")

    # 6) DDG 스니펫 수집(후기/메뉴/인테리어 중 랜덤)
    q = random.choice([f"{name} 후기", f"{name} 리뷰", f"{name} 메뉴", f"{name} 인테리어"])
    results = _ddg_search_snippets(q, max_results=5)
    excerpts = []
    for it in results[:2]:
        ex = _fetch_page_excerpt(it["url"], timeout=8)
        if ex: excerpts.append({"title": it["title"], "url": it["url"], "ex": ex})

    # 7) 지도 링크
    naver_map = gmap = ""
    if lat is not None and lon is not None:
        naver_map = f"https://map.naver.com/v5/?c={lon},{lat},16,0,0,0,dh"
        gmap = f"https://www.google.com/maps?q={lat},{lon}"

    # 8) 정보형 본문 조립 (네이버+플레이스 혼합표기)
    parts = []
    title = f"{name} — 방문 전 핵심만 보기 ({datetime.utcnow().year})"

    parts.append(_p(f"<b>{name}</b> 소개예요. 방문 판단에 필요한 핵심만 모았습니다."))
    parts.append(_h2("기본 정보"))
    info = []
    if addr: info.append(f"주소: {addr}")
    if tags: info.append("태그: " + ", ".join(tags))
    if rating: info.append(f"평점(Places): {rating}")
    if reviews: info.append(f"리뷰 수(Places): {reviews}")
    if naver_map: info.append(f'네이버 지도: <a href="{naver_map}" target="_blank" rel="noopener">열기</a>')
    if gmap: info.append(f'Google 지도: <a href="{gmap}" target="_blank" rel="noopener">열기</a>')
    parts.append(_ul(info))

    if results:
        parts.append(_h2("방문 전 참고할 후기"))
        parts.append("<ul>" + "".join(
            [f'<li><a href="{it["url"]}" target="_blank" rel="noopener">{it["title"]}</a> — {_shorten(it.get("desc") or "",160)}</li>'
             for it in results[:3]]) + "</ul>"
        )

    if excerpts:
        parts.append(_h2("현장감 있는 한 문단"))
        for ex in excerpts:
            parts.append(
                f'<blockquote style="border-left:4px solid #eee;padding-left:10px;margin:10px 0;">'
                f'{_strip_html(ex["ex"])}<br>'
                f'<a href="{ex["url"]}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {ex["title"]}</a>'
                f"</blockquote>"
            )

    parts.append(_h2("간단 방문 팁"))
    parts.append(_ul(["피크 시간대 대기 여부 확인","시그니처 음료 먼저","자연광 시간대 체크"]))

    body = "\n".join(parts)
    kw = ["korean cafe","signature drink","interior", name]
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

# 4) 본문 조립: kcafes
#    - 네이버 JSON(seed)에서 1곳 선택
#    - DuckDuckGo로 스니펫/후기 2~3개 섞기
#    - 네이버 지도/구글 지도 링크 자동
# ---------------------------------------------
def _render_kcafe_article(cafe: dict) -> tuple[str, str]:
    name = cafe.get("name") or "카페"
    addr = cafe.get("address") or ""
    lat  = cafe.get("lat"); lon = cafe.get("lon")
    tags = cafe.get("tags") or []

    # 검색어 다양화 (랜덤)
    q_variants = [
        f"{name} 후기",
        f"{name} 리뷰",
        f"{name} 메뉴",
        f"{name} 인테리어",
        f"{name} 브루잉",
        f"{name} 디저트",
    ]
    query = random.choice(q_variants)
    results = _ddg_search_snippets(query, max_results=5)

    # 상위 1~2개 페이지에서 짧은 본문 문단 캡처
    excerpts = []
    for it in results[:2]:
        ex = _fetch_page_excerpt(it["url"], timeout=8)
        if ex:
            excerpts.append({"title": it["title"], "url": it["url"], "ex": ex})

    # 지도 링크
    naver_map = ""
    gmap = ""
    if lat is not None and lon is not None:
        # 네이버 지도는 경도,위도 순
        naver_map = f"https://map.naver.com/v5/?c={lon},{lat},16,0,0,0,dh"
        gmap = f"https://www.google.com/maps?q={lat},{lon}"

    # 본문 조립 (깔끔한 정보형)
    parts = []
    parts.append(f"<p><b>{name}</b> 소개예요. 아래 정보만 보고도 방문을 판단할 수 있게 핵심만 묶었습니다.</p>")
    parts.append("<h2>기본 정보</h2>")
    info = []
    if addr: info.append(f"주소: {addr}")
    if tags: info.append("태그: " + ", ".join(tags))
    if naver_map: info.append(f'네이버 지도: <a href="{naver_map}" target="_blank" rel="noopener">열기</a>')
    if gmap: info.append(f'Google 지도: <a href="{gmap}" target="_blank" rel="noopener">열기</a>')
    if info:
        parts.append("<ul>" + "".join([f"<li>{x}</li>" for x in info]) + "</ul>")

    # 외부 후기 스니펫
    if results:
        parts.append("<h2>방문 전 참고할 후기</h2>")
        lis = []
        for it in results[:3]:
            desc = _shorten(it.get("desc") or "", 160)
            if desc:
                lis.append(f'<li><a href="{it["url"]}" target="_blank" rel="noopener">{it["title"]}</a> — {desc}</li>')
            else:
                lis.append(f'<li><a href="{it["url"]}" target="_blank" rel="noopener">{it["title"]}</a></li>')
        parts.append("<ul>" + "".join(lis) + "</ul>")

    # 페이지에서 뽑은 짧은 본문 문단(실제 컨텐츠)
    if excerpts:
        parts.append("<h2>현장감 있는 한 문단</h2>")
        for ex in excerpts:
            parts.append(
                f'<blockquote style="border-left:4px solid #eee;padding-left:10px;margin:10px 0;">'
                f'{_strip_html(ex["ex"])}<br>'
                f'<a href="{ex["url"]}" target="_blank" rel="noopener" style="font-size:0.9em;color:#666">출처: {ex["title"]}</a>'
                f"</blockquote>"
            )

    # 마무리: 방문 팁
    parts.append("<h2>간단 방문 팁</h2>")
    parts.append(
        "<ul>"
        "<li>테이크아웃/피크 시간대(점심·저녁) 대기 여부 확인</li>"
        "<li>대표 메뉴(시그니처 음료) 먼저 시도 후 취향 확장</li>"
        "<li>사진이 목적이라면 자연광 시간 체크</li>"
        "</ul>"
    )
    body = "\n".join(parts)

    # 제목
    title = f"{name} — 방문 전 핵심만 보기 ({datetime.utcnow().year})"
    return title, body

# ---------------------------------------------
# 6) 여행 카테고리 (국가/월별)
# ---------------------------------------------
def _load_travel_seed(path: str = "travel_seed.json") -> list:
    import json, os
    if not os.path.exists(path):
        return [
            {"country": "일본", "city": "도쿄", "themes": ["거리 음식", "도쿄타워"]},
            {"country": "프랑스", "city": "파리", "themes": ["루브르", "세느강"]},
        ]
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def _render_travel_article(seed: dict) -> tuple[str, str, str]:
    now = datetime.utcnow()
    month = now.strftime("%B")  # ex: October
    country, city = seed["country"], seed["city"]
    themes = seed.get("themes", [])

    # 검색 키워드 다양화
    q = f"{city} {month} travel tips"
    results = _ddg_search_snippets(q, max_results=5)

    excerpts = []
    for it in results[:2]:
        ex = _fetch_page_excerpt(it["url"])
        if ex:
            excerpts.append({"title": it["title"], "url": it["url"], "ex": ex})

    title = f"{month} {city} 여행 — 놓치지 말아야 할 포인트"
    body_parts = []
    body_parts.append(f"<p><b>{city}</b> ({country})를 {month}에 여행할 때 참고할 만한 핵심 팁을 모았습니다.</p>")

    if themes:
        body_parts.append("<h2>핵심 테마</h2>")
        body_parts.append("<ul>" + "".join([f"<li>{t}</li>" for t in themes]) + "</ul>")

    if results:
        body_parts.append("<h2>추천 자료</h2>")
        body_parts.append("<ul>" + "".join(
            [f'<li><a href="{it["url"]}" target="_blank">{it["title"]}</a> — {_shorten(it["desc"],120)}</li>'
             for it in results[:3]]) + "</ul>"
        )

    if excerpts:
        body_parts.append("<h2>실제 후기 한 문단</h2>")
        for ex in excerpts:
            body_parts.append(
                f'<blockquote>{ex["ex"]}<br>'
                f'<a href="{ex["url"]}" target="_blank" style="font-size:0.9em;color:#666">출처: {ex["title"]}</a>'
                f'</blockquote>'
            )

    body_parts.append("<h2>여행 팁</h2><ul>"
                      "<li>현지 SIM/교통카드 미리 준비</li>"
                      "<li>대표 음식은 낮 시간대 도전</li>"
                      "<li>야경은 치안 안전한 구역 우선</li>"
                      "</ul>")

    body = "\n".join(body_parts)
    img_q = f"{city} {country} travel photography {month}"
    return title, body, img_q

# ====== NEW: bilingual builder (EN + KO) ======
def _ensure_len(s, min_chars=700):
    import re
    plain = re.sub(r"(?is)<[^>]+>", "", s or "").strip()
    if len(plain) >= min_chars:
        return s
    # 짧으면 마무리 단락 자동 보강
    addon = (
        "<p>In practice, keep the flow simple: skim, capture three highlights, "
        "and revisit weekly. That’s how the habit compounds without friction.</p>"
    )
    return s + addon

def _en_h2(s): return f"<h2>{s}</h2>"
def _en_p(s):  return f"<p>{s}</p>"
def _en_ul(items): return "<ul>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ul>"
def _en_ol(items): return "<ol>" + "".join(f"<li>{i}</li>" for i in items if i) + "</ol>"

def _build_economy_en():
    title = random.choice([
        "How to Read Inflation & Rates, the Simple Way ({})".format(_now_tag()),
        "A Clean Playbook for Inflation Headlines",
        "Rates & Prices: Practical Reading Order"
    ])
    lead  = "Skip the noise. Follow a fixed order and you’ll see direction, not just numbers."
    steps = [
        "Headline CPI (YoY): direction only, not the micro-noise",
        "Core CPI: sticky parts excluding energy/food",
        "Shelter & services split: rent, wages sensitivity",
        "2y–10y spread: rough, but useful context",
        "Real rate (nominal – expected inflation): tightening or easing bias"
    ]
    pitfalls = ["One-month overfitting", "Ignoring base effects", "Pre-FOMC hot takes"]
    routine  = ["10-min weekly snapshot of CPI deltas", "Record 2y–10y spread", "Update a rough real-rate note"]

    body = []
    body.append(_en_p(lead))
    body.append(_en_h2("Reading Order"))
    body.append(_en_ol(steps))
    body.append(_en_h2("Pitfalls"))
    body.append(_en_ul(pitfalls))
    body.append(_en_h2("Light Weekly Routine"))
    body.append(_en_ul(routine))
    body.append(_en_p("Direction over precision. Add detail only when the trend turns."))
    return title, "\n".join(body), ["CPI","core","yield-curve","real-rate"]

def _build_crypto_en():
    title = random.choice([
        "On-Chain First: A Beginner’s Risk Checklist ({})".format(_now_tag()),
        "Crypto Without the Noise: What to Actually Watch",
        "Wallets, Bridges, Exchanges — Cut Risk First"
    ])
    opener = "Price is the outcome; risk lives in the process. Keep your checklist short and consistent."
    checks  = [
        "Custody split: hot vs. cold wallet, 2FA required",
        "Fees & slippage: check before swap/bridge",
        "Chain congestion: when gas spikes, pause",
        "New tokens: unlock/vesting calendar matters",
        "Exchanges: withdrawal latency & notices"
    ]
    onchain = ["Active wallet count (weekly)", "Exchange reserves net change", "Bridge in/out", "Average fees volatility"]
    body = []
    body.append(_en_p(opener))
    body.append(_en_h2("Cut Risk First"))
    body.append(_en_ul(checks))
    body.append(_en_h2("On-Chain Signals"))
    body.append(_en_ul(onchain))
    body.append(_en_p("In heated markets, fees/slippage/unlocks are not optional checks."))
    return title, "\n".join(body), ["wallet","bridge","fees","on-chain"]

def _build_tech_en():
    title = random.choice([
        "Save an Hour with One Tiny Automation",
        "Search > Tags > Folders: Keep It Simple",
        "Remove Tools Before Adding AI"
    ])
    body = []
    body.append(_en_p("One step of automation beats five new tools. Keep it boring, keep it fast."))
    body.append(_en_h2("Quick Wins"))
    body.append(_en_ul([
        "Inbox → action inbox auto-routing",
        "Meeting notes → summary + action items",
        "Batch file renaming script with a rule"
    ]))
    body.append(_en_h2("Operating Rules"))
    body.append(_en_ul(["Fewer tools, clearer rules", "≤7 tags; rely on search", "15-min weekly reset"]))
    body.append(_en_p("Design for the next start to be fast. That’s the whole game."))
    return title, "\n".join(body), ["automation","workflow","notes"]

def _build_health_en():
    title = random.choice([
        "10-Minute No-Gear Routine",
        "Fix Sleep First, Performance Follows",
        "Beginner Strength in 3 Moves"
    ])
    body = []
    body.append(_en_p("Lower friction and you’ll finally stay consistent."))
    body.append(_en_h2("10-Minute Plan"))
    body.append(_en_ul(["Neck/shoulder mobility (2m)","Hip openers (2m)","Breathing (1m)","2× squat / push / plank"]))
    body.append(_en_h2("Sleep Basics"))
    body.append(_en_ul(["No bright screens 1h before bed","5-minute sunlight in the morning","Bedroom at ~19°C"]))
    body.append(_en_p("Keep notes short. Consistency compounds."))
    return title, "\n".join(body), ["mobility","sleep","beginner strength"]

def _build_books_en():
    title = random.choice([
        "Reading Workflow You’ll Reuse",
        "Three Highlights, One Index, Done",
        "Read → Capture → Find Again"
    ])
    body = []
    body.append(_en_p("Retention is a search problem. Build your index as you read."))
    body.append(_en_h2("Simple Flow"))
    body.append(_en_ol(["Read 15 minutes","Capture 3 highlights","One-line note with a tag","Weekly index refresh"]))
    body.append(_en_p("Less is more — if you can find it again."))
    return title, "\n".join(body), ["reading","index","notes"]

def _build_fashion_en():
    title = random.choice([
        "Capsule Wardrobe: 7-Piece Starter",
        "Fit, Color, Fabric — Cut the Misses",
        "Two Jackets Fix the Mid-Season"
    ])
    body = []
    body.append(_en_p("Trends fade. Fit saves time."))
    body.append(_en_h2("7-Piece Starter"))
    body.append(_en_ul(["2 tees","Oxford shirt","Trousers","Denim","Cardigan/Jacket","White sneakers","Leather/canvas belt"]))
    body.append(_en_h2("Rules"))
    body.append(_en_ul(["Shoulder line first","Hem lengths aligned","≤3 tones","Contrast fabrics"]))
    return title, "\n".join(body), ["capsule","fit","color"]

def _build_coffee_en():
    title = random.choice([
        "Home Pour-Over: 18g / 300g / ~3:00",
        "Cafe-Level at Home: Control 3 Variables",
        "Freshness, Grind, Water Temp — That’s It"
    ])
    body = []
    body.append(_en_p("Avoid the ‘too fine / too fast’ trap and you’re halfway there."))
    body.append(_en_h2("Baseline Recipe"))
    body.append(_en_ol(["18g beans / 300g water / 92–94°C","30s bloom (40g), then two pours","2:30–3:00 total, adjust grind"]))
    body.append(_en_h2("Tips"))
    body.append(_en_ul(["Singles = acidity, blends = balance","Finish beans within 2 weeks","Check grinder consistency"]))
    return title, "\n".join(body), ["pour-over","brew ratio","freshness"]

def _build_kbeauty_en():
    title = random.choice([
        "AM Minimal Routine: Hydrate First, Always SPF",
        "Barrier First: 3-Step Morning",
        "Record Before You Rotate Products"
    ])
    body = []
    body.append(_en_p("Skin responds to consistency more than novelty."))
    body.append(_en_h2("AM 3-Step"))
    body.append(_en_ol(["Gentle cleanse","Hydrating toner ×2","Essence/serum","SPF coverage"]))
    body.append(_en_h2("Avoid"))
    body.append(_en_ul(["Overusing acids when irritated","Adding multiple new items at once","Scrubbing right after irritation"]))
    return title, "\n".join(body), ["SPF","barrier","hydration"]

def _build_photo_en():
    title = random.choice([
        "Natural Light First, Composition Second",
        "Simple Framing, Clean Results",
        "10-Min Editing Workflow"
    ])
    body = []
    body.append(_en_p("Spend 30 seconds reading the light. Your images will jump."))
    body.append(_en_h2("Composition"))
    body.append(_en_ul(["Rule of thirds","Foreground–subject–background layers","Clean horizontal/vertical lines"]))
    body.append(_en_h2("Light"))
    body.append(_en_ul(["Side/back light by windows","20 minutes of golden hour","Stability over high ISO"]))
    body.append(_en_h2("Editing (10m)"))
    body.append(_en_ol(["Exposure/contrast first","WB → color","Sharpen lightly"]))
    return title, "\n".join(body), ["composition","natural light","editing"]

def _build_travel_en():
    title = random.choice([
        "Two-Day City Template You Can Reuse Anywhere",
        "Pick One Neighborhood and Walk Deep",
        "Light Pack, Rich Experience"
    ])
    body = []
    body.append(_en_p("Less checklist, more neighborhood rhythm — that’s what lasts."))
    body.append(_en_h2("2-Day Skeleton"))
    body.append(_en_ul([
        "Day 1: market/grocer; one core neighborhood; one museum + one cafe",
        "Day 2: riverside/park walk; one proper local lunch; gifts/photos/notes"
    ]))
    body.append(_en_h2("Carry-On Pack"))
    body.append(_en_ul(["2 outfits + light outer","One pair of walking shoes","Power bank/eSIM","Card + small cash"]))
    return title, "\n".join(body), ["city walk","carry-on","local food"]

def _build_kcafes_en():
    title = random.choice([
        "Korean ‘Big & Pretty’ Cafes — What to Check",
        "Natural Light, Seating, Signature Drinks",
        "How to Pick a Photo-Friendly Cafe"
    ])
    body = []
    body.append(_en_p("Pretty is easy; staying comfortable takes a checklist."))
    body.append(_en_h2("Checkpoints"))
    body.append(_en_ul(["Order→seat→pickup flow","Best natural-light window hours","Power/Wi-Fi/noise","Signature drinks/desserts"]))
    body.append(_en_h2("Photo Tips"))
    body.append(_en_ul(["Window-side tables","White/wood tones","Avoid clutter props","10–11am light"]))
    return title, "\n".join(body), ["korean cafe","signature","interior"]

EN_BUILDERS = {
    "economy": _build_economy_en,
    "crypto": _build_crypto_en,
    "tech": _build_tech_en,
    "health": _build_health_en,
    "books": _build_books_en,
    "fashion": _build_fashion_en,
    "coffee": _build_coffee_en,
    "koreanbeauty": _build_kbeauty_en,
    "photography": _build_photo_en,
    "travel": _build_travel_en,
    "kcafes": _build_kcafes_en,
    "self-improvement": _build_health_en,
}

def build_dynamic_pair(category: str):
    """
    EN/KO 본문을 각각 따로 만들어 반환.
    반환: (title_en, body_en, title_ko, body_ko, img_query, seed_kw)
    """
    cat = (category or "").lower().strip()

    # KO 쪽: 기존 한글 빌더 재사용
    ko_fn = BUILDERS.get(cat)
    if not ko_fn:
        raise RuntimeError(f"no KO builder for {cat}")
    ko_title, ko_body, seed_kw = ko_fn()

    # EN 쪽: 새 영문 빌더 사용
    en_fn = EN_BUILDERS.get(cat)
    if not en_fn:
        # 영문 빌더가 없다면, KO 골격을 영어 요약으로 대체(안전가드)
        en_title = f"{cat.title()} — A Simple Guide"
        en_body  = _en_p("Category summary is not available yet. Here’s a compact guide you can reuse.")
        dyn_imgq = pick_img_query(category, en_title, seed_kw)
        return en_title, _ensure_len(en_body), ko_title, ko_body, dyn_imgq, seed_kw

    en_title, en_body, en_kw = en_fn()
    # 키워드 합치되 중복 제거
    kw = list({*(seed_kw or []), *(en_kw or [])})
    dyn_imgq = pick_img_query(category, en_title, kw)

    # 길이 보강(EN/KO 각각 700자 이상 목표)
    en_body = _ensure_len(en_body, 700)
    ko_body = _ensure_len(ko_body, 700)

    return en_title, en_body, ko_title, ko_body, dyn_imgq, kw
# ====== /NEW ======

# ====== Affiliate & Length/Korean Boosters (drop-in) ======
import os, re, html, random
from urllib.parse import quote_plus

# --- (1) 카테고리별 추천 후보 (필요시 자유롭게 교체/추가) ---
AFFILIATE_CATALOG = {
    "photography": [
        {"title": "Fujifilm X100VI", "keyword": "Fujifilm X100VI", "img": "https://images.unsplash.com/photo-1519183071298-a2962be96f83?q=80&w=800"},
        {"title": "Sony A7C II", "keyword": "Sony A7C II", "img": "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?q=80&w=800"},
        {"title": "Sigma 35mm F1.4 Art", "keyword": "Sigma 35mm 35 1.4 Art"},
        {"title": "Sandisk Extreme Pro SD 128GB", "keyword": "Sandisk Extreme Pro SD 128GB"},
        {"title": "Peak Design Sling 6L", "keyword": "Peak Design Sling 6L"},
    ],
    "coffee": [
        {"title": "Hario V60 Dripper Set", "keyword": "Hario V60"},
        {"title": "Timemore Hand Grinder", "keyword": "Timemore hand grinder"},
        {"title": "Gooseneck Kettle 600ml", "keyword": "gooseneck kettle 600ml"},
    ],
    "fashion": [
        {"title": "COS Linen Shirt", "keyword": "COS linen shirt"},
        {"title": "Converse Chuck 70 High", "keyword": "Converse Chuck 70"},
        {"title": "Uniqlo U Setup Jacket", "keyword": "Uniqlo U jacket"},
    ],
    "health": [
        {"title": "TPE Yoga Mat 6mm", "keyword": "TPE yoga mat 6mm"},
        {"title": "Foam Roller Set", "keyword": "foam roller set"},
        {"title": "Focus Timer", "keyword": "pomodoro timer"},
    ],
    "books": [
        {"title": "Atomic Habits", "keyword": "Atomic Habits book", "asin": "0735211299"},
        {"title": "Deep Work", "keyword": "Deep Work", "asin": "1455586692"},
        {"title": "에센셜리즘", "keyword": "에센셜리즘"},
    ],
    "koreanbeauty": [
        {"title": "라운드랩 자작나무 수분크림", "keyword": "라운드랩 자작나무 수분크림"},
        {"title": "닥터지 레드 블레미쉬 크림", "keyword": "닥터지 레드 블레미쉬"},
        {"title": "토리든 다이브인 세럼", "keyword": "토리든 다이브인 세럼"},
    ],
    "tech": [
        {"title": "Logitech MX Keys", "keyword": "Logitech MX Keys"},
        {"title": "Anker Nano 65W", "keyword": "Anker Nano 65W"},
        {"title": "Apple Magic Trackpad 2", "keyword": "Apple Magic Trackpad 2"},
    ],
    "crypto": [
        {"title": "Ledger Nano X", "keyword": "Ledger Nano X", "asin": "B07KGVB6D6"},
        {"title": "Trezor Safe 3", "keyword": "Trezor Safe 3"},
    ],
    "economy": [
        {"title": "WSJ Digital 구독권", "keyword": "WSJ subscription"},
        {"title": "FT Digital 구독권", "keyword": "Financial Times subscription"},
    ],
    "kcafes": [
        {"title": "하리오 서버 360ml", "keyword": "하리오 서버 360"},
        {"title": "라탄 트레이", "keyword": "라탄 트레이"},
    ],
    "travel": [
        {"title": "Samsonite 25\" Suitcase", "keyword": "Samsonite 25 inch suitcase"},
        {"title": "Anker PowerCore", "keyword": "Anker PowerCore"},
        {"title": "무인양품 여권 케이스", "keyword": "무지 여권 케이스"},
    ],
    "self-improvement": [
        {"title": "Moleskine 노트", "keyword": "Moleskine ruled"},
        {"title": "데일리 플래너", "keyword": "daily planner"},
    ],
    "music": [
        {"title": "SONY WH-1000XM5", "keyword": "Sony WH-1000XM5"},
        {"title": "Audio-Technica AT-LP60X", "keyword": "Audio-Technica AT-LP60X"},
    ],
    "movies": [
        {"title": "Criterion Blu-ray", "keyword": "Criterion Collection Blu-ray"},
        {"title": "BOSE Soundbar", "keyword": "Bose soundbar"},
    ],
}

# --- (2) 링크 생성: 태그 없어도 Amazon은 항상 생성 ---
def _amazon_link(item: dict) -> str | None:
    tag = os.getenv("AMAZON_ASSOCIATE_TAG", "").strip()
    market = os.getenv("AMAZON_MARKET", "amazon.com").strip() or "amazon.com"
    base = f"https://{market}"
    if item.get("asin"):
        url = f"{base}/dp/{item['asin']}"
        if tag:
            url += f"?tag={quote_plus(tag)}"
        return url
    q = item.get("keyword") or item.get("title")
    if not q:
        return None
    url = f"{base}/s?k={quote_plus(q)}"
    if tag:
        url += f"&tag={quote_plus(tag)}"
    return url

def _coupang_link(item: dict) -> str | None:
    q = item.get("keyword") or item.get("title")
    if not q:
        return None
    partner = os.getenv("COUPANG_PARTNER_ID", "").strip()
    campaign = os.getenv("COUPANG_CAMPAIGN_ID", "").strip()
    prefix = os.getenv("COUPANG_DEEPLINK_PREFIX", "").strip()
    if prefix:
        sub = f"&subid={quote_plus(campaign)}" if campaign else ""
        return f"{prefix}?q={quote_plus(q)}{sub}"
    return f"https://www.coupang.com/np/search?q={quote_plus(q)}"

def _wrap_aff_anchor(title: str, url: str, brand: str) -> str:
    t = html.escape(title)
    u = html.escape(url)
    lab = "Amazon" if brand.lower().startswith("am") else "Coupang"
    return f'<a href="{u}" target="_blank" rel="sponsored noopener">{t if brand=="Amazon" else lab} ↗</a>'

# --- (3) 카드 렌더링: 이미지/타이틀 모두 Amazon 우선 링크, Coupang은 보조 버튼 ---
def _affiliate_cards_html(category: str, items: list[dict]) -> str:
    nodes = []
    has_img = any(it.get("img") for it in items)
    if has_img:
        nodes.append('<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px;">')
        for it in items[:6]:
            amz = _amazon_link(it)
            cpg = _coupang_link(it)
            title = it.get("title") or it.get("keyword") or "상품"
            img = it.get("img")
            card = '<div style="border:1px solid #eee;border-radius:12px;overflow:hidden;background:#fff">'
            # 이미지 전체를 Amazon 링크로 (없으면 Coupang, 그것도 없으면 div)
            if img and (amz or cpg):
                primary = amz or cpg
                card += f'<a href="{html.escape(primary)}" target="_blank" rel="sponsored noopener" style="display:block;aspect-ratio:4/3;background:#fafafa;overflow:hidden">'
                card += f'<img src="{html.escape(img)}" alt="{html.escape(title)}" style="width:100%;height:100%;object-fit:cover" />'
                card += '</a>'
            else:
                card += f'<div style="aspect-ratio:4/3;background:#fafafa;display:flex;align-items:center;justify-content:center;color:#999">{html.escape(title)}</div>'
            # 텍스트/버튼
            card += '<div style="padding:10px">'
            if amz:
                card += f'<div style="margin-bottom:6px">{_wrap_aff_anchor(title, amz, "Amazon")}</div>'
            else:
                card += f'<div style="margin-bottom:6px">{html.escape(title)}</div>'
            if cpg:
                card += f'<div style="font-size:.9em;opacity:.95">{_wrap_aff_anchor("쿠팡에서 보기", cpg, "Coupang")}</div>'
            card += '</div></div>'
            nodes.append(card)
        nodes.append('</div>')
    else:
        lis = []
        for it in items[:6]:
            amz = _amazon_link(it)
            cpg = _coupang_link(it)
            title = it.get("title") or it.get("keyword") or "상품"
            line = []
            if amz:
                line.append(_wrap_aff_anchor(title, amz, "Amazon"))
            else:
                line.append(html.escape(title))
            if cpg:
                line.append(_wrap_aff_anchor("쿠팡", cpg, "Coupang"))
            lis.append("<li>" + " · ".join(line) + "</li>")
        nodes.append("<ul>" + "".join(lis) + "</ul>")
    nodes.append('<p style="opacity:.7;font-size:.9em;margin-top:8px">일부 링크는 제휴 링크일 수 있으며, 구매 시 소정의 커미션을 받을 수 있습니다.</p>')
    return "\n".join(nodes)

def _append_recommendations(category: str, body: str) -> str:
    items = AFFILIATE_CATALOG.get((category or "").lower().strip()) or []
    if not items: 
        return body
    section = "<h2>관련 추천 상품</h2>\n" + _affiliate_cards_html(category, items)
    return body + "\n" + section

# --- (4) 길이/한국어 보강 유틸 ---
def _count_hangul(s: str) -> int:
    return len(re.findall(r"[가-힣]", s or ""))

def _ensure_min_length(category: str, title: str, body: str, min_chars: int = 900) -> str:
    plain = re.sub(r"(?is)<[^>]+>", "", body or "").strip()
    if len(plain) >= min_chars:
        return body
    # DDG 스니펫 2~4개 추가 + 카테고리별 질문/체크리스트
    q = f"{title} {category} tips guide review"
    extra = _ddg_search_snippets(q, max_results=6)
    blocks = []
    if extra:
        blocks.append("<h2>참고할 만한 자료</h2><ul>")
        for it in extra[:4]:
            desc = _shorten(it.get("desc") or "", 160)
            if desc:
                blocks.append(f'<li><a href="{it["url"]}" target="_blank" rel="noopener">{html.escape(it["title"])}</a> — {html.escape(desc)}</li>')
            else:
                blocks.append(f'<li><a href="{it["url"]}" target="_blank" rel="noopener">{html.escape(it["title"])}</a></li>')
        blocks.append("</ul>")
        # 상위 1~2곳 본문 한 단락 인용
        picks = []
        for r in extra[:2]:
            ex = _fetch_page_excerpt(r["url"])
            if ex:
                picks.append((r["title"], r["url"], ex))
        if picks:
            blocks.append("<h2>핵심 문단 한 줄 인용</h2>")
            for t,u,ex in picks:
                blocks.append(f'<blockquote style="border-left:4px solid #eee;padding-left:10px">{html.escape(ex)}<br><a href="{u}" target="_blank" rel="noopener" style="font-size:.9em;color:#666">출처: {html.escape(t)}</a></blockquote>')
    # 카테고리 공통 보강
    blocks.append("<h2>자주 묻는 질문(FAQ)</h2><ul>")
    blocks.append("<li>초보는 무엇부터 보면 좋을까요? — 핵심 지표/체크리스트 2~3개부터 시작하세요.</li>")
    blocks.append("<li>장비/제품은 필수인가요? — 먼저 루틴을 만들고 병목이 보이면 장비를 추가합니다.</li>")
    blocks.append("<li>얼마나 자주 점검하나요? — 주간 10~15분으로 ‘방향’만 확인하면 충분합니다.</li>")
    blocks.append("</ul>")
    return body + "\n" + "\n".join(blocks)

def _ensure_korean_presence(category: str, body: str) -> str:
    # 한글 문자가 너무 적으면, 카테고리별 한국어 보강 섹션 주입
    if _count_hangul(body) >= 60:
        return body
    presets = {
        "economy": [
            "이 글은 금리·물가를 ‘순서대로’ 읽는 실전 가이드입니다.",
            "헤드라인/근원/스프레드/실질금리 4축으로 흐름만 파악하면 충분합니다.",
            "월간 방향 + 주간 체크리스트 조합을 추천합니다."
        ],
        "crypto": [
            "가격보다 리스크 관리가 먼저입니다.",
            "보관/수수료/혼잡도/락업 캘린더를 루틴화하면 변동성에 흔들리지 않습니다.",
        ],
        "tech": [
            "툴 개수를 늘리기보다 연결 규칙을 줄이면 생산성이 올라갑니다.",
            "하루 한 가지 자동화부터 시작하세요."
        ],
        "coffee": ["가정 드립은 ‘너무 가늘게/빨리’ 실수만 줄여도 절반은 해결됩니다."],
        "photography": ["자연광 관찰 → 구도 정리 → 간단 보정, 이 3단계만 지켜도 결과가 달라집니다."],
        "travel": ["관광지 ‘개수’보다 동네의 리듬을 느끼는 워크 루트를 추천합니다."],
        "kcafes": ["예쁜 인테리어보다 ‘머물기 좋은 동선/채광/소음’이 만족도를 좌우합니다."],
        "books": ["다시 찾을 수 있는 기록 구조(노트/태그/검색)가 본질입니다."],
        "koreanbeauty": ["과잉 루틴보다 일관성 있는 3~4스텝으로 충분합니다."],
    }
    lines = presets.get((category or "").lower().strip(), ["핵심만 빠르게 정리해 드립니다."])
    patch = "<h2>요약(한국어)</h2>\n" + "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in lines) + "</ul>"
    return body + "\n" + patch

# --- (5) build_dynamic_body 끝에서 자동 주입(추천/길이/한국어) ---
# 기존 build_dynamic_body가 있다면, 반환 직전에 아래 3줄을 추가하세요.
#   body = _append_recommendations(cat, body)
#   body = _ensure_min_length(cat, title, body, min_chars=900)
#   body = _ensure_korean_presence(cat, body)



# ---------------------------------------------
# 6) 엔트리 — 표준화된 4튜플 반환
# ---------------------------------------------
def build_dynamic_body(category: str):
    cat = (category or "").lower().strip()
    fn = BUILDERS.get(cat)
    if not fn:
        raise RuntimeError(f"no dynamic builder for {cat}")
    title, body, seed_kw = fn()

    # 길이 보정 (너무 짧으면 안전 문단 추가)
    plain = re.sub(r"(?is)<[^>]+>", "", body or "").strip()
    if len(plain) < 350:
        body += _p("마지막으로: 내일 다시 보아도 이해되는 구조로 남겨두세요. 기록은 길게가 아니라 ‘다시 찾기 쉽게’가 핵심입니다.")

    img_query = pick_img_query(category, title, seed_kw or [])

    # ★ 여기서 추천 섹션 자동 부착 (한 줄)
    # ★ 자동 추천 + 길이 보강 + 한국어 보장
    body = _append_recommendations(cat, body)
    body = _ensure_min_length(cat, title, body, min_chars=900)
    body = _ensure_korean_presence(cat, body)
    return title, body, img_query, seed_kw
