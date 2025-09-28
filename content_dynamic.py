# -*- coding: utf-8 -*-
import re, random, requests, feedparser
from datetime import datetime
from crypto_chart import build_crypto_chart_img

# -----------------------
# A. 제목 → intent 자동 분류
# -----------------------
def parse_title_intent(title: str, category: str) -> str:
    t = (title or "").lower()
    c = (category or "").lower()

    if c == "economy":
        if re.search(r"(물가|inflation|cpi|ppi|core)", t): return "economy_inflation"
        if re.search(r"(금리|interest|yield|curve|점도표|스프레드)", t): return "economy_rates"
        if re.search(r"(경기|cycle|recession|확장|둔화|피크|저점)", t): return "economy_cycle"
        return "economy_general"

    if c == "tech":
        if re.search(r"(보안|security|취약점|해킹|owasp|nist)", t): return "tech_security"
        if re.search(r"(ai|머신러닝|ml|딥러닝|llm|agent)", t): return "tech_ai"
        return "tech_general"

    if c == "crypto":  # 표기는 암호화폐
        if re.search(r"(defi|dex|staking|yield|amm|rwa)", t): return "crypto_defi"
        if re.search(r"(nft|ordinal|메타버스)", t): return "crypto_nft"
        if re.search(r"(지갑|wallet|ledger|trezor|seed)", t): return "crypto_wallet"
        return "crypto_general"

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
# C. 전문 블록
# -----------------------
def build_actionable_blocks(intent: str) -> list[str]:
    blocks = []
    rnd = random.Random(f"{intent}-{date.today().isoformat()}")

    if intent == "economy_inflation":
        blocks += [
            "<h3>근원 CPI 분해</h3><p>서비스(주거비·임대료), 상품(에너지·식품)으로 나누어 추세를 본다.</p>",
            "<h3>계산 예시</h3><p>YoY = (올해지수 / 작년동월) - 1. MoM = 계절조정 1개월 변화율.</p>",
            "<h3>추가 관전 포인트</h3><ul><li>3M SAAR(연율화)</li><li>주거비 래그 효과</li><li>기대 인플레(TIPS)</li></ul>",
        ]

    elif intent == "economy_rates":
        blocks += [
            "<h3>수익률곡선 판독</h3><p>2y-10y, 3m-10y 스프레드 동시 관찰.</p>",
            "<h3>TIPs 활용</h3><p>실질금리·브레이크이븐으로 정책 기대 추적.</p>",
            "<h3>실전 체크</h3><p>FOMC 점도표 vs 선물시장 CME FedWatch 비교.</p>",
        ]

    elif intent == "economy_cycle":
        blocks += [
            "<h3>선행지표</h3><p>PMI, ISM, 신규주문, 주간실업수당</p>",
            "<h3>후행지표</h3><p>실업률, GDP 확정치</p>",
            "<h3>루틴</h3><p>선행→동행→후행 순으로 읽어라.</p>",
        ]

    elif intent == "tech_security":
        blocks += [
            "<h3>OWASP Top 10</h3><p>Injection, Broken Auth, XSS 등 매년 갱신.</p>",
            "<h3>NIST CSF</h3><p>Identify-Protect-Detect-Respond-Recover 프레임워크.</p>",
            "<h3>실전</h3><p>CI/CD 단계에 SAST/DAST 통합.</p>",
        ]

    elif intent == "crypto_defi":
        blocks += [
            "<h3>TVL/유동성</h3><p>DefiLlama로 체인별 TVL 추적.</p>",
            build_crypto_chart_img("Ethereum"),  # ← 여기에 차트 자동 삽입
            "<h3>리스크 관리</h3><p>Allowance revoke(권한 리보크) 주기적 확인.</p>",
            "<h3>거버넌스</h3><p>토큰 인플레이션율·투표 집중도.</p>",
        ]

    elif intent == "crypto_wallet":
        blocks += [
            "<h3>지갑 보안</h3><p>하드웨어 지갑·멀티시그 필수.</p>",
            "<h3>피싱 예방</h3><p>도메인 화이트리스트·서명범위 확인.</p>",
        ]

    elif intent == "crypto_nft":
        blocks += [
            "<h3>NFT 평가</h3><p>홀더 분포·세컨더리 거래량</p>",
            "<h3>RWA</h3><p>실물자산토큰화·법적 소유권 구조</p>",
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
    try:
        r = requests.get(url, timeout=10)
        root = ET.fromstring(r.text)
        items = []
        for item in root.findall(".//item")[:max_items]:
            items.append({
                "title": item.findtext("title"),
                "link": item.findtext("link"),
                "desc": item.findtext("description")
            })
        return items
    except Exception:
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