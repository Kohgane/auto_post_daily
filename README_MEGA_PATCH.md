# Mega Patch — Rich Sections & Tables (2025-10-23)

## 포함
- 안전 템플릿(스타일을 <body>에 유지, WP REST 호환)
- music/movie: YouTube 픽 + 썸네일/설명 + 섹션(좋았던 점/아쉬운 점/하이라이트/한줄평)
- travel/kcafe: 지도 + 요약 + **예산 표 + 체크리스트**
- tech/crypto: **비교표 + 리스크 매트릭스** + 요약
- books: 핵심 인용 + 타깃 독자
- 카테고리별 기본 크롤링 소스 내장
- Cloudinary 이미지 치환 옵션

## 적용
1) 이 폴더 **내용물**을 레포 **루트**에 덮어쓰기.
2) Variables: `CATEGORY=auto` (권장), (선택) `REPLACE_IMAGES_WITH_CLOUDINARY=true`
3) Secrets/Vars는 기존 그대로.
4) Actions: `apply=false` → 산출물 확인 → `apply=true`.

## 홈 미노출시
- Settings→Reading에서 **최근 글** 모드 또는 홈에 **최근 글 블록** 추가
- 캐시/Cloudflare 퍼지
- 홈 위젯 카테고리 필터 확인 → `WP_CATEGORY_ID` 맞추기
- 임시로 `WP_STICKY=true` 테스트
