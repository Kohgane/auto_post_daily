# -*- coding: utf-8 -*-
"""
모든 카테고리 동적 본문 생성기
- 네트워크 가능: 외부 공개 API/RSS/위키로 매번 달라지는 내용
- 네트워크 불가: 안전한 체크리스트/요령으로 의미 있는 본문 보장
- 반환형: (title:str, body_html:str, img_query:str)
"""
import re, random, html
import requests

# RSS 파서는 있으면 사용(변동 콘텐츠 ↑), 없으면 안전하게 생략
try:
    import feedparser
except Exception:
    feedparser = None

import datetime

def _body_travel():
    # 월별 국가 배정 (예: 2025-10 → 10월 = 10번째 국가)
    countries = ["Japan","France","Brazil","Canada","Italy","Thailand",
                 "Spain","Turkey","Mexico","Australia","Vietnam","Portugal"]
    month_idx = datetime.datetime.utcnow().month % len(countries)
    country = countries[month_idx]
    
    # 도시 목록 (간단 샘플, 실제는 캐싱 or API)
    city_bank = {
        "Japan": ["Tokyo","Osaka","Kyoto"],
        "France": ["Paris","Lyon","Nice"],
        "Brazil": ["Rio de Janeiro","São Paulo","Salvador"],
        "Canada": ["Vancouver","Toronto","Montreal"],
        # ... 이하 생략
    }
    cities = city_bank.get(country, ["Seoul","Busan"])
    picks = random.sample(cities, k=min(2,len(cities)))
    
    title = f"{country} 여행 — {', '.join(picks)} 핵심 가이드"
    body = (
        f"<p>{country}의 대표 도시 {', '.join(picks)}를 2일 코스로 추천합니다.</p>"
        "<h2>여행 팁</h2><ul>"
        "<li>이동 시간 20분 이내로 묶어라</li>"
        "<li>일출/야경 포인트 하루에 하나</li>"
        "<li>지역 카페 1곳은 반드시 포함</li></ul>"
    )
    return title, body, f"{country} skyline travel"

def _body_kcafes():
    key = os.getenv("GOOGLE_MAPS_API_KEY")
    if not key:
        return "서울 카페 추천", "<p>API Key 없음 → 랜덤 카페 목록 사용</p>", "seoul cafe interior"
    
    try:
        url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
        params = {"query": "서울 카페", "key": key, "language":"ko"}
        r = requests.get(url, params=params, timeout=10).json()
        cafes = [(c["name"], c.get("formatted_address","")) for c in r.get("results",[])]
        if cafes:
            picks = random.sample(cafes, k=min(3,len(cafes)))
            lis = "".join(f"<li><b>{n}</b> — {addr}</li>" for n, addr in picks)
            title = "서울 카페 추천 TOP 3"
            body = "<h2>추천 카페</h2><ul>" + lis + "</ul>"
            return title, body, "seoul cafe interior"
    except Exception as e:
        print("[WARN] Places API 실패:", e)
    
    # 폴백
    return "서울 카페 추천", "<p>네트워크 제한으로 로컬 리스트에서 추천합니다.</p>", "korean cafe interior"

# ---------------------- 공통 유틸 ----------------------

def _strip_tags(s: str) -> str:
    return re.sub(r"(?is)<[^>]+>", " ", s or "")

def _ensure_minlen(body: str, pad_html: str, min_chars: int = 500) -> str:
    """본문이 짧을 때 보강 텍스트를 덧붙여 밀도/길이 확보"""
    if len(_strip_tags(body)) >= min_chars:
        return body
    return body + pad_html

def _li_links(pairs):
    if not pairs:
        return "<li>네트워크 제한으로 링크를 불러오지 못했습니다.</li>"
    return "".join(
        f'<li><a href="{u}" target="_blank" rel="noopener">{html.escape(t)}</a></li>'
        for t, u in pairs
    )

def pick_img_query(category: str, title: str, seed_kw=None) -> str:
    base = {
        "tech": "developer coding night office",
        "economy": "macro economy interest rates inflation newspaper",
        "crypto": "bitcoin ethereum price chart",
        "travel": "city skyline street market",
        "kcafes": "korean cafe interior latte",
        "coffee": "pour over v60 barista",
        "koreanbeauty": "kbeauty skincare flatlay",
        "photography": "street photography composition",
        "books": "reading desk notebook lamp",
        "music": "vinyl record player synth",
        "movies": "cinema screen film still",
        "health": "fitness mobility stretching",
        "self-improvement": "habit tracker routine",
        "fashion": "capsule wardrobe neutral outfit"
    }.get((category or "").lower(), title or "blog hero")
    if seed_kw:
        base += " " + " ".join(seed_kw[:2])
    return base

# ---------------------- 외부 소스 헬퍼 ----------------------

def _hn_top(n=6):
    try:
        ids = requests.get(
            "https://hacker-news.firebaseio.com/v0/topstories.json",
            timeout=12
        ).json()[: n*2]
        out = []
        for id_ in ids:
            it = requests.get(
                f"https://hacker-news.firebaseio.com/v0/item/{id_}.json",
                timeout=12
            ).json()
            if it and it.get("title") and it.get("url"):
                out.append((it["title"], it["url"]))
            if len(out) >= n:
                break
        return out
    except Exception:
        return []

def _coingecko_prices(symbols=("bitcoin","ethereum")):
    try:
        j = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={
                "ids": ",".join(symbols),
                "vs_currencies": "usd,krw",
                "include_24hr_change": "true",
            },
            timeout=12,
        ).json()
        rows = []
        for sid in symbols:
            d = j.get(sid, {})
            if d:
                rows.append(
                    (sid.title(), d.get("usd"), d.get("usd_24h_change"), d.get("krw"))
                )
        return rows
    except Exception:
        return []

def _google_news(query_ko: str, n=6):
    if not feedparser:
        return []
    try:
        feed = feedparser.parse(
            "https://news.google.com/rss/search?q="
            + requests.utils.quote(query_ko)
            + "&hl=ko"
        )
        return [(e.title, e.link) for e in feed.entries[:n]]
    except Exception:
        return []

def _wiki_summary(title_en: str):
    try:
        url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + requests.utils.quote(title_en)
        j = requests.get(url, timeout=12, headers={"accept":"application/json"}).json()
        return j.get("extract"), (j.get("thumbnail") or {}).get("source")
    except Exception:
        return None, None

# ---------------------- 카테고리 별 동적 본문 ----------------------

def _body_tech():
    links = _hn_top(7)
    title = f"지금 읽을 만한 테크 이슈 {max(3,len(links) or 5)}가지"
    body = (
        "<h2>핵심 링크</h2><ul>" + _li_links(links) + "</ul>"
        "<h2>빠르게 보는 기준</h2>"
        "<ul><li>문제 정의와 실패/교훈이 명확한가</li>"
        "<li>데이터/측정/성능비 비교가 있는가</li>"
        "<li>운영·보안·비용 관점에서 지속 가능한가</li></ul>"
    )
    pad = "<p><em>Tip:</em> 오늘 한 건만 골라 5문장 요약을 노트에 남겨두세요.</p>"
    return title, _ensure_minlen(body, pad), "developer night code office"

def _body_crypto():
    rows = _coingecko_prices(("bitcoin","ethereum"))
    if rows:
        lis = "".join(
            f"<li><b>{name}</b> — ${usd:,.2f} (₩{(krw or 0):,.0f}) "
            + (f" / 24h: {chg:+.2f}%" if chg is not None else "")
            + "</li>"
            for name, usd, chg, krw in rows
        )
    else:
        lis = "<li>가격 데이터를 불러오지 못했습니다.</li>"
    title = "암호화폐 시세 — BTC/ETH 스냅샷"
    body = (
        "<h2>시세</h2><ul>" + lis + "</ul>"
        "<h2>해석 프레임</h2><ul>"
        "<li>위치: (현재가 – 전고점)/전저점</li>"
        "<li>변동성: 24h 변화율이 클수록 포지션 축소</li>"
        "<li>거버넌스/보안/출금 가능성 체크</li>"
        "</ul>"
        "<p>데이터는 Coingecko 공개 API 기준입니다.</p>"
    )
    pad = "<p><em>Tip:</em> 실거래 전 수수료/슬리피지/출금 수수료를 시뮬레이션하세요.</p>"
    return title, _ensure_minlen(body, pad), "bitcoin ethereum price chart"

def _body_economy():
    items = _google_news("금리 기준금리 물가 인플레이션", 6)
    title = "금리·물가 빠르게 읽는 순서"
    body = (
        "<h2>오늘의 헤드라인</h2><ul>" + _li_links(items) + "</ul>"
        "<h2>읽는 순서</h2><ol>"
        "<li><b>기준금리</b> 발표 → 10년물 국채금리</li>"
        "<li><b>근원 물가</b>(서비스/주거) 추세</li>"
        "<li><b>임금/고용</b> 선행지표</li>"
        "<li><b>기대 인플레</b>와 자산군 반응</li>"
        "</ol>"
        "<p>숫자 하나보다 ‘방향·속도’를 보며 맥락을 잡으세요.</p>"
    )
    pad = "<p><em>Tip:</em> 오늘은 기준금리와 10Y 국채 금리 스프레드를 메모해 보세요.</p>"
    return title, _ensure_minlen(body, pad), "interest rates inflation macro"

def _body_travel():
    # 랜덤 도시 → 위키 요약 + (있으면) 썸네일
    candidates = ["Lisbon","Bangkok","Seoul","Istanbul","Vancouver","Buenos Aires",
                  "Prague","Cape Town","Hanoi","Oslo","Taipei","Kuala Lumpur",
                  "Tbilisi","Athens","Warsaw","Madrid","Tokyo","Sydney","Dublin",
                  "Valencia","Porto","Budapest","Tallinn","Ljubljana","Reykjavik"]
    city = random.choice(candidates)
    summary, thumb = _wiki_summary(city)
    title = f"{city} 2일 핵심 동선"
    fig = f'<figure><img src="{thumb}" alt="{city}" style="width:100%;height:auto;border-radius:12px;"></figure>' if thumb else ""
    body = (
        (fig or "")
        + f"<p>{summary or city + '의 핵심을 두 줄로 정리해 봅니다.'}</p>"
        "<h2>핵심 포인트</h2><ul>"
        "<li>오프라인 지도 + 대중교통 카드 준비</li>"
        "<li>일몰/야경 포인트 1곳 포함</li>"
        "<li>도보 10분/이동 20분 이내로 동선 묶기</li>"
        "</ul>"
        "<h2>2일 템플릿</h2><ol>"
        "<li>Day1: 시내 핵심(시장→랜드마크→공원)</li>"
        "<li>Day2: 근교 반나절 + 뷰 좋은 카페</li>"
        "</ol>"
    )
    pad = "<p><em>Tip:</em> 첫날은 ‘적응·리듬’, 둘째 날은 ‘하이라이트’에 배분하세요.</p>"
    return title, _ensure_minlen(body, pad), f"{city} skyline street"

def _body_kcafes():
    # 간단 랜덤 + 체크리스트(추후 Places API 확장 용이)
    cafes = [
        ("Anthracite Hannam","스페셜티, 로스팅 강점"),
        ("Cafe Onion Anguk","한옥 카페, 모닝빵 인기"),
        ("Blue Bottle Seongsu","싱글오리진, 대기 대처 필요"),
        ("Fritz Dohwa","크루아상, 클래식 로스팅"),
        ("Greem Cafe","모노톤 인테리어, 사진 포인트")
    ]
    name, desc = random.choice(cafes)
    title = f"{name} — 핵심 요약"
    body = (
        "<h2>요점</h2><ul>"
        f"<li>{desc}</li><li>사진 포인트: 입구 사인/창가 좌석</li><li>혼잡 회피: 평일 오전 추천</li>"
        "</ul>"
        "<h2>체크리스트</h2><ul>"
        "<li>원두/드립 메뉴</li><li>좌석/콘센트 위치</li><li>주변 산책/서점/전시장</li></ul>"
    )
    pad = "<p><em>Tip:</em> 첫 방문은 하우스 블렌드로 기준점을 잡으세요.</p>"
    return title, _ensure_minlen(body, pad), f"{name} cafe interior"

def _body_fashion():
    # Google News(영) or 기본 규칙
    items = _google_news("캡슐 워드로브 핏 가이드 컬러 이론", 5)
    title = "캡슐 워드로브: 시작 순서"
    rules = (
        "<ol><li>보풀·늘어남 점검 → 불용 의류 제거</li>"
        "<li>상·하의 3:2 비율, 중립색 중심</li>"
        "<li>신발 2, 아우터 1, 팬츠 2, 탑 3</li>"
        "<li>수선/핏 우선(길이·허리·소매)</li></ol>"
    )
    body = (
        "<h2>빠른 시작</h2>" + rules +
        "<h2>참고 읽을거리</h2><ul>" + _li_links(items) + "</ul>"
    )
    pad = "<p><em>Tip:</em> ‘일주일 코디 7장’만 먼저 찍어 보세요. 빈칸이 기준이 됩니다.</p>"
    return title, _ensure_minlen(body, pad), "capsule wardrobe neutral outfit"

def _body_coffee():
    title = "핸드드립(브루잉) — 초보 레시피"
    body = (
        "<h2>레시피(1인)</h2><ul>"
        "<li>원두 15g, 물 240g(96℃)</li>"
        "<li>30g 블룸(30초) → 120g → 240g 순</li>"
        "<li>3:00 ±15초 내 추출 마무리</li></ul>"
        "<h2>체크</h2><ul>"
        "<li>산뜻하면 분쇄 굵게, 밍밍하면 더 곱게</li>"
        "<li>쓴맛↑이면 온도↓/비율↑</li></ul>"
    )
    pad = "<p><em>Tip:</em> 물/분쇄/비율 한 가지만 하루에 한 번 바꿔 기록하세요.</p>"
    return title, _ensure_minlen(body, pad), "pour over v60 barista"

def _body_kbeauty():
    title = "K-Beauty 아침 루틴(5분)"
    body = (
        "<h2>루틴</h2><ol>"
        "<li>세안(미온수/약산성)</li><li>에센스</li><li>로션/크림</li><li>자외선 차단</li></ol>"
        "<h2>주의</h2><ul><li>과한 각질 제거 금지</li><li>장벽 손상 시 성분 단순화</li></ul>"
    )
    pad = "<p><em>Tip:</em> ‘트러블 났을 때 루틴’ 따로 정해두면 회복이 빠릅니다.</p>"
    return title, _ensure_minlen(body, pad), "kbeauty skincare flatlay"

def _body_photography():
    title = "자연광 촬영 — 바로 쓰는 3포인트"
    body = (
        "<h2>세팅</h2><ul><li>빛 방향: 45° 사이드</li>"
        "<li>화이트밸런스: 오토→그늘/흐림 수동 전환</li>"
        "<li>셔터 1/250, 조리개 f/2.8 시작</li></ul>"
        "<h2>구도</h2><ul><li>프레이밍에 ‘앞 사물’ 넣어 깊이감</li>"
        "<li>수평선/수직선 정리</li></ul>"
    )
    pad = "<p><em>Tip:</em> 같은 장소에서 3거리(가까이·중간·멀리)로 1세트씩 남겨 보세요.</p>"
    return title, _ensure_minlen(body, pad), "street photography composition"

def _body_books():
    items = _google_news("독서 요약 노트 독서법", 5)
    title = "매일 읽고 남기는 독서 루틴"
    body = (
        "<h2>루틴</h2><ol>"
        "<li>10분 타이머</li><li>하이라이트 3개</li><li>한 줄 요약</li></ol>"
        "<h2>참고 읽을거리</h2><ul>" + _li_links(items) + "</ul>"
    )
    pad = "<p><em>Tip:</em> 다음 날 시작 줄을 책갈피에 적어두세요.</p>"
    return title, _ensure_minlen(body, pad), "reading notebook lamp"

def _body_music():
    items = _google_news("플레이리스트 큐레이션 음악 추천", 5)
    title = "플레이리스트로 취향 넓히기"
    body = (
        "<h2>방법</h2><ul>"
        "<li>테마 1개(예: Rainy Jazz)</li>"
        "<li>곡 10개, 30분 완성</li>"
        "<li>곡마다 포인트 1줄</li></ul>"
        "<h2>참고</h2><ul>" + _li_links(items) + "</ul>"
    )
    pad = "<p><em>Tip:</em> 다음엔 ‘같은 BPM’으로 이어 보세요.</p>"
    return title, _ensure_minlen(body, pad), "vinyl record synth"

def _body_movies():
    items = _google_news("영화 리뷰 촬영 연출 시네마토그래피", 5)
    title = "영화 로그 작성 템플릿"
    body = (
        "<h2>템플릿</h2><ol><li>한 줄 감상</li><li>좋았던 샷 2개</li>"
        "<li>인물/주제 키워드</li><li>다음에 볼 작품 1편</li></ol>"
        "<h2>읽을거리</h2><ul>" + _li_links(items) + "</ul>"
    )
    pad = "<p><em>Tip:</em> 장면 스틸컷을 캡처해 구도/빛을 비교해 보세요.</p>"
    return title, _ensure_minlen(body, pad), "cinema film stills"

def _body_health():
    title = "하루 10분 — 가동성 루틴"
    body = (
        "<h2>루틴(10분)</h2><ol>"
        "<li>목/어깨 2분</li><li>고관절 3분</li><li>햄스트링 3분</li><li>발/발목 2분</li></ol>"
        "<h2>주의</h2><ul><li>통증은 0~10 중 3 이하</li><li>범위는 ‘편안 불편’ 수준</li></ul>"
    )
    pad = "<p><em>Tip:</em> 전/후 가동 범위를 메모하면 동기부여가 됩니다.</p>"
    return title, _ensure_minlen(body, pad), "mobility stretching fitness"

def _body_self_improvement():
    title = "작지만 꾸준한 루틴 설계"
    body = (
        "<h2>원칙</h2><ul><li>하루 1줄 목표</li>"
        "<li>시간·장소 고정</li><li>내일을 위한 한 줄 기록</li></ul>"
        "<h2>예시</h2><ol><li>10분 타이머</li><li>작업 1개</li><li>한 줄 회고</li></ol>"
    )
    pad = "<p><em>Tip:</em> ‘시작 문장’을 전날 밤에 적어두면 착수 시간이 줄어듭니다.</p>"
    return title, _ensure_minlen(body, pad), "habit tracker routine"

# ---------------------- 공개 진입점 ----------------------

def build_dynamic_body(category: str):
    c = (category or "").lower()
    if c == "tech": return _body_tech()
    if c in ("crypto","암호화폐"): return _body_crypto()
    if c in ("economy","경제"): return _body_economy()
    if c in ("travel","여행"): return _body_travel()
    if c == "kcafes": return _body_kcafes()
    if c == "fashion": return _body_fashion()
    if c == "coffee": return _body_coffee()
    if c in ("koreanbeauty","kbeauty","한국 뷰티"): return _body_kbeauty()
    if c == "photography": return _body_photography()
    if c == "books": return _body_books()
    if c == "music": return _body_music()
    if c == "movies": return _body_movies()
    if c == "health": return _body_health()
    if c in ("self-improvement","자기계발"): return _body_self_improvement()
    # 기본 폴백: 뉴스 큐레이션
    items = _google_news(c or "라이프", 5)
    title = f"{(category or '주제').title()} — 큐레이션"
    body = "<h2>읽을거리</h2><ul>" + _li_links(items) + "</ul>"
    pad = "<p><em>Tip:</em> 오늘 한 개만 읽고 5문장 요약을 남겨보세요.</p>"
    return title, _ensure_minlen(body, pad), f"{category} blog"
