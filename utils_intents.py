# -*- coding: utf-8 -*-
import re, random
from datetime import datetime

def parse_title_intent(title: str, category: str) -> str:
    """제목과 카테고리 기반 intent 자동 분류"""
    t = (title or "").lower()
    c = (category or "").lower()

    # Economy
    if c == "economy":
        if re.search(r"(물가|inflation|cpi|ppi)", t): return "economy_inflation"
        if re.search(r"(금리|interest|yield|curve)", t): return "economy_rates"
        if re.search(r"(경기|cycle|recession|호황|불황)", t): return "economy_cycle"
        return "economy_general"

    # Tech
    if c == "tech":
        if re.search(r"(보안|security|취약점|해킹)", t): return "tech_security"
        if re.search(r"(ai|머신러닝|ml|딥러닝)", t): return "tech_ai"
        return "tech_general"

    # Crypto
    if c == "crypto":
        if re.search(r"(defi|dex|staking|yield)", t): return "crypto_defi"
        if re.search(r"(nft|메타버스)", t): return "crypto_nft"
        return "crypto_general"

    # Fashion
    if c == "fashion":
        if re.search(r"(스트리트|street)", t): return "fashion_street"
        if re.search(r"(런웨이|runway|collection)", t): return "fashion_runway"
        return "fashion_general"

    # Coffee
    if c == "coffee":
        if re.search(r"(원두|beans|single origin)", t): return "coffee_beans"
        if re.search(r"(브루잉|brewing|추출)", t): return "coffee_brewing"
        return "coffee_general"

    # Korean Beauty
    if c == "koreanbeauty":
        if re.search(r"(성분|ingredients)", t): return "kbeauty_ingredients"
        if re.search(r"(루틴|routine|skincare)", t): return "kbeauty_routine"
        return "kbeauty_general"

    # Photography
    if c == "photography":
        if re.search(r"(야경|night|astro)", t): return "photo_night"
        if re.search(r"(장비|gear|camera)", t): return "photo_gear"
        return "photo_general"

    return f"{c}_general"


def build_actionable_blocks(intent: str) -> list[str]:
    """intent별 실전 방법/체크리스트 HTML 블록"""
    blocks = []
    today = datetime.utcnow().strftime("%Y-%m")

    # ---- Economy ----
    if intent == "economy_inflation":
        base, now = random.randint(99, 103), random.randint(104, 109)
        yoy = round((now/base - 1) * 100, 1)
        blocks += [
            f"<h3>물가 계산법</h3><p>전년 {base} → 올해 {now} → {yoy}% 상승</p>",
            "<h3>체크리스트</h3><ul><li>CPI vs 근원</li><li>전월대비 흐름</li><li>기대 인플레이션</li></ul>"
        ]

    elif intent == "economy_rates":
        slope = random.choice(["정상우상향", "역전(인버전)", "평평"])
        blocks += [
            f"<h3>금리곡선 읽는 법</h3><p>현재 곡선 상태 예시: {slope}</p>",
            "<h3>월간 점검표</h3><ul><li>2y/10y 스프레드</li><li>신용스프레드</li></ul>"
        ]

    elif intent == "economy_cycle":
        blocks += [
            "<h3>경기 사이클 4단계</h3><ul><li>확장</li><li>피크</li><li>둔화</li><li>저점</li></ul>"
        ]

    # ---- Tech ----
    elif intent == "tech_security":
        blocks += [
            "<h3>보안 체크리스트</h3><ul><li>의존성 최신화</li><li>취약점 스캐닝</li><li>비밀키 관리</li></ul>"
        ]
    elif intent == "tech_ai":
        blocks += [
            "<h3>AI 읽는 법</h3><p>ArXiv 논문 인용수 + GitHub 스타수 비교</p>"
        ]
    elif intent == "tech_general":
        blocks += ["<p>신기술 도입은 작은 POC로 시작하세요.</p>"]

    # ---- Crypto ----
    elif intent == "crypto_defi":
        blocks += [
            "<h3>DeFi 지표</h3><ul><li>TVL</li><li>스테이블코인 공급</li><li>온체인 유동성</li></ul>"
        ]
    elif intent == "crypto_nft":
        blocks += ["<h3>NFT 체크포인트</h3><p>트레이딩량/홀더수/저작권 구조</p>"]

    # ---- Fashion ----
    elif intent == "fashion_street":
        blocks += ["<h3>스트리트 트렌드</h3><p>인스타그램 태그 100장 스캔</p>"]
    elif intent == "fashion_runway":
        blocks += ["<h3>런웨이 핵심</h3><p>이번 시즌 Top 5 컬렉션</p>"]

    # ---- Coffee ----
    elif intent == "coffee_beans":
        blocks += ["<h3>원두 읽는 법</h3><ul><li>산지</li><li>가공법</li><li>로스팅</li></ul>"]
    elif intent == "coffee_brewing":
        blocks += ["<h3>추출 루틴</h3><p>30초 블룸 → 2분 추출 → 3분 스티프</p>"]

    # ---- K-Beauty ----
    elif intent == "kbeauty_ingredients":
        blocks += ["<h3>성분표 읽는 법</h3><ul><li>앞쪽 성분 = 주효과</li><li>EWG 등급 확인</li></ul>"]
    elif intent == "kbeauty_routine":
        blocks += ["<h3>스킨케어 루틴</h3><p>클렌징 → 토너 → 에센스 → 크림</p>"]

    # ---- Photography ----
    elif intent == "photo_night":
        blocks += ["<h3>야경 촬영 팁</h3><p>삼각대 + ISO 100 + 장노출</p>"]
    elif intent == "photo_gear":
        blocks += ["<h3>장비 체크</h3><ul><li>배터리</li><li>렌즈</li><li>메모리</li></ul>"]

    else:
        blocks += ["<p>실전 팁 준비 중...</p>"]

    random.shuffle(blocks)
    return blocks