# -*- coding: utf-8 -*-
import re
import random
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, date

# -----------------------
# A. intent 분류
# -----------------------
def parse_title_intent(title: str, category: str) -> str:
    t = (title or "").lower()
    c = (category or "").lower()

    if c == "economy":
        if re.search(r"(물가|inflation|cpi|ppi|core)", t):
            return "economy_inflation"
        if re.search(r"(금리|interest|yield|curve|점도표|스프레드)", t):
            return "economy_rates"
        if re.search(r"(경기|cycle|recession|확장|둔화|피크|저점)", t):
            return "economy_cycle"
        return "economy_general"

    if c == "tech":
        if re.search(r"(보안|security|취약점|해킹|owasp|nist)", t):
            return "tech_security"
        if re.search(r"(ai|머신러닝|ml|딥러닝|llm|agent)", t):
            return "tech_ai"
        return "tech_general"

    if c == "crypto":
        if re.search(r"(defi|dex|staking|yield|amm|rwa)", t):
            return "crypto_defi"
        if re.search(r"(nft|ordinal|메타버스)", t):
            return "crypto_nft"
        if re.search(r"(지갑|wallet|ledger|trezor|seed)", t):
            return "crypto_wallet"
        return "crypto_general"

    if c in ["kcafes", "coffee"]:
        return "lifestyle_cafe"
    if c == "travel":
        return "lifestyle_travel"
    if c == "fashion":
        return "lifestyle_fashion"
    if c == "photography":
        return "lifestyle_photo"

    return f"{c}_general"


# -----------------------
# B. 참고자료 (뉴스 → 실패 시 fallback)
# -----------------------
def fetch_news_snippets(query: str, max_items: int = 3):
    import time
    url = (
        "https://news.google.com/rss/search"
        f"?q={requests.utils.quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
    )
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; AutoPublisher/2.0; +https://github.com/)",
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8",
        "Referer": "https://news.google.com/",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }
    for attempt in range(3):
        try:
            r = requests.get(url, headers=headers, timeout=12)
            if r.status_code in (429, 403):
                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            text = r.text
            if "<rss" not in text.lower():
                raise ValueError("Not RSS content")
            root = ET.fromstring(text)
            items = []
            for item in root.findall(".//item")[:max_items]:
                items.append({
                    "title": (item.findtext("title") or "").strip(),
                    "link": (item.findtext("link") or "").strip(),
                    "desc": (item.findtext("description") or "").strip()
                })
            if items:
                return items
        except Exception:
            time.sleep(1.2 * (attempt + 1))
            continue
    return []


_FALLBACK_REFS = {
    "economy": [
        {"title": "OECD 물가지표", "link": "https://data.oecd.org/price/inflation-cpi.htm"},
        {"title": "FRED Yield Curve", "link": "https://fred.stlouisfed.org/categories/115"},
    ],
    "crypto": [
        {"title": "DefiLlama Dashboard", "link": "https://defillama.com/"},
        {"title": "Etherscan On-chain Charts", "link": "https://etherscan.io/charts"},
    ],
    "tech": [
        {"title": "OWASP Top 10", "link": "https://owasp.org/www-project-top-ten/"},
        {"title": "NIST CSF", "link": "https://www.nist.gov/cyberframework"},
    ],
    "fashion": [
        {"title": "Vogue Runway", "link": "https://www.vogue.com/fashion-shows"},
    ],
    "coffee": [
        {"title": "Coffee Chemistry", "link": "https://coffeechemistry.com/"},
    ],
    "koreanbeauty": [
        {"title": "INCIDecoder", "link": "https://incidecoder.com/"},
    ],
    "photography": [
        {"title": "DPReview", "link": "https://www.dpreview.com/"},
    ],
    "travel": [
        {"title": "Lonely Planet", "link": "https://www.lonelyplanet.com/"},
    ],
}


def build_refs_html(title_or_cat: str, cat: str) -> str:
    refs = fetch_news_snippets(title_or_cat, max_items=3)
    if not refs:
        refs = _FALLBACK_REFS.get(cat, [])
    if not refs:
        return ""
    html = "<h3>참고 자료</h3><ul>"
    for r in refs:
        html += (
            f"<li><b>{r['title']}</b> "
            f"<a href='{r['link']}' target='_blank' rel='noopener'>원문</a></li>"
        )
    html += "</ul>"
    return html


# -----------------------
# C. 블록 생성기 (라이프스타일 = 정보제공, 전문 = 해설)
# -----------------------
def build_actionable_blocks(intent: str) -> list[str]:
    blocks: list[str] = []

    # 라이프스타일
    if intent == "lifestyle_cafe":
        blocks += [
            "<h3>요즘 인기 있는 카페</h3><ul><li>루프탑 뷰 카페</li><li>디저트 전문 카페</li><li>브런치 카페</li></ul>",
            "<h3>방문 팁</h3><p>주말 대기 길어짐 → 평일 오후 추천</p>",
            "<h3>위치/교통</h3><p>지하철역 도보 5분 내, 주차 확인</p>",
        ]
    elif intent == "lifestyle_travel":
        blocks += [
            "<h3>추천 도시</h3><ul><li>파리 – 미술관</li><li>프라하 – 야경</li><li>바르셀로나 – 건축</li></ul>",
            "<h3>여행 팁</h3><p>환율·비자·날씨 체크</p>",
            "<h3>예산</h3><p>항공+숙박 평균 150만원선</p>",
        ]
    elif intent == "lifestyle_fashion":
        blocks += [
            "<h3>이번 시즌 트렌드</h3><ul><li>컬러: 올리브그린</li><li>패턴: 체크</li><li>소재: 울 블렌드</li></ul>",
            "<h3>추천 브랜드</h3><p>스투시, 아크네, 로컬 스트리트</p>",
        ]
    elif intent == "lifestyle_photo":
        blocks += [
            "<h3>추천 장비</h3><p>입문: 소니 A6400 / 캐논 R10</p>",
            "<h3>촬영 팁</h3><p>ISO 낮게, 삼각대 필수, 역광 피하기</p>",
            "<h3>편집 루틴</h3><p>노출→화이트밸런스→샤프닝</p>",
        ]

    # 경제
    elif intent == "economy_inflation":
        blocks += [
            "<h3>근원 CPI 분해</h3><p>서비스(주거비) vs 상품(에너지)로 분리해 추세 확인</p>",
            "<h3>계산 공식</h3><p>YoY = (올해/작년) - 1, MoM = 계절조정 1개월 변화율</p>",
            "<h3>체크포인트</h3><ul><li>3M SAAR(연율)</li><li>주거비 래그</li><li>기대 인플레(TIPS)</li></ul>",
        ]
    elif intent == "economy_rates":
        blocks += [
            "<h3>수익률곡선</h3><p>2y-10y, 3m-10y 스프레드 동시 관찰</p>",
            "<h3>TIPS</h3><p>실질금리·브레이크이븐으로 정책 기대 추정</p>",
            "<h3>시장 vs 연준</h3><p>점도표와 선물시장(FedWatch) 비교</p>",
        ]
    elif intent == "economy_cycle":
        blocks += [
            "<h3>선행지표</h3><p>PMI/ISM, 신규주문, 주간실업수당</p>",
            "<h3>후행지표</h3><p>실업률, GDP 확정치</p>",
            "<h3>읽는 순서</h3><p>선행→동행→후행</p>",
        ]

    # 암호화폐
    elif intent == "crypto_defi":
        blocks += [
            "<h3>TVL 추적</h3><p>DefiLlama에서 체인별 TVL 확인</p>",
            "<h3>리스크 관리</h3><p>Allowance revoke(권한 리보크) 주기적으로 수행</p>",
            "<h3>거버넌스</h3><p>토큰 인플레이션률과 투표 집중도 체크</p>",
        ]
    elif intent == "crypto_wallet":
        blocks += [
            "<h3>지갑 보안</h3><p>하드웨어 지갑 사용, 멀티시그 권장</p>",
            "<h3>피싱 예방</h3><p>도메인 화이트리스트, 서명 범위 확인</p>",
        ]
    elif intent == "crypto_nft":
        blocks += [
            "<h3>NFT 지표</h3><p>홀더 분포·세컨더리 거래량</p>",
            "<h3>RWA</h3><p>실물자산토큰화 동향</p>",
        ]

    # 테크
    elif intent == "tech_security":
        blocks += [
            "<h3>OWASP Top 10</h3><p>Injection / Broken Auth / XSS 등 취약점 체킹</p>",
            "<h3>NIST CSF</h3><p>Identify–Protect–Detect–Respond–Recover</p>",
            "<h3>실전</h3><p>CI/CD에 SAST/DAST 통합</p>",
        ]
    elif intent == "tech_ai":
        blocks += [
            "<h3>LLM 트렌드</h3><p>깃허브 스타·ArXiv 팔로업</p>",
            "<h3>적용</h3><p>작은 POC로 리스크 줄이기</p>",
        ]

    else:
        blocks += ["<p>정보 준비 중</p>"]

    return blocks


# -----------------------
# D. 본문 조립
# -----------------------
def build_refs_and_footer(cat: str) -> str:
    cat_display = {"crypto": "암호화폐"}.get(cat, cat)
    return f"<p style='color:#666'>카테고리: {cat_display} · 업데이트: {datetime.utcnow().strftime('%Y-%m-%d')}</p>"


def build_dynamic_body(cat: str, mapping: dict) -> str:
    title = mapping.get("TITLE", "")
    intent = parse_title_intent(title, cat)
    blocks = build_actionable_blocks(intent)
    refs_html = build_refs_html(title or cat, cat)
    footer = build_refs_and_footer(cat)

    parts = []
    parts.append(f"<h2>{title}</h2>")
    parts.extend(blocks)
    if refs_html:
        parts.append(refs_html)
    parts.append(footer)
    return "".join(parts)

# --- EXPORT: image query for enrich_with_images -----------------------------
def pick_img_query(category: str, title: str, seed_kw=None) -> str:
    """
    enrich_with_images() 에 넘길 이미지 검색용 쿼리 문자열을 만든다.
    content_dynamic 이 모듈 import 실패/미구현 상태여도 동일 시그니처 보장.
    """
    seed_kw = seed_kw or []
    cat = (category or "").strip().lower()
    # 카테고리별 기본 키워드 보정
    booster = {
        "travel": ["city skyline", "old town", "street life"],
        "kcafes": ["interior", "signature drink", "cozy"],
        "tech": ["desk setup", "workflow", "app"],
        "economy": ["charts", "dashboard"],
        "crypto": ["bitcoin", "ethereum", "on-chain"],
        "photography": ["composition", "street", "natural light"],
        "koreanbeauty": ["routine", "skincare", "flatlay"],
        "coffee": ["pour over", "v60", "barista"],
        "books": ["reading", "library", "notebook"],
        "health": ["mobility", "workout", "stretch"],
        "fashion": ["lookbook", "capsule wardrobe"],
        "movies": ["cinema still", "poster"],
        "music": ["live stage", "album cover"],
    }.get(cat, [])
    parts = [title or "", category or ""] + list(seed_kw) + booster
    # 공백 정리
    q = " ".join([p for p in parts if p]).strip()
    return q or (title or category or "blog")


