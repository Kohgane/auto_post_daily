# WP Featured Image + Notifier Fix (2025-10-23)

## 변경
- WordPress: 본문 첫 이미지를 `/wp-json/wp/v2/media`로 업로드 → `featured_media` 지정. 홈/아카이브에서 썸네일 보장.
- Excerpt 자동 생성: 홈 리스트에서 내용 미표시 방지.
- Notifier: SMTP 465(SMTPS) 지원 + STARTTLS 자동 처리.
