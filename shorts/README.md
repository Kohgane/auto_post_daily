# Shorts Daily Pipeline

이 디렉토리는 매일 자동으로 쇼츠 영상을 생성하고 YouTube에 업로드하는 파이프라인을 포함합니다.

## 주요 기능

- **자동 영상 생성**: 제품 정보를 기반으로 쇼츠 영상 자동 생성 (`auto_product_video.py`)
- **YouTube 업로드**: 생성된 영상을 YouTube에 자동 업로드 (`youtube_uploader.py`, `run_daily.py`)
- **업로드 실패 처리**: YouTube 업로드가 실패하더라도 영상 파일을 다운로드할 수 있도록 지원

## 파일 구조

- `auto_product_video.py`: 제품 정보를 기반으로 영상 생성
- `run_daily.py`: 일일 파이프라인 실행 및 YouTube 업로드 처리
- `youtube_uploader.py`: YouTube API를 사용한 영상 업로드
- `validate_youtube.py`: 업로드된 영상의 상태 검증
- `generate_video.py`: 영상 생성 유틸리티

## YouTube 업로드 제한 처리

### 문제 상황
YouTube API는 일일 업로드 할당량이 제한되어 있어, `uploadLimitExceeded` 오류가 발생할 수 있습니다.

### 해결 방법
업로드가 실패하더라도 생성된 영상 파일은 **GitHub Actions Artifacts**로 자동 저장됩니다.

### 영상 다운로드 방법

1. **GitHub Actions 실행 페이지로 이동**
   - Repository > Actions > "Shorts Daily" 워크플로우
   - 해당 실행(run) 클릭

2. **Artifacts 섹션 찾기**
   - 페이지 하단의 "Artifacts" 섹션으로 스크롤
   - `generated-video` 아티팩트 다운로드

3. **영상 확인**
   - 다운로드한 ZIP 파일 압축 해제
   - `video.mp4` 파일 확인

### 업로드 실패 횟수 추적

파이프라인은 업로드 실패 횟수를 자동으로 추적합니다:
- `artifacts/upload_failure_count.txt` 파일에 실패 횟수 저장
- Telegram 알림에 실패 횟수 포함
- 각 실패 시 카운터 자동 증가

### 업로드 상태

파이프라인은 다음 상태를 추적합니다:

- `success`: YouTube 업로드 성공
- `failed_quota`: 할당량 초과로 인한 실패
- `failed_error`: 기타 오류로 인한 실패
- `unknown`: 상태 불명

## 로컬 실행

```bash
# 영상 생성
python3 -m shorts.auto_product_video

# YouTube 업로드 (환경 변수 필요)
export YOUTUBE_CLIENT_ID="..."
export YOUTUBE_CLIENT_SECRET="..."
export YOUTUBE_REFRESH_TOKEN="..."
export YOUTUBE_PRIVACY="unlisted"
python3 -m shorts.run_daily
```

## 환경 변수

### 필수
- `YOUTUBE_CLIENT_ID`: YouTube API 클라이언트 ID
- `YOUTUBE_CLIENT_SECRET`: YouTube API 클라이언트 시크릿
- `YOUTUBE_REFRESH_TOKEN`: OAuth2 리프레시 토큰

### 선택
- `YOUTUBE_PRIVACY`: 영상 공개 설정 (기본값: `unlisted`)
- `PRODUCT_NAME`: 제품 이름
- `TAGLINE`: 제품 태그라인
- `FEATURES`: 제품 특징 (파이프 구분: `|`)
- `PRICE`: 가격
- `CTA_TEXT`: 행동 유도 텍스트
- `CTA_URL`: 행동 유도 URL

## 문제 해결

### 404 오류
YouTube 영상은 업로드 후 처리 시간이 필요합니다. 워크플로우는 자동으로 최대 10회 재시도합니다 (각 30초 간격).

### 업로드 실패 반복
할당량 제한으로 인해 업로드가 반복적으로 실패하는 경우:
1. Artifacts에서 영상 다운로드
2. 수동으로 YouTube에 업로드
3. 또는 다음 날 자동 재시도 대기

## 알림

파이프라인은 Telegram을 통해 실행 결과를 알립니다:
- ✅ 성공: YouTube 링크 포함
- ⚠️ 할당량 초과: Artifacts 다운로드 안내 및 실패 횟수
- ❌ 기타 오류: Artifacts 다운로드 안내

실패 시에도 영상은 30일간 Artifacts에 보관됩니다.
