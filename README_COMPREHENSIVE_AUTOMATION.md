# Enhanced Blog Auto-Posting System

## 개요 (Overview)

이 시스템은 블로그 포스팅 자동화를 위한 종합적인 솔루션을 제공합니다. 최신 언어 모델(LLM)을 활용한 고품질 콘텐츠 생성부터 이미지 크롤링, 수익화 기능까지 모든 과정을 자동화합니다.

This system provides a comprehensive solution for automated blog posting, from high-quality content generation using the latest language models to image crawling and monetization features.

## 주요 기능 (Key Features)

### 1. 고품질 콘텐츠 생성 (High-Quality Content Generation)
- ✅ **최신 LLM 활용**: OpenAI GPT-4o-mini 모델을 사용하여 깊이 있고 풍부한 콘텐츠 생성
- ✅ **자연스러운 한글 번역**: 다층 fallback 시스템을 통한 정확하고 자연스러운 한국어 번역
  - DeepL API
  - Google Cloud Translation
  - OpenAI GPT-4o-mini
  - Azure Translator
  - AWS Translate

### 2. 이미지 자동 통합 (Automatic Image Integration)
- ✅ **관련 이미지 크롤링**: Unsplash API를 활용한 고품질 이미지 자동 검색
- ✅ **출처 명시 및 링크**: 모든 이미지에 원본 출처 표기 및 클릭 시 원본 페이지로 이동
- ✅ **적절한 위치 삽입**: 콘텐츠 섹션 사이에 자동으로 이미지 배치

### 3. 요약 및 제목 생성 (Summary and Title Generation)
- ✅ **자동 요약 생성**: LLM을 활용한 핵심 포인트 3-5개의 bullet point 형태 요약
- ✅ **결론 섹션 추가**: 본문 내용을 바탕으로 한 결론 문단 자동 생성
- ✅ **SEO 최적화 제목**: 요약 내용을 압축한 매력적이고 클릭하고 싶은 제목 자동 생성 (60자 이내)

### 4. 수익화 기능 (Monetization Features)
- ✅ **관련 상품 자동 추천**: 
  - 주제와 관련된 상품 검색
  - 상품 이미지 및 링크 자동 삽입
  - Amazon Associate / Coupang 제휴 링크 지원
  - 제휴 링크 공지 자동 추가
  
- ✅ **Google AdSense 자동 삽입**:
  - 설정된 위치에 AdSense 코드 자동 삽입
  - 본문 중간 (기본: 2번째 문단 이후) 또는 지정된 위치
  - config.yaml에서 쉽게 설정 가능

### 5. 다중 플랫폼 발행 (Multi-Platform Publishing)
- ✅ **WordPress**: XML-RPC를 통한 자동 발행
- ✅ **Blogger**: Google API를 통한 자동 발행
- ✅ **Draft 모드**: 검토 후 발행 가능하도록 초안으로 저장
- ✅ **로컬 저장**: 생성된 포스트를 HTML 파일로 저장

### 6. 알림 시스템 (Notification System)
- ✅ **Telegram 알림**: 포스트 생성 완료/실패 시 자동 알림
- ✅ **상세 로그**: 생성 과정의 모든 단계를 로그로 기록

## 설치 및 설정 (Installation & Setup)

### 1. 필수 패키지 설치

```bash
pip install -r requirements.txt
```

추가 필수 패키지:
```bash
pip install openai>=1.0.0 pyyaml>=6.0.0 wordpress-xmlrpc
```

### 2. 환경 변수 설정 (.env 파일)

```bash
# OpenAI API (필수 - Required)
OPENAI_API_KEY=your_openai_api_key_here

# Translation Services (선택 - Optional, fallback system available)
DEEPL_API_KEY=your_deepl_key
GCP_CREDENTIALS_JSON_B64=your_base64_encoded_gcp_credentials
AZURE_TRANSLATOR_KEY=your_azure_key
AZURE_TRANSLATOR_REGION=your_azure_region
AWS_TRANSLATE_ACCESS_KEY_ID=your_aws_key
AWS_TRANSLATE_SECRET_ACCESS_KEY=your_aws_secret

# Image Services (선택 - Optional)
UNSPLASH_ACCESS_KEY=your_unsplash_access_key

# Affiliate Programs (선택 - Optional)
AMAZON_ASSOCIATE_TAG=your_amazon_tag
COUPANG_ACCESS_KEY=your_coupang_access_key
COUPANG_SECRET_KEY=your_coupang_secret_key

# Notification (선택 - Optional)
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

### 3. Config.yaml 설정

```yaml
posts_dir: posts

ads:
  adsense:
    enabled: true
    insert_after_paragraph: 2
    code: |
      <!-- Google AdSense -->
      <ins class="adsbygoogle" style="display:block"
           data-ad-client="ca-pub-XXXX"
           data-ad-slot="YYYY"
           data-ad-format="auto"
           data-full-width-responsive="true"></ins>
      <script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>

wordpress:
  enabled: true
  xmlrpc_url: "https://your-site.wordpress.com/xmlrpc.php"
  username: "USERNAME"
  app_password: "APP_PASSWORD"
  default_status: draft  # or 'publish'

blogger:
  enabled: true
  client_secrets_file: "credentials.json"
  token_file: "token.json"
  blog_id: "YOUR_BLOG_ID"
  publish: false  # true to publish immediately

telegram:
  enabled: true
  bot_token: "YOUR_BOT_TOKEN"
  chat_id: "YOUR_CHAT_ID"
```

## 사용법 (Usage)

### 기본 사용법 (Basic Usage)

```bash
# 주제를 직접 지정하여 포스트 생성
python enhanced_auto_post.py --topic "인공지능과 미래 기술" --keywords "AI,머신러닝,딥러닝"

# 영어 콘텐츠 생성
python enhanced_auto_post.py --topic "Artificial Intelligence" --keywords "AI,ML,DL" --language en

# topics_sources.yaml에서 주제 가져오기
python enhanced_auto_post.py
```

### 고급 옵션 (Advanced Options)

```bash
# 제품 추천 비활성화
python enhanced_auto_post.py --topic "Technology News" --no-products

# AdSense 삽입 비활성화
python enhanced_auto_post.py --topic "Health Tips" --no-adsense

# 생성 후 즉시 발행 (WordPress, Blogger)
python enhanced_auto_post.py --topic "Travel Guide" --publish

# 커스텀 설정 파일 사용
python enhanced_auto_post.py --config my_config.yaml --topic "Food Recipe"
```

### 전체 옵션 목록

```bash
python enhanced_auto_post.py --help

옵션:
  --topic TOPIC         블로그 포스트 주제
  --keywords KEYWORDS   쉼표로 구분된 키워드
  --language {ko,en}    콘텐츠 언어 (기본: ko)
  --no-products         제품 추천 비활성화
  --no-adsense         AdSense 삽입 비활성화
  --publish            설정된 플랫폼에 발행
  --config CONFIG      설정 파일 경로 (기본: config.yaml)
```

## 생성된 콘텐츠 구조 (Generated Content Structure)

```html
<!DOCTYPE html>
<html>
<head>
    <title>SEO 최적화된 제목 (60자 이내)</title>
</head>
<body>
    <h1>자동 생성된 매력적인 제목</h1>
    
    <h2>소개</h2>
    <p>주제에 대한 깊이 있는 소개...</p>
    
    <h2>섹션 1</h2>
    <p>상세한 내용...</p>
    
    <!-- 이미지 자동 삽입 (출처 표기) -->
    <figure>
        <a href="원본_이미지_페이지">
            <img src="이미지_URL" alt="설명">
        </a>
        <figcaption>출처: <a href="원본_페이지">Unsplash</a></figcaption>
    </figure>
    
    <h2>섹션 2</h2>
    <p>더 많은 내용...</p>
    
    <!-- AdSense 코드 자동 삽입 -->
    <div class="adsense-container">
        <!-- Google AdSense 코드 -->
    </div>
    
    <!-- 제품 추천 섹션 -->
    <div class="products-section">
        <h3>관련 추천 상품</h3>
        <div class="product-cards">
            <!-- 제품 카드들 -->
        </div>
        <p>※ 본 글에는 제휴 링크가 포함되어 있습니다...</p>
    </div>
    
    <h2>요약 및 결론</h2>
    <ul>
        <li>핵심 포인트 1</li>
        <li>핵심 포인트 2</li>
        <li>핵심 포인트 3</li>
    </ul>
    <p>결론 문단...</p>
</body>
</html>
```

## 모듈 구조 (Module Structure)

### content_generator_enhanced.py
핵심 콘텐츠 생성 모듈:
- `EnhancedContentGenerator`: 메인 클래스
  - `generate_rich_content()`: LLM 기반 고품질 콘텐츠 생성
  - `translate_to_korean()`: 한글 번역
  - `crawl_related_images()`: 관련 이미지 크롤링
  - `insert_images_in_content()`: 이미지 삽입 및 출처 표기
  - `generate_summary_and_conclusion()`: 요약 및 결론 생성
  - `generate_title_from_summary()`: 제목 생성
  - `search_related_products()`: 관련 상품 검색
  - `insert_product_links()`: 제품 링크 삽입
  - `insert_adsense_code()`: AdSense 코드 삽입
  - `generate_complete_post()`: 전체 프로세스 통합

### enhanced_auto_post.py
메인 실행 스크립트:
- 명령줄 인자 처리
- 설정 로드
- 콘텐츠 생성 관리
- 플랫폼별 발행
- 알림 전송
- 로컬 저장

## 기술 스택 (Technology Stack)

- **언어 모델**: OpenAI GPT-4o-mini
- **번역**: DeepL, Google Cloud Translation, Azure Translator, AWS Translate
- **이미지**: Unsplash API, Unsplash Source
- **크롤링**: BeautifulSoup4, trafilatura
- **발행**: WordPress XML-RPC, Google Blogger API
- **알림**: Telegram Bot API

## 로깅 및 디버깅 (Logging & Debugging)

모든 실행은 상세한 로그를 생성합니다:

```
2024-01-01 12:00:00 - __main__ - INFO - [CONFIG] Loaded configuration from config.yaml
2024-01-01 12:00:01 - __main__ - INFO - [MAIN] Topic: 인공지능과 미래 기술
2024-01-01 12:00:01 - __main__ - INFO - [MAIN] Keywords: ['AI', '머신러닝', '딥러닝']
2024-01-01 12:00:02 - content_generator_enhanced - INFO - [CONTENT_GEN] Generating content for topic: 인공지능과 미래 기술
2024-01-01 12:00:10 - content_generator_enhanced - INFO - [CONTENT_GEN] Generated 2500 characters
2024-01-01 12:00:11 - content_generator_enhanced - INFO - [IMAGE_CRAWL] Collected 5 images
2024-01-01 12:00:12 - content_generator_enhanced - INFO - [IMAGE_INSERT] Inserted 5 images with attribution
2024-01-01 12:00:15 - content_generator_enhanced - INFO - [SUMMARY] Generating summary and conclusion
2024-01-01 12:00:18 - content_generator_enhanced - INFO - [TITLE_GEN] Generated: AI와 미래: 변화하는 기술 트렌드
2024-01-01 12:00:19 - __main__ - INFO - [SAVE] Post saved to posts/post_20240101_120019.html
```

로그 파일: `enhanced_auto_post.log`

## 문제 해결 (Troubleshooting)

### OpenAI API 에러
```
Error: No OpenAI API key provided
Solution: .env 파일에 OPENAI_API_KEY 설정
```

### 번역 실패
```
Warning: Translation failed, using fallback
Solution: 다중 fallback 시스템이 자동 작동하므로 문제없음. 더 나은 번역을 위해 번역 API 설정 추가.
```

### 이미지 크롤링 실패
```
Warning: Image crawling failed
Solution: Unsplash Source fallback이 자동 작동. UNSPLASH_ACCESS_KEY 설정 권장.
```

### WordPress 발행 실패
```
Error: WordPress publishing failed
Solution: 
1. xmlrpc_url이 올바른지 확인
2. app_password가 유효한지 확인
3. WordPress 사이트에서 XML-RPC가 활성화되어 있는지 확인
```

## 향후 개선 사항 (Future Enhancements)

- [ ] 다중 언어 지원 확대 (일본어, 중국어 등)
- [ ] Amazon Product API 실제 연동
- [ ] Coupang Partners API 실제 연동
- [ ] 이미지 자동 최적화 (압축, 리사이징)
- [ ] SEO 메타태그 자동 생성
- [ ] 소셜 미디어 자동 공유
- [ ] 스케줄링 기능 (cron job 통합)
- [ ] A/B 테스팅 기능
- [ ] 성과 분석 대시보드

## 라이센스 (License)

This project follows the repository's existing license.

## 기여 (Contributing)

Pull requests are welcome! For major changes, please open an issue first to discuss what you would like to change.

## 지원 (Support)

문제가 발생하거나 질문이 있으시면 GitHub Issues를 통해 문의해주세요.

---

**Made with ❤️ for automated blog posting**
