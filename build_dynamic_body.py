import os, random
# ---------- intent blocks for actionable content ----------
import re, random
from datetime import datetime

def parse_title_intent(title: str, category: str) -> str:
    """제목/카테고리로 글 의도 태깅"""
    t = (title or "").lower()
    c = (category or "").lower()
    if c == "economy":
        if re.search(r"(물가|inflation)", t): return "economy_inflation"
        if re.search(r"(금리|interest|yield)", t): return "economy_rates"
        if re.search(r"(경기|recession|cycle)", t): return "economy_cycle"
        return "economy_general"
    # 다른 카테고리도 필요시 확장
    return f"{c}_general"


def build_actionable_blocks(intent: str) -> list[str]:
    """의도별 '방법/공식/체크리스트/예시' 문단 HTML을 반환"""
    today = datetime.utcnow().strftime("%Y-%m")
    blocks = []

    if intent == "economy_inflation":
        # 가벼운 난수로 예시값 가변화(본문이 매번 조금 달라짐)
        base, now = random.randint(99, 103), random.randint(104, 109)
        yoy = round((now/base - 1) * 100, 1)
        mom = random.choice([0.2, 0.3, 0.4, 0.5])

        blocks += [
            f"""
            <h3>1) 핵심만 빠르게: CPI/근원 CPI/물가 기대</h3>
            <ul>
              <li><b>CPI</b>: 전체 물가 수준. 에너지·식품 변동이 커서 월별 출렁임 확인용.</li>
              <li><b>근원 CPI</b>: 에너지·식품 제외. 추세 파악에 유리.</li>
              <li><b>물가 기대</b>: 채권시장의 <em>Breakeven</em>이나 설문(소비자 기대)로 체크.</li>
            </ul>
            """,
            f"""
            <h3>2) 읽는 법 공식(초간단)</h3>
            <p><code>전년동월비(%) = (이번달 지수 / 작년 같은달 지수 - 1) × 100</code></p>
            <p>예시: 지난해 <b>{base}</b> → 올해 <b>{now}</b> 이면, <b>{yoy}%</b> 물가.</p>
            <p><code>전월대비(%)</code>는 월간 속도를 보며, 추세 전환을 빨리 포착할 때 유용합니다. (예: {mom}% 같은 소폭 상승)</p>
            """,
            """
            <h3>3) 해석 순서 3단계</h3>
            <ol>
              <li><b>전월대비</b>가 3개월 연속 둔화? → 단기 진정 신호.</li>
              <li><b>근원</b>이 헤드라인보다 낮아짐? → 구조적 둔화 가능성.</li>
              <li><b>기대 인플레이션</b>이 하락? → 금리 인하 기대가 붙기 시작.</li>
            </ol>
            """,
            """
            <h3>4) 체크리스트(매달 업데이트 루틴)</h3>
            <ul>
              <li>① 지난달 대비 CPI/근원 CPI 수치</li>
              <li>② 3개월 이동평균(속도) 확인</li>
              <li>③ Breakeven(5Y/10Y) 변화</li>
              <li>④ 임금·주거비 지표 동행 여부</li>
            </ul>
            """,
            f"""
            <p class="note" style="color:#555">Tip: 데이터 출처를 고정해 두세요. 같은 소스만 보면 해석 편향이 줄어듭니다. ({today} 기준)</p>
            """
        ]

    elif intent == "economy_rates":
        slope = random.choice(["우상향(정상)", "역전(인버전)", "평평"])
        blocks += [
            """
            <h3>1) 금리 구조 한 장 요약</h3>
            <ul>
              <li><b>정책금리</b>: 중앙은행이 정하는 기준. 기자회견·점도표가 단기 기대를 좌우.</li>
              <li><b>국채수익률곡선</b>: 만기별 시장 금리. <em>2년↔10년</em> 기울기가 경기 시그널.</li>
              <li><b>신용스프레드</b>: 회사채–국채 차이. 위험선호/경계 국면 힌트.</li>
            </ul>
            """,
            f"""
            <h3>2) 읽는 방법(2-10 스프레드)</h3>
            <p><code>스프레드 = 10년물 - 2년물</code> 가 <b>음수면 역전</b>. 보통 경기 둔화 신호로 해석.</p>
            <p>현재 곡선 상태 예시: <b>{slope}</b>일 때, 단기/장기 기대가 엇갈린 것에 주목.</p>
            """,
            """
            <h3>3) 의사결정에 쓰는 간단 규칙</h3>
            <ol>
              <li>소비·고용 둔화 + 기대 인플레이션 하락 → 장기금리 하락 압력.</li>
              <li>물가 재가속 + 임금 강세 → 단기금리/정책금리 상단 고착.</li>
              <li>스프레드 축소 + 신용스프레드 확대 → 리스크 관리 강화.</li>
            </ol>
            """,
            """
            <h3>4) 월간 점검표</h3>
            <ul>
              <li>① FOMC/금통위 결과 요약(점도표 변화 포함)</li>
              <li>② 2y/10y, 3m/10y 스프레드</li>
              <li>③ IG/하이일드 스프레드 방향</li>
            </ul>
            """
        ]

    elif intent == "economy_cycle":
        blocks += [
            """
            <h3>1) 경기 사이클 빠르게 구분</h3>
            <ul>
              <li>확장: 생산·고용↑, 물가/금리 점진↑</li>
              <li>피크: 물가 압력↑, 금리 상단 근접</li>
              <li>둔화: 재고↑, 주문·고용 둔화</li>
              <li>저점: 정책 완화·금리 하락</li>
            </ul>
            """,
            """
            <h3>2) 관찰 지표(실전)</h3>
            <ul>
              <li>PMI(제조·서비스) 50선 위/아래</li>
              <li>실업률 추세(이동평균)</li>
              <li>소매판매/주택착공 MoM</li>
            </ul>
            """,
            """
            <h3>3) 간단 루틴</h3>
            <p>매달: PMI → 고용 → 물가 → 판매/주택 순으로 확인하고, <em>전월대비 흐름</em> 위주로 해석.</p>
            """
        ]

    else:  # economy_general or others fallback
        blocks += [
            """
            <h3>핵심만 보는 3단계 루틴</h3>
            <ol>
              <li>물가 추세(CPI/근원·MoM)</li>
              <li>정책/시장 금리(점도표·스프레드)</li>
              <li>고용/소비 선행지표(PMI, 소매판매)</li>
            </ol>
            """,
        ]

    random.shuffle(blocks)
    return blocks

def _static_map_img(lat, lon, alt_text, zoom=12):
    key = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    if not (lat and lon and key):
        return ""  # 키 없거나 좌표 없으면 지도 생략
    src = (
        "https://maps.googleapis.com/maps/api/staticmap"
        f"?center={lat},{lon}&zoom={zoom}&size=800x480"
        f"&markers=color:red%7C{lat},{lon}&scale=2&key={key}"
    )
    return (
        f'<img src="{src}" alt="{alt_text}" '
        'style="width:100%;height:auto;border-radius:12px;margin:10px 0;">'
    )

def build_dynamic_body(cat: str, mapping: dict) -> str:
    """카테고리별로 참고자료를 본문에 직접 주입하고 랜덤 순서를 섞는 동적 HTML 생성기"""

    connectors = ["또한", "흥미롭게도", "무엇보다", "게다가", "주목할 점은"]

    # 공통 함수: 기사/리뷰 리스트 HTML 변환
    def render_articles(articles: list[dict]) -> str:
        if not articles:
            return ""
        random.shuffle(articles)
        parts = []
        for a in articles:
            parts.append(
                f"<li><b>{a.get('title','')}</b><br>"
                f"{a.get('desc','')} "
                f"<a href='{a.get('link','#')}'>출처</a></li>"
            )
        return "<ul>" + "".join(parts) + "</ul>"

    # ------------------------
    if cat == "travel":
        intro = mapping.get("INTRO", "")
        city = mapping.get("CITY", "")
        country = mapping.get("COUNTRY", "")
        articles = mapping.get("HIGHLIGHTS", [])
        lat, lon = mapping.get("lat"), mapping.get("lon")

        map_img = ""
        if lat and lon:
            map_img = f"""
            <img src="https://maps.googleapis.com/maps/api/staticmap?center={lat},{lon}&zoom=12&size=600x400&markers=color:red%7C{lat},{lon}&key=YOUR_GOOGLE_MAPS_API_KEY"
                 alt="{city} 지도" style="width:100%;max-width:600px;border-radius:12px;margin:10px 0;">
            """

        body = f"""
        <h2>{city}, {country} 여행 가이드</h2>
        {map_img}
        <p>{intro}</p>
        <p>{random.choice(connectors)} 최신 여행 소식:</p>
        {render_articles(articles)}
        """

    elif cat == "kcafes":
        cafe = mapping.get("CAFE_NAME", "")
        vibe = mapping.get("VIBE", "")
        articles = mapping.get("HIGHLIGHTS", [])
        lat, lon = mapping.get("lat"), mapping.get("lon")

        map_img = ""
        if lat and lon:
            map_img = f"""
            <img src="https://maps.googleapis.com/maps/api/staticmap?center={lat},{lon}&zoom=15&size=600x400&markers=color:blue%7C{lat},{lon}&key=YOUR_GOOGLE_MAPS_API_KEY"
                 alt="{cafe} 위치 지도" style="width:100%;max-width:600px;border-radius:12px;margin:10px 0;">
            """

        body = f"""
        <h2>카페 추천: {cafe}</h2>
        {map_img}
        <p>{vibe}</p>
        <p>{random.choice(connectors)} 관련 소식:</p>
        {render_articles(articles)}
        """

    elif cat in ("tech", "economy", "crypto"):
        articles = mapping.get("HIGHLIGHTS", [])
        body = f"""
        <h2>{cat.capitalize()} 최신 동향</h2>
        {render_articles(articles)}
        <p>{random.choice(connectors)} 이 분야는 매일 빠르게 변화하고 있으며, 많은 기회와 리스크가 공존합니다.</p>
        """

    elif cat == "movies":
        intro = mapping.get("INTRO", "")
        title = mapping.get("TITLE", "")
        body = f"""
        <h2>영화 리뷰: {title}</h2>
        <p>{intro}</p>
        <p>{random.choice(connectors)} 이 영화는 관객들에게 강렬한 인상을 남깁니다.</p>
        """

    elif cat == "music":
        intro = mapping.get("INTRO", "")
        title = mapping.get("TITLE", "")
        body = f"""
        <h2>음악 리뷰: {title}</h2>
        <p>{intro}</p>
        <p>{random.choice(connectors)} 이 곡은 멜로디와 가사가 청자에게 깊은 몰입감을 줍니다.</p>
        """

    elif cat in ("books", "self-improvement"):
        intro = mapping.get("INTRO", "")
        title = mapping.get("TITLE", "")
        body = f"""
        <h2>도서 리뷰: {title}</h2>
        <p>{intro}</p>
        <p>{random.choice(connectors)} 독자들에게 새로운 관점과 통찰을 제공합니다.</p>
        """

    elif cat == "fashion":
        articles = mapping.get("HIGHLIGHTS", [])
        body = f"""
        <h2>패션 트렌드</h2>
        {render_articles(articles)}
        <p>{random.choice(connectors)} 패션 업계는 런웨이와 스트리트에서 동시에 변화가 감지됩니다.</p>
        """

    elif cat == "coffee":
        articles = mapping.get("HIGHLIGHTS", [])
        body = f"""
        <h2>커피 소식</h2>
        {render_articles(articles)}
        <p>{random.choice(connectors)} 스페셜티 커피 문화가 전 세계적으로 확산되고 있습니다.</p>
        """

    elif cat == "koreanbeauty":
        articles = mapping.get("HIGHLIGHTS", [])
        body = f"""
        <h2>K-뷰티 트렌드</h2>
        {render_articles(articles)}
        <p>{random.choice(connectors)} 한국 뷰티 제품은 글로벌 시장에서도 인기가 높습니다.</p>
        """

    elif cat == "photography":
        articles = mapping.get("HIGHLIGHTS", [])
        body = f"""
        <h2>사진 & 장비 소식</h2>
        {render_articles(articles)}
        <p>{random.choice(connectors)} 사진계는 기술 발전과 예술적 감각이 공존하는 흐름을 보입니다.</p>
        """

    else:
        body = f"<p>{mapping.get('INTRO', '콘텐츠 준비 중')}</p>"

    return body
