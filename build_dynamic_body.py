import os, random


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
