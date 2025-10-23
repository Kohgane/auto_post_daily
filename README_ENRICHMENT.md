# Enrichment Patch (2025-10-23)

## 새 기능 (전 카테고리)
- Travel/Kcafe: **예산 자동 계산(KRW/USD)**, **간단 일정표(Day1~N)**, 체크리스트
- Tech: **벤치마크 표준화**(`BENCHMARK_JSON`), 요약/근거
- Crypto: **온체인 스냅샷**(가격, 시총, 거래량, 유통량, 24h 변화) - CoinGecko
- Books: **핵심 인용 + 타깃 독자 + 빠른 개요**
- Music/Movie: 유튜브 픽 + 섹션 + 무드 태그
- Cloudinary 치환 옵션 유지: `REPLACE_IMAGES_WITH_CLOUDINARY=true`
- 환율은 `EXCHANGE_USDKRW`로 주입(기본 1400)

## 환경변수 (선택)
- `TRAVEL_NIGHTS`(기본 3), `TRAVEL_TRANSPORT_KRW`(15000), `TRAVEL_FOOD_KRW`(30000), `TRAVEL_TICKET_KRW`(10000), `TRAVEL_MISC_KRW`(10000)
- `EXCHANGE_USDKRW`(기본 1400)
- `BENCHMARK_JSON` : 예) `[{"name":"A","gpu":"A100","latency_ms":120,"cost":"$","notes":"fp16"}]`
- `CRYPTO_COIN_ID` : 예) `bitcoin`, `ethereum`

## Cloudflare/캐시 퍼지 자세히
1) **WP 플러그인 (Cloudflare/LiteSpeed/WP Rocket)**  
   - 관리자 → 플러그인 메뉴 → *Purge Entire Cache* / *Purge Everything*
2) **Cloudflare 대시보드**  
   - `Caching → Configuration → Purge Cache → Purge Everything`
3) **왜 필요한가?**  
   - REST로 새 글을 올려도 `/`(홈)/카테고리 페이지 HTML이 캐시되어 즉시 반영 안 됨 → 퍼지로 해결

## 홈 위젯 카테고리 필터 맞추기 (WP_CATEGORY_ID)
1) **카테고리 ID 찾기**  
   - 관리자 → 게시글 → 카테고리 → 해당 카테고리 클릭  
   - 브라우저 주소에 `tag_ID=12` 처럼 보이는 숫자가 **ID**
2) **GitHub Variables/Secrets**에  
   - `WP_CATEGORY_ID=12` 저장
3) **홈이 특정 카테고리만 표시한다면**  
   - 자동 포스팅 시 이 ID로 올라가므로 홈에 노출 확정
4) **고급**: 카테고리별 다르게 올리려면 코드에서 매핑
   ```python
   # deploy_all.py 안에서
   CAT_MAP = {"music": 12, "travel": 5, "tech": 7}
   ```

## 적용
1) 이 폴더 **내용물**을 레포 **루트**에 덮어쓰기
2) Actions: `apply=false` → 산출물 확인 → `apply=true`
