# -*- coding: utf-8 -*-
import re, random, requests, feedparser
from datetime import datetime
from crypto_chart import build_crypto_chart_img

# -----------------------
# A. intent 분류
# -----------------------
def parse_title_intent(title: str, category: str) -> str:
    t = (title or "").lower()
    c = (category or "").lower()

    if c == "economy":
        if re.search(r"(물가|inflation|cpi|ppi|core)", t): return "economy_inflation"
        if re.search(r"(금리|interest|yield|curve|점도표|스프레드)", t): return "economy_rates"
        if re.search(r"(경기|cycle|recession|확장|둔화)", t): return "economy_cycle"
        return "economy_general"

    if c == "tech":
        if re.search(r"(보안|security|취약점|해킹|owasp|nist)", t): return "tech_security"
        if re.search(r"(ai|머신러닝|ml|딥러닝|llm|agent)", t): return "tech_ai"
        return "tech_general"

    if c == "crypto":
        if re.search(r"(defi|dex|staking|yield|amm|rwa)", t): return "crypto_defi"
        if re.search(r"(nft|ordinal|메타버스)", t): return "crypto_nft"
        if re.search(r"(지갑|wallet|ledger|trezor|seed)", t): return "crypto_wallet"
        return "crypto_general"

    if c in ["kcafes", "coffee"]: return "lifestyle_cafe"
        if c == "travel": return "lifestyle_travel"
        if c == "fashion": return "lifestyle_fashion"
        if c == "photography": return "lifestyle_photo"

    if c == "fashion":
        if re.search(r"(스트리트|street)", t): return "fashion_street"
        if re.search(r"(런웨이|runway|collection)", t): return "fashion_runway"
        return "fashion_general"

    if c == "coffee":
        if re.search(r"(원두|beans|single origin)", t): return "coffee_beans"
        if re.search(r"(브루잉|brewing|추출)", t): return "coffee_brewing"
        return "coffee_general"

    if c == "koreanbeauty":
        if re.search(r"(성분|ingredients)", t): return "kbeauty_ingredients"
        if re.search(r"(루틴|routine|skincare)", t): return "kbeauty_routine"
        return "kbeauty_general"

    if c == "photography":
        if re.search(r"(야경|night|astro)", t): return "photo_night"
        if re.search(r"(장비|gear|camera)", t): return "photo_gear"
        return "photo_general"

    return f"{c}_general"


# -----------------------
# C. 블록 생성기 (라이프스타일 = 정보제공, 전문 = 해설)
# -----------------------
def build_actionable_blocks(intent: str) -> list[str]:
    blocks = []

    # ── 라이프스타일 ──
    if intent == "lifestyle_cafe":
        blocks += [
            "<h3>요즘 인기 있는 카페</h3><ul><li>루프탑 뷰 카페</li><li>디저트 전문 카페</li><li>브런치 카페</li></ul>",
            "<h3>방문 팁</h3><p>주말 대기시간 길다 → 평일 오후 추천</p>",
            "<h3>위치/교통</h3><p>지하철역 도보 5분 내 접근</p>",
        ]
    elif intent == "lifestyle_travel":
        blocks += [
            "<h3>추천 도시</h3><ul><li>파리 – 미술관</li><li>프라하 – 야경</li><li>바르셀로나 – 건축</li></ul>",
            "<h3>여행 팁</h3><p>환율·비자·날씨 반드시 확인</p>",
            "<h3>예산</h3><p>항공+숙박 평균 150만원 선</p>",
        ]
    elif intent == "lifestyle_fashion":
        blocks += [
            "<h3>이번 시즌 트렌드</h3><ul><li>컬러: 올리브그린</li><li>패턴: 체크</li><li>소재: 울 블렌드</li></ul>",
            "<h3>추천 브랜드</h3><p>스투시, 아크네, 로컬 스트리트</p>",
        ]
    elif intent == "lifestyle_photo":
        blocks += [
            "<h3>추천 장비</h3><p>입문: 소니 A6400, 캐논 R10</p>",
            "<h3>촬영 팁</h3><p>ISO 낮게, 삼각대 필수</p>",
            "<h3>편집 루틴</h3><p>노출→화이트밸런스→샤프닝</p>",
        ]

    # ── 경제 ──
    elif intent == "economy_inflation":
        blocks += [
            "<h3>근원 CPI 분해</h3><p>서비스(주거비) vs 상품(에너지)</p>",
            "<h3>계산 공식</h3><p>YoY=(올해/작년)-1</p>",
        ]
    elif intent == "economy_rates":
        blocks += [
            "<h3>수익률곡선 판독</h3><p>2y-10y, 3m-10y 스프레드</p>",
            "<h3>TIPs</h3><p>실질금리·브레이크이븐 체크</p>",
        ]
    elif intent == "economy_cycle":
        blocks += [
            "<h3>선행지표</h3><p>PMI, 신규주문</p>",
            "<h3>후행지표</h3><p>실업률, GDP 확정치</p>",
        ]

    # ── 암호화폐 ──
    elif intent == "crypto_defi":
        blocks += [
            "<h3>TVL 추적</h3><p>DefiLlama에서 체인별 TVL 확인</p>",
            "<h3>리스크 관리</h3><p>Allowance revoke 주기적 수행</p>",
        ]
    elif intent == "crypto_wallet":
        blocks += [
            "<h3>지갑 보안</h3><p>하드웨어 월렛·멀티시그 사용</p>",
            "<h3>피싱 예방</h3><p>서명 범위 확인</p>",
        ]
    elif intent == "crypto_nft":
        blocks += [
            "<h3>NFT 지표</h3><p>홀더 분포·세컨더리 거래량</p>",
            "<h3>RWA</h3><p>실물자산토큰화 트렌드</p>",
        ]

    # ── 테크 ──
    elif intent == "tech_security":
        blocks += [
            "<h3>OWASP Top 10</h3><p>XSS·Auth 취약점 체크</p>",
            "<h3>NIST CSF</h3><p>Identify-Protect-Detect-Respond-Recover</p>",
        ]
    elif intent == "tech_ai":
        blocks += [
            "<h3>LLM 트렌드</h3><p>GitHub 스타·ArXiv 논문</p>",
            "<h3>실무 적용</h3><p>작은 POC 먼저 실행</p>",
        ]
    elif intent == "fashion_street":
        blocks += ["<h3>스트리트 트렌드</h3><p>인스타그램 태그 100장 스캔</p>"]
    
    elif intent == "fashion_runway":
        blocks += ["<h3>런웨이 핵심</h3><p>이번 시즌 Top 5 컬렉션</p>"]
    
    elif intent == "coffee_beans":
        blocks += ["<h3>원두 읽는 법</h3><ul><li>산지</li><li>가공법</li><li>로스팅</li></ul>"]
    
    elif intent == "coffee_brewing":
        blocks += ["<h3>추출 루틴</h3><p>30초 블룸 → 2분 추출 → 3분 스티프</p>"]
    
    elif intent == "kbeauty_ingredients":
        blocks += ["<h3>성분표 읽는 법</h3><ul><li>앞쪽 성분 = 주효과</li><li>EWG 등급 확인</li></ul>"]
    
    elif intent == "kbeauty_routine":
        blocks += ["<h3>스킨케어 루틴</h3><p>클렌징 → 토너 → 에센스 → 크림</p>"]
    
    elif intent == "photo_night":
        blocks += ["<h3>야경 촬영 팁</h3><p>삼각대 + ISO 100 + 장노출</p>"]
    
    elif intent == "photo_gear":
        blocks += ["<h3>장비 체크</h3><ul><li>배터리</li><li>렌즈</li><li>메모리</li></ul>"]
    
    else:
        blocks += ["<p>실전 팁 준비 중...</p>"]

    random.shuffle(blocks)
    return blocks

# -----------------------
# B. 외부 참고자료
# -----------------------
def fetch_news_snippets(query: str, max_items=3):
    url = f"https://news.google.com/rss/search?q={requests.utils.quote(query)}&hl=ko&gl=KR&ceid=KR:ko"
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
            # 간혹 HTML로 리디렉트될 때 대비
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
    # 모두 실패 시 빈 리스트 반환 → fallback으로 이어짐
        return []

_FALLBACK_REFS = {
    "economy": [
        {"title":"OECD 물가지표", "link":"https://data.oecd.org/price/inflation-cpi.htm"},
        {"title":"FRED Yield Curve", "link":"https://fred.stlouisfed.org/categories/115"},
    ],
    "crypto": [
        {"title":"DefiLlama Dashboard", "link":"https://defillama.com/"},
        {"title":"Etherscan On-chain Charts", "link":"https://etherscan.io/charts"},
    ],
    "tech": [
        {"title":"OWASP Top 10", "link":"https://owasp.org/www-project-top-ten/"},
        {"title":"NIST Cybersecurity Framework", "link":"https://www.nist.gov/cyberframework"},
    ],
    "fashion": [
        {"title":"Vogue Runway", "link":"https://www.vogue.com/fashion-shows"},
    ],
    "coffee": [
        {"title":"Coffee Chemistry", "link":"https://coffeechemistry.com/"},
    ],
    "koreanbeauty": [
        {"title":"INCIDecoder", "link":"https://incidecoder.com/"},
    ],
    "photography": [
        {"title":"DPReview", "link":"https://www.dpreview.com/"},
    ],
    "travel": [
        {"title":"Lonely Planet", "link":"https://www.lonelyplanet.com/"},
    ]
}

def build_refs_html(title_or_cat: str, cat: str) -> str:
    refs = fetch_news_snippets(title_or_cat, max_items=3)
    if not refs:
        refs = _FALLBACK_REFS.get(cat, [])
    if not refs:
        return ""
    html = "<h3>참고 자료</h3><ul>"
    for r in refs:
        html += f"<li><b>{r['title']}</b> <a href='{r['link']}' target='_blank'>원문</a></li>"
    html += "</ul>"
    return html

import os, json
from datetime import date

def cached_fetch(key: str, fetch_fn, max_age_days=1):
    os.makedirs(".cache", exist_ok=True)
    cache_path = f".cache/{key}-{date.today().isoformat()}.json"
    if os.path.exists(cache_path):
        try:
            return json.load(open(cache_path, "r", encoding="utf-8"))
        except Exception:
            pass
    data = fetch_fn()
    try:
        json.dump(data, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass
    return data

# ---------------------
# 4) 본문 조립
# ---------------------
def build_dynamic_body(cat: str, mapping: dict) -> str:
    title = mapping.get("TITLE", "")
    intent = parse_title_intent(title, cat)
    # howto_blocks = build_actionable_blocks(intent)
    blocks = build_actionable_blocks(intent)
    refs_html = build_refs_html(title or cat, cat)

    cat_display = {"crypto":"암호화폐"}.get(cat, cat)
    
    # 외부 기사 붙이기
    # refs = fetch_news_snippets(title or cat)
    # refs_html = ""
    # if refs:
        # refs_html = "<h3>참고 자료</h3><ul>"
        # for r in refs:
            # refs_html += f"<li><b>{r['title']}</b> - {r['desc']} <a href='{r['link']}'>원문</a></li>"
        # refs_html += "</ul>"

    return (
        f"<h2>{title}</h2>"
        + "".join(blocks)
        + refs_html
        + f"<p style='color:#666'>카테고리: {cat_display} · 업데이트: {datetime.utcnow().strftime('%Y-%m-%d')}</p>"
    )
