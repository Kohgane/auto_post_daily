# -*- coding: utf-8 -*-
"""
다국어 RSS/뉴스 소스 모음
"""

MULTILINGUAL_RSS = {
    # ===== K-Beauty / 뷰티 =====
    "k-beauty": {
        "ko": [
            "https://www.allure.co.kr/rss/allure.xml",
            "https://www.cosmorider.com/rss",
            "https://www.beautynury.com/rss/rss.xml",
        ],
        "en": [
            "https://www.allure.com/feed/rss",
            "https://www.byrdie.com/rss",
            "https://www.refinery29.com/en-us/beauty/rss.xml",
        ],
        "ja": [
            "https://www.biteki.com/feed",
            "https://maquia.hpplus.jp/feed",
        ],
        "zh": [
            "https://www.pclady.com.cn/rss/beauty.xml",
        ],
    },
    
    # ===== Coffee / 커피 =====
    "coffee": {
        "ko": [
            "https://www.coffeetv.co.kr/rss",
            "https://bwissue.com/rss",
        ],
        "en": [
            "https://sprudge.com/feed",
            "https://www.perfectdailygrind.com/feed/",
            "https://dailycoffeenews.com/feed/",
        ],
        "ja": [
            "https://coffeemecca.jp/feed",
        ],
    },
    "k-cafe": {
        "ko": [
            "https://www.coffeetv.co.kr/rss",
            "https://bwissue.com/rss",
        ],
        "en": [
            "https://sprudge.com/feed",
            "https://www.perfectdailygrind.com/feed/",
        ],
    },
    
    # ===== Fashion / 패션 =====
    "fashion": {
        "ko": [
            "https://www.vogue.co.kr/feed/",
            "https://www.harpersbazaar.co.kr/rss",
            "https://www.elle.co.kr/rss",
        ],
        "en": [
            "https://www.vogue.com/feed/rss",
            "https://www.whowhatwear.com/rss",
            "https://fashionista.com/.rss/full/",
        ],
        "fr": [
            "https://www.vogue.fr/feed.rss",
            "https://www.elle.fr/rss",
        ],
        "ja": [
            "https://www.vogue.co.jp/feed",
            "https://www.elle.com/jp/rss",
        ],
        "it": [
            "https://www.vogue.it/feed/rss",
        ],
    },
    
    # ===== IT/Tech =====
    "it-tech": {
        "ko": [
            "https://www.bloter.net/feed",
            "https://zdnet.co.kr/rss/",
            "https://www.itworld.co.kr/rss/",
        ],
        "en": [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
            "https://www.wired.com/feed/rss",
            "https://arstechnica.com/feed/",
        ],
        "ja": [
            "https://jp.techcrunch.com/feed/",
            "https://gigazine.net/news/rss_2.0/",
            "https://www.itmedia.co.jp/rss/",
        ],
        "zh": [
            "https://www.36kr.com/feed",
            "https://www.ifanr.com/feed",
        ],
        "de": [
            "https://www.heise.de/rss/heise-atom.xml",
            "https://t3n.de/rss.xml",
        ],
    },
    
    # ===== Economy / 경제 =====
    "economy": {
        "ko": [
            "https://www.hankyung.com/feed/economy",
            "https://www.mk.co.kr/rss/30100041/",
            "https://www.sedaily.com/RSS/Economy",
        ],
        "en": [
            "https://feeds.bloomberg.com/markets/news.rss",
            "https://feeds.reuters.com/reuters/businessNews",
            "https://www.ft.com/rss/home",
        ],
        "ja": [
            "https://www.nikkei.com/rss/",
            "https://diamond.jp/feed/",
        ],
        "zh": [
            "https://www.caixin.com/rss/",
        ],
        "de": [
            "https://www.handelsblatt.com/contentexport/feed/",
        ],
    },
    
    # ===== Blockchain / 블록체인 =====
    "blockchain": {
        "ko": [
            "https://www.blockmedia.co.kr/rss",
            "https://www.coindeskkorea.com/rss",
            "https://www.tokenpost.kr/rss",
        ],
        "en": [
            "https://cointelegraph.com/rss",
            "https://www.coindesk.com/arc/outboundfeeds/rss/",
            "https://decrypt.co/feed",
        ],
        "ja": [
            "https://coinpost.jp/?feed=rss2",
            "https://www.coindeskjapan.com/feed/",
        ],
        "zh": [
            "https://www.8btc.com/feed",
        ],
    },
    
    # ===== Health / 건강 =====
    "health": {
        "ko": [
            "https://www.hidoc.co.kr/rss",
            "https://health.chosun.com/rss/",
            "https://www.kormedi.com/rss",
        ],
        "en": [
            "https://www.healthline.com/rss/health-news",
            "https://www.medicalnewstoday.com/newsfeeds/rss/all",
            "https://www.webmd.com/rss/rss.aspx",
        ],
        "ja": [
            "https://www.healthcare.omron.co.jp/feed/",
        ],
    },
    
    # ===== Travel / 여행 =====
    "travel": {
        "ko": [
            "https://www.traveltimes.co.kr/rss/",
            "https://www.ttlnews.com/rss/",
        ],
        "en": [
            "https://www.lonelyplanet.com/news/feed",
            "https://www.cntraveler.com/feed/rss",
            "https://www.travelandleisure.com/feeds/all",
        ],
        "ja": [
            "https://www.travelvoice.jp/feed",
        ],
        "fr": [
            "https://www.geo.fr/rss",
        ],
    },
    
    # ===== Food / 음식 =====
    "food": {
        "ko": [
            "https://www.foodbank.co.kr/rss/",
            "https://www.foodnews.co.kr/rss/",
        ],
        "en": [
            "https://www.seriouseats.com/rss",
            "https://www.bonappetit.com/feed/rss",
            "https://www.eater.com/rss/index.xml",
        ],
        "ja": [
            "https://www.gnavi.co.jp/rss/",
        ],
        "fr": [
            "https://www.marmiton.org/rss/",
        ],
    },
    
    # ===== Fitness / 피트니스 =====
    "fitness": {
        "ko": [
            "https://www.mfitness.co.kr/rss/",
        ],
        "en": [
            "https://www.menshealth.com/rss/all.xml",
            "https://www.womenshealthmag.com/rss/all.xml",
            "https://www.runnersworld.com/rss/all.xml",
        ],
        "ja": [
            "https://www.fitness-japan.com/feed/",
        ],
    },
    
    # ===== Pets / 반려동물 =====
    "pets": {
        "ko": [
            "https://www.petmagazine.kr/rss/",
            "https://www.petnnews.com/rss/",
        ],
        "en": [
            "https://www.akc.org/feed/",
            "https://www.petmd.com/rss/all",
            "https://www.catster.com/feed/",
        ],
        "ja": [
            "https://petokoto.com/feed",
        ],
    },
    
    # ===== Gaming / 게임 =====
    "gaming": {
        "ko": [
            "https://www.gamemeca.com/rss/",
            "https://www.inven.co.kr/webzine/rss/",
            "https://www.thisisgame.com/rss/",
        ],
        "en": [
            "https://www.ign.com/rss/articles/feed",
            "https://www.gamespot.com/feeds/mashup/",
            "https://kotaku.com/rss",
        ],
        "ja": [
            "https://www.4gamer.net/rss/index.xml",
            "https://www.famitsu.com/feed/",
        ],
    },
    
    # ===== Parenting / 육아 =====
    "parenting": {
        "ko": [
            "https://www.babynews.co.kr/rss/",
            "https://www.ibabynews.com/rss/",
        ],
        "en": [
            "https://www.parents.com/feed/",
            "https://www.fatherly.com/rss",
            "https://www.babycenter.com/rss/",
        ],
        "ja": [
            "https://conobie.jp/feed/",
        ],
    },
    
    # ===== Book / 도서 =====
    "book": {
        "ko": [
            "https://www.bookcosmos.com/rss/",
            "https://ch.yes24.com/rss/",
        ],
        "en": [
            "https://www.nytimes.com/svc/collections/v1/publish/www.nytimes.com/section/books/rss.xml",
            "https://lithub.com/feed/",
        ],
        "ja": [
            "https://hon.jp/news/feed/",
        ],
    },
    
    # ===== Self-Improvement / 자기계발 =====
    "self-improvement": {
        "ko": [
            "https://www.brunch.co.kr/rss/keyword/자기계발",
        ],
        "en": [
            "https://www.inc.com/rss",
            "https://www.entrepreneur.com/latest.rss",
            "https://jamesclear.com/feed",
        ],
    },
}


# 언어별 검색 쿼리 템플릿
SEARCH_QUERIES = {
    "k-beauty": {
        "ko": ["K뷰티 트렌드", "스킨케어 추천", "화장품 리뷰", "피부 관리"],
        "en": ["K-beauty trends", "Korean skincare", "K-beauty review"],
        "ja": ["韓国コスメ", "スキンケア トレンド", "K-ビューティー"],
        "zh": ["韩国化妆品", "护肤趋势", "K-美妆"],
    },
    "coffee": {
        "ko": ["커피 원두 추천", "카페 트렌드", "핸드드립", "바리스타"],
        "en": ["specialty coffee", "coffee brewing", "coffee beans"],
        "ja": ["コーヒー豆", "ドリップコーヒー", "カフェ トレンド"],
    },
    "fashion": {
        "ko": ["패션 트렌드", "스타일링", "코디 추천"],
        "en": ["fashion trends", "style guide", "outfit ideas"],
        "fr": ["mode tendance", "style parisien"],
        "ja": ["ファッション トレンド", "コーディネート"],
    },
    "it-tech": {
        "ko": ["IT 뉴스", "테크 리뷰", "스마트폰 추천", "가젯"],
        "en": ["tech news", "gadget review", "smartphone"],
        "ja": ["テック ニュース", "ガジェット レビュー"],
        "zh": ["科技新闻", "手机评测"],
    },
    "economy": {
        "ko": ["경제 뉴스", "주식 시장", "투자 전략", "재테크"],
        "en": ["economy news", "stock market", "investment"],
        "ja": ["経済ニュース", "株式市場", "投資"],
    },
    "blockchain": {
        "ko": ["블록체인 뉴스", "암호화폐", "비트코인", "이더리움"],
        "en": ["blockchain news", "cryptocurrency", "bitcoin", "ethereum"],
        "ja": ["仮想通貨", "ブロックチェーン", "ビットコイン"],
    },
    "health": {
        "ko": ["건강 정보", "영양제 추천", "다이어트", "웰빙"],
        "en": ["health tips", "wellness", "nutrition"],
        "ja": ["健康情報", "ウェルネス", "栄養"],
    },
    "travel": {
        "ko": ["여행 추천", "여행지", "해외여행", "국내여행"],
        "en": ["travel guide", "best destinations", "travel tips"],
        "ja": ["旅行ガイド", "観光スポット"],
    },
    "fitness": {
        "ko": ["운동 루틴", "헬스 정보", "다이어트 운동"],
        "en": ["workout routine", "fitness tips", "exercise"],
        "ja": ["筋トレ", "フィットネス", "運動"],
    },
    "gaming": {
        "ko": ["게임 리뷰", "게임 뉴스", "e스포츠"],
        "en": ["game review", "gaming news", "esports"],
        "ja": ["ゲーム レビュー", "ゲーム ニュース"],
    },
    "food": {
        "ko": ["레시피", "맛집 추천", "요리법"],
        "en": ["recipe", "cooking tips", "food guide"],
        "ja": ["レシピ", "料理", "グルメ"],
        "fr": ["recette", "cuisine", "gastronomie"],
    },
    "pets": {
        "ko": ["반려동물 케어", "강아지 훈련", "고양이 건강"],
        "en": ["pet care", "dog training", "cat health"],
        "ja": ["ペット ケア", "犬 しつけ"],
    },
    "parenting": {
        "ko": ["육아 정보", "아기 발달", "부모 팁"],
        "en": ["parenting tips", "baby development", "child care"],
        "ja": ["育児", "子育て", "赤ちゃん"],
    },
    "book": {
        "ko": ["도서 추천", "베스트셀러", "책 리뷰"],
        "en": ["book recommendation", "bestseller", "book review"],
        "ja": ["本 おすすめ", "ベストセラー", "書評"],
    },
    "movie": {
        "ko": ["영화 리뷰", "영화 추천", "개봉 영화"],
        "en": ["movie review", "film recommendation"],
        "ja": ["映画 レビュー", "映画 おすすめ"],
    },
    "music": {
        "ko": ["음악 추천", "신곡", "앨범 리뷰"],
        "en": ["music review", "new releases", "album review"],
        "ja": ["音楽 おすすめ", "新曲", "アルバム レビュー"],
    },
}


def get_multilingual_feeds(topic: str) -> dict:
    """주제에 맞는 다국어 피드 반환"""
    topic_key = topic.lower().replace(" ", "-")
    
    # 정확히 매칭
    if topic_key in MULTILINGUAL_RSS:
        return MULTILINGUAL_RSS[topic_key]
    
    # 부분 매칭
    for key in MULTILINGUAL_RSS:
        if key in topic_key or topic_key in key:
            return MULTILINGUAL_RSS[key]
    
    # 기본값
    return {
        "en": [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
        ]
    }


def get_search_queries(topic: str) -> dict:
    """주제에 맞는 다국어 검색 쿼리 반환"""
    topic_key = topic.lower().replace(" ", "-")
    
    if topic_key in SEARCH_QUERIES:
        return SEARCH_QUERIES[topic_key]
    
    for key in SEARCH_QUERIES:
        if key in topic_key or topic_key in key:
            return SEARCH_QUERIES[key]
    
    return {
        "en": [topic.replace("-", " ")],
        "ko": [topic.replace("-", " ")],
    }
