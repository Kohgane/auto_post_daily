# 다음 단계 실행 가이드 (구매대행 자동화 제외)

이 패치는 **Blogger OAuth2 게시 지원**, **UI 소소 개선**, **적용 절차 자세 설명**을 포함합니다.
이전 번들(autoposter_patch_2025-10-20.zip) 위에 **덮어쓰기** 하세요.

## 0) 적용 방법 (핵심)
1. 이 zip을 레포 루트에 풀어 **덮어쓰기**.
2. `content/templates/base.html`의 `<head>` 끝에 아래 1줄 추가:
   ```html
   <link rel="stylesheet" href="_nextsteps.css"/>
   ```
3. GitHub Secrets에 **Blogger OAuth2** 3종 추가:
   - `BLOGGER_CLIENT_ID`, `BLOGGER_CLIENT_SECRET`, `BLOGGER_REFRESH_TOKEN`
4. (선택) 레포 **Variables**에서 `CATEGORY`, `MAP_QUERY`, `PRODUCTS` 세팅.

## 1) Secrets/Vars 체크리스트
필수: GOOGLE_MAPS_API_KEY, TMDB_API_KEY, TMDB_LIST_ID,
YOUTUBE_API_KEY, YOUTUBE_PLAYLIST_ID, GOOGLE_BOOKS_API_KEY,
ADSENSE_CLIENT, ADSENSE_SLOT, CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET,
WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD, BLOGGER_BLOG_ID,
AMAZON_ASSOC_TAG, COUPANG_ACCESS_KEY, COUPANG_SECRET_KEY
추가(Blogger 쓰기): BLOGGER_CLIENT_ID, BLOGGER_CLIENT_SECRET, BLOGGER_REFRESH_TOKEN

## 2) 카테고리 설정 팁
- `config/categories.yml`에서 `review_mode`(애드센스), `needs_map`(지도), `crawl_sources`(수집 시작점) 관리.
- 영화/음악/도서 카테고리는 리스트에서 랜덤 픽 → 요약 + 후쯔파 결론 블록 자동 생성.

## 3) 제품 카드(JSON) 예시
```json
[
  {"title":"Timemore C3","image":"https://...jpg","buy_url":"https://www.coupang.com/vp/products/12345","price_text":"₩79,000","source":"Coupang","excerpt":"분쇄 일관성 좋음."},
  {"title":"Grado SR80x","asin":"B094P7QZ2R","image":"https://...jpg","price_text":"$99","source":"Amazon","excerpt":"락 취향 강추."}
]
```
- 쿠팡 URL → 자동 딥링크(Secrets 필요)
- 아마존 → `asin + AMAZON_ASSOC_TAG`로 `dp` 링크

## 4) 실행 순서
- **드라이런**: Actions → Run workflow → `apply=false` → 산출물 `out/*.html` 확인
- **실게시**: `apply=true` → WP/Blogger 게시 로그 확인
- **스케줄**: 매일 07:30 KST (cron: `30 22 * * *`)

## 5) 검수 포인트
- 썸네일 클릭 시 `#section-1` 이동
- TOC 링크로 각 섹션 이동
- 여행/케이카페에 지도 iframe 표시
- 하단 **출처** 목록 표기
- 리뷰형 카테고리에서만 AdSense 스크립트 로드
- 제품 카드의 **이미지 클릭=외부링크** 동작

## 6) 문제 해결
- Blogger 401/403 → OAuth2 토큰/승인 범위 확인 (`https://www.googleapis.com/auth/blogger`)
- 쿠팡 서명 오류 → Secrets 키값 오탈자/시간동기 확인
- WP 403 → Application Password 권한/사이트 URL 확인

