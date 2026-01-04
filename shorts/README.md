# Shorts Daily Pipeline

이 디렉토리는 매일 자동으로 **고품질 AI 기반 쇼츠 영상**을 생성하고 YouTube에 업로드하는 파이프라인을 포함합니다.

## ✨ 새로운 기능 (Enhanced)

### 🎬 영화/뮤직비디오 스타일 연출
- 단순 텍스트 나열 방식 탈피
- 고품질 애니메이션 그라디언트 배경 (회전, 펄스, 흐름 효과)
- 영화 같은 타이틀 오버레이 (페이드 줌, 슬라이드 인 효과)
- 동적 특징 카드 애니메이션
- 전문적인 CTA (Call-to-Action) 디자인

### 🤖 AI 기반 스토리라인 생성
- OpenAI GPT-4를 활용한 일일 제품 주제 자동 생성
- 감정적 연결과 구매 욕구를 유도하는 내러티브
- 12가지 다양한 제품 카테고리에서 랜덤 선택
- 시청자 심리를 고려한 스토리텔링

### 🎵 향상된 오디오 품질
- 높은 비트레이트 AAC 오디오 (192kbps)
- 오디오 정규화 및 볼륨 최적화
- 48kHz 샘플레이트로 고품질 출력

### 🔍 품질 검증 자동화
- 해상도, 비트레이트, 지속 시간 자동 검증
- 오디오 품질 검사
- 상세한 품질 리포트 생성 (`artifacts/quality_report.json`)

## 주요 기능

- **Enhanced 영상 생성**: AI 기반 고품질 시네마틱 영상 생성 (`enhanced_product_video.py`)
- **Fallback 영상 생성**: 기본 제품 영상 생성 (`auto_product_video.py`)
- **YouTube 업로드**: 생성된 영상을 YouTube에 자동 업로드 (`youtube_uploader.py`, `run_daily.py`)
- **업로드 실패 처리**: YouTube 업로드가 실패하더라도 영상 파일을 다운로드할 수 있도록 지원

## 파일 구조

### 핵심 파일
- `enhanced_product_video.py`: **🆕 AI 기반 고품질 영상 생성** (메인 제너레이터)
- `ai_storyline_generator.py`: **🆕 AI 스토리라인 및 제품 컨셉 생성**
- `cinematic_renderer.py`: **🆕 시네마틱 스타일 영상 렌더링**
- `video_quality_validator.py`: **🆕 품질 검증 자동화**
- `auto_product_video.py`: 기본 제품 영상 생성 (fallback)
- `run_daily.py`: 일일 파이프라인 실행 및 YouTube 업로드 처리
- `youtube_uploader.py`: YouTube API를 사용한 영상 업로드
- `validate_youtube.py`: 업로드된 영상의 상태 검증
- `generate_video.py`: 영상 생성 유틸리티

## 🎨 영상 스타일 및 연출

### 4개 섹션 구성
1. **인트로 (3.5초)**: 감정적 오프닝, 회전하는 그라디언트 배경
2. **히어로 (5초)**: 제품 핵심 가치, 펄스 효과 배경
3. **특징 (8-12초)**: 5가지 주요 특징, 흐르는 그라디언트 배경
4. **CTA (4.5초)**: 가격 및 행동 유도, 펄스 효과

### 시각 효과
- ✨ 애니메이션 그라디언트 배경 (rotating, pulsing, flowing)
- 🎬 영화 같은 타이틀 애니메이션 (fade zoom, slide in)
- 💫 동적 특징 카드 (slide up + scale)
- 🎯 펄싱 CTA 효과

### 오디오
- 📢 자연스러운 한국어 TTS 내레이션
- 🎚️ 오디오 정규화 및 최적화
- 🔊 고품질 AAC 인코딩 (192kbps, 48kHz)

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

### Enhanced 영상 생성 (AI 기반)
```bash
# OpenAI API 키 설정 (필수)
export OPENAI_API_KEY="your-api-key"

# AI가 자동으로 일일 제품 생성
python3 -m shorts.enhanced_product_video

# 또는 특정 제품 지정
export PRODUCT_NAME="스마트 워치"
export TAGLINE="당신의 건강을 24시간 케어"
export FEATURES="심박수 측정|수면 분석|운동 추적|스트레스 관리|건강 알림"
export PRICE="₩89,000"
export CTA_TEXT="지금 확인하기"
python3 -m shorts.enhanced_product_video
```

### 기본 영상 생성 (Fallback)
```bash
# AI 없이 기본 템플릿 사용
python3 -m shorts.auto_product_video
```

### YouTube 업로드
```bash
# 환경 변수 필요
export YOUTUBE_CLIENT_ID="..."
export YOUTUBE_CLIENT_SECRET="..."
export YOUTUBE_REFRESH_TOKEN="..."
export YOUTUBE_PRIVACY="unlisted"
python3 -m shorts.run_daily
```

### 품질 검증만 실행
```bash
python3 -m shorts.video_quality_validator out/video.mp4
```

## 환경 변수

### 필수 (YouTube 업로드)
- `YOUTUBE_CLIENT_ID`: YouTube API 클라이언트 ID
- `YOUTUBE_CLIENT_SECRET`: YouTube API 클라이언트 시크릿
- `YOUTUBE_REFRESH_TOKEN`: OAuth2 리프레시 토큰

### 선택 (Enhanced 영상 생성)
- `OPENAI_API_KEY`: **🆕 OpenAI API 키** (AI 기반 스토리 생성, 권장)
- `YOUTUBE_PRIVACY`: 영상 공개 설정 (기본값: `unlisted`)

### 선택 (제품 정보 오버라이드)
AI 자동 생성 대신 특정 제품 정보를 사용하려면:
- `PRODUCT_NAME`: 제품 이름
- `TAGLINE`: 제품 태그라인
- `FEATURES`: 제품 특징 (파이프 구분: `|`)
- `PRICE`: 가격
- `CTA_TEXT`: 행동 유도 텍스트
- `CTA_URL`: 행동 유도 URL

## 🤖 AI 기능 상세

### 자동 주제 생성
매일 다음 **12가지 카테고리**에서 랜덤 선택하여 다양한 주제 생성:
- 스마트 홈 기기
- 건강 관리 제품
- 요리 도구
- 운동 기구
- 뷰티 디바이스
- 반려동물 용품
- 학습 도구
- 여행 액세서리
- 환경친화 제품
- 수면 개선 제품
- 시간 관리 도구
- 스트레스 해소 제품

**AI 모드** (OpenAI API 키 설정 시):
- GPT-4o-mini를 활용한 완전 자동 제품 컨셉 생성
- 매일 완전히 새로운 주제와 스토리라인
- 감정적 연결을 고려한 마케팅 내러티브

**템플릿 모드** (OpenAI API 키 없을 시):
- 12개 카테고리 각각에 대한 고품질 템플릿 제공
- 매일 다른 카테고리가 랜덤 선택되어 주제 변화 보장
- AI 없이도 안정적인 일일 자동화 가능

### 감정 테마
각 영상은 다음 중 하나의 감정 테마를 가집니다:
- 시간 절약으로 가족과 더 많은 시간을
- 건강한 삶을 위한 작은 시작
- 일상의 불편함을 해결하는 혁신
- 당신의 꿈을 지원하는 도구
- 환경을 생각하는 현명한 선택
- 더 나은 내일을 위한 투자

### AI가 생성하는 콘텐츠
1. **제품 컨셉**: 이름, 태그라인, 특징, 가격대
2. **내러티브 스크립트**: 각 섹션별 최적화된 스크립트
3. **감정 훅**: 시청자 마음을 사로잡는 오프닝
4. **문제/솔루션**: 제품이 해결하는 문제와 제공하는 가치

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
