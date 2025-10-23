# Hotfix — Rich Content & WP Home Visibility (2025-10-23)
- CSS를 <body>로 이동 (WP REST sanitize 이후에도 스타일 유지)
- 음악/영화: YouTube 플레이리스트에서 1개 픽 → 썸네일/설명/섹션 강화
- 기본 크롤링 소스(카테고리별) 자동 사용
- Cloudinary 이미지 재업로드 훅(옵션): `REPLACE_IMAGES_WITH_CLOUDINARY=true`
- 썸네일 클릭 → #section-1 점프 유지, 이미지 lazy 로딩
- 홈에 안 보일 때: Reading 설정(최신 글), 캐시 퍼지, 카테고리 필터 확인, 필요 시 `WP_STICKY=true`
