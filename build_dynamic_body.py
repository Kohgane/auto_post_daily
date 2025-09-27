import random

def build_dynamic_body(cat: str, mapping: dict) -> str:
    """카테고리별로 전문 기사 스타일의 본문 HTML을 생성"""
    body = ""

    if cat == "travel":
        intro = mapping.get("INTRO", "")
        highlights = mapping.get("HIGHLIGHTS", "")
        city = mapping.get("CITY", "")
        country = mapping.get("COUNTRY", "")
        connectors = ["또한", "흥미롭게도", "무엇보다", "게다가", "주목할 점은"]

        body = f"""
        <h2>{city} 여행 가이드</h2>
        <p>{intro}</p>
        <p>{random.choice(connectors)} {country}의 {city}에서 꼭 즐겨야 할 포인트: {highlights}</p>
        """

    elif cat == "kcafes":
        vibe = mapping.get("VIBE", "")
        cafe = mapping.get("CAFE_NAME", "")
        body = f"""
        <h2>카페 추천: {cafe}</h2>
        <p>{vibe}</p>
        <p>현지인과 여행자 모두에게 인기 있는 장소로, 사진 찍기에도 좋은 명소입니다.</p>
        """

    elif cat in ("tech", "economy", "crypto"):
        news = mapping.get("HIGHLIGHTS", "")
        body = f"""
        <h2>{cat.capitalize()} 최신 동향</h2>
        <p>{news}</p>
        <p>이 분야는 매일 빠르게 변화하고 있으며, 향후에도 많은 기회와 리스크가 공존할 전망입니다.</p>
        """

    elif cat == "movies":
        intro = mapping.get("INTRO", "")
        title = mapping.get("TITLE", "")
        body = f"""
        <h2>영화 리뷰: {title}</h2>
        <p>{intro}</p>
        <p>영화의 주요 테마와 연출 방식은 많은 영화 팬들에게 깊은 인상을 주고 있습니다.</p>
        """

    elif cat == "music":
        intro = mapping.get("INTRO", "")
        title = mapping.get("TITLE", "")
        body = f"""
        <h2>음악 리뷰: {title}</h2>
        <p>{intro}</p>
        <p>특히 사운드와 가사는 청자에게 강한 몰입감을 선사합니다.</p>
        """

    elif cat in ("books", "self-improvement"):
        intro = mapping.get("INTRO", "")
        title = mapping.get("TITLE", "")
        body = f"""
        <h2>도서 리뷰: {title}</h2>
        <p>{intro}</p>
        <p>이 책은 독자에게 새로운 관점과 통찰을 제공하며, 실생활에도 적용할 수 있는 아이디어를 담고 있습니다.</p>
        """

    elif cat == "fashion":
        news = mapping.get("HIGHLIGHTS", "")
        body = f"""
        <h2>패션 트렌드</h2>
        <p>{news}</p>
        <p>패션 업계는 시즌마다 새로운 흐름을 제시하며, 거리 스타일과 런웨이 컬렉션에서 큰 영향을 받고 있습니다.</p>
        """

    elif cat == "coffee":
        news = mapping.get("HIGHLIGHTS", "")
        body = f"""
        <h2>커피 소식</h2>
        <p>{news}</p>
        <p>스페셜티 커피 문화가 확산되면서, 다양한 원두와 로스팅 기법이 주목받고 있습니다.</p>
        """

    elif cat == "koreanbeauty":
        news = mapping.get("HIGHLIGHTS", "")
        body = f"""
        <h2>K-뷰티 트렌드</h2>
        <p>{news}</p>
        <p>한국 뷰티 제품은 혁신성과 합리적인 가격 덕분에 글로벌 시장에서도 큰 인기를 끌고 있습니다.</p>
        """

    elif cat == "photography":
        news = mapping.get("HIGHLIGHTS", "")
        body = f"""
        <h2>사진 & 장비 소식</h2>
        <p>{news}</p>
        <p>사진계는 기술적 진보와 더불어 예술적 감각을 중시하는 흐름이 공존하고 있습니다.</p>
        """

    else:
        # 기본 fallback
        body = f"<p>{mapping.get('INTRO', '콘텐츠 준비 중')}</p>"

    return body
