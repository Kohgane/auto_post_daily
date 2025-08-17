# Blog Auto Publisher (v2)
멀티 포스팅 자동화 도구 — WordPress / Blogger / (Tistory 반자동) 지원, Cloudinary 이미지 업로드, 광고(AdSense/쿠팡) 삽입.

## 빠른 시작
1) Python 3.10+ 설치
2) `pip install -r requirements.txt`
3) `config.yaml.example`를 복사해 `config.yaml` 작성
4) Blogger 사용 시 `credentials.json`을 루트에 저장 후 `python blogger_oauth.py` 실행(한 번만)
5) 테스트: `python deploy_all.py --dry-run`
6) 적용: `python deploy_all.py --apply`

> GitHub Actions로 매일 07:30 KST 자동 실행하려면 `.github/workflows/deploy.yml` 참고 (UTC 22:30).
