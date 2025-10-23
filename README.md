# AutoPoster Patch (2025-10-20)

## 무엇이 개선되었나
- **크롤링 강화**: `trafilatura/readability` 기반으로 뉴스/블로그 요약 수집, 출처 자동 나열
- **썸네일 & 문단 클릭 이동**: 상단 썸네일 클릭 시 1번 섹션 이동, 목차(TOC) 자동 생성
- **주제 맞춤 이미지**: 크롤링된 본문 내 첫 이미지 자동 선택(없으면 플레이스홀더)
- **추천제품 카드**: 이미지 클릭 시 외부 링크(아마존/쿠팡 딥링크)로 이동, 가격/발췌 텍스트 지원
- **후쯔파 톤**: 사람 냄새 나는 오프너/클로저 문구 자동 삽입
- **전문주제 모드**: 출처/인용 블록 강조
- **지도 삽입**: 여행/케이카페 카테고리엔 Google Maps Embed 자동 삽입
- **AdSense 제어**: 리뷰형 카테고리에서만 광고 스니펫 로드
- **SHA 고정 워크플로우**: 보안 정책 충족

## 빠른 실행
1) 저장소 루트에 본 폴더 내용을 복사.
2) GitHub Actions Secrets에 아래 키가 있어야 함:
```
GOOGLE_MAPS_API_KEY, TMDB_API_KEY, TMDB_LIST_ID,
YOUTUBE_API_KEY, YOUTUBE_PLAYLIST_ID,
GOOGLE_BOOKS_API_KEY,
ADSENSE_CLIENT, ADSENSE_SLOT,
CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET,
WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD,
BLOGGER_BLOG_ID,
AMAZON_ASSOC_TAG, COUPANG_ACCESS_KEY, COUPANG_SECRET_KEY
```
3) 수동 실행: **Run workflow** 입력 `apply=false` → HTML만 생성. `apply=true` → WP/블로거 게시.
4) 카테고리 선택: 리포지토리 **Variables**에 `CATEGORY` 값을 `travel|kcafe|music|movie|books|tech|crypto` 중 택1.

## 제품 카드 주입 (선택)
`PRODUCTS` 환경변수(JSON) 예시:
```json
[
  {"title":"Fellow Stagg Kettle","image":"https://...jpg","buy_url":"https://www.coupang.com/vp/products/1234","price_text":"₩159,000","source":"Coupang","excerpt":"온도 안정성이 좋아 붓기 편함."},
  {"title":"Book: Inspired","asin":"B07MRMHML9","image":"https://...jpg","price_text":"$15~","source":"Amazon","excerpt":"제품팀 필독서."}
]
```

## 주의
- Amazon은 가능하면 PA-API 사용 권장. 본 코드는 **오픈 그래프 요약** 수준만 기본 제공.
- 쿠팡 딥링크는 파트너스 Open API 사용(서명 포함). `COUPANG_*`이 없으면 원본 URL 유지.

## 폴더 맵
- `crawler/` 일반/제품 크롤러
- `content/` 템플릿 & 생성기
- `publishers/` 워드프레스/블로거
- `services/` TMDB/YouTube/Books/Maps
- `out/` 생성된 HTML

