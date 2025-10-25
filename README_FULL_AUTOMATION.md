# Full Automation Patch (2025-10-25)

## 자동화 포인트
- Tech: BENCHMARK_JSON/VOLUME_TOKENS_PER_DAY/COST_DAYS가 없어도 **프리셋에서 자동 선택**.
- Crypto: CRYPTO_COIN_ID/CRYPTO_PROTOCOL_SLUG 없어도 **프리셋에서 자동 선택**.
- Photo 카테고리 추가: 갤러리 + 촬영 팁 자동.
- 소형 소비재(이어폰/가전/가구 등): **35% 확률로** 제품 카드 자동 섞기.
- 환율: `services/exchange.py`의 실시간 API 사용(별도 패치 참고).

## 오버라이드 방법
- 변수 추가로 원하는 값 단일화 가능(Variables). 추가 안 하면 랜덤 프리셋.
