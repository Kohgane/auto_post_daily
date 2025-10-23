# Next Steps V2 (2025-10-23)

## 포함
- 카테고리 전용 레이아웃: 영화/음악(리뷰형), 여행/카페(동선·지도·코스트), 그 외(요약·장단점)
- Cloudinary 이미지 재업로드(옵션): `REPLACE_IMAGES_WITH_CLOUDINARY=true`
- 주중/주말 로테이션 분기: `WEEKDAY_CATEGORIES`, `WEEKEND_CATEGORIES` (없으면 `ROTATE_CATEGORIES`)
- 크롤링 품질/화이트리스트 per-category 오버라이드: `TRAVEL_MIN_CHARS`, `TRAVEL_REQUIRE_IMAGE`, `TRAVEL_WHITELIST` 등
- JSON-LD Article/Review 삽입

## 적용
1) 이 폴더 **내용물**을 레포 **루트**에 덮어쓰기.
2) Variables: `CATEGORY=auto`, `ROTATE_CATEGORIES=travel,kcafe,music,movie,books,tech,crypto`
   - (선택) `WEEKDAY_CATEGORIES=tech,crypto,books`, `WEEKEND_CATEGORIES=travel,kcafe,movie,music`
3) (선택) `CRAWL_MIN_CHARS=900`, `CRAWL_REQUIRE_IMAGE=true`, `CRAWL_WHITELIST=theverge.com,arstechnica.com`
   - 카테고리별로는 `CRYPTO_MIN_CHARS=1200`, `TRAVEL_WHITELIST=lonelyplanet.com,timeout.com` 등
4) (선택) `REPLACE_IMAGES_WITH_CLOUDINARY=true`로 본문 이미지 몇 개를 Cloudinary로 치환.
5) Actions: `apply=false`로 드라이런 → 산출물 확인 → `apply=true` 실게시.

