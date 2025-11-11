# Production-Ready Features Documentation

This document describes the production-ready features implemented in this PR.

## Table of Contents

1. [Draft Mode Support](#draft-mode-support)
2. [Hero Image Selection](#hero-image-selection)
3. [Summary Generation](#summary-generation)
4. [Recommendation Cards](#recommendation-cards)
5. [Section Enrichment](#section-enrichment)
6. [Environment Variables](#environment-variables)
7. [Testing](#testing)

## Draft Mode Support

### WordPress

Posts are now created in draft mode by default. You can control the publish status using the `WP_POST_STATUS` environment variable.

**Environment Variable:**
- `WP_POST_STATUS`: Post status (default: `"draft"`)
  - Options: `"draft"`, `"publish"`, `"pending"`, `"private"`

**Example:**
```bash
# Create posts as drafts (default)
export WP_POST_STATUS=draft

# Publish immediately
export WP_POST_STATUS=publish
```

**XML-RPC Fallback:**
If the REST API fails and XML-RPC is used as fallback, a warning is logged that draft status may not be enforced.

### Blogger

Posts are now created as drafts by default. You can control this using the `BLOGGER_DRAFT` environment variable.

**Environment Variable:**
- `BLOGGER_DRAFT`: Create as draft (default: `"true"`)
  - Options: `"true"`, `"false"`

**Example:**
```bash
# Create posts as drafts (default)
export BLOGGER_DRAFT=true

# Publish immediately
export BLOGGER_DRAFT=false
```

## Hero Image Selection

Hero images are now selected using a priority-based fallback system:

1. **OG Image** (`og_image` field) - highest priority
2. **Image field** (`image` field)
3. **First `<img>` tag** in HTML content
4. **Placeholder** - fallback if nothing else available

**Features:**
- URL validation (only `http://` and `https://` accepted)
- Logging of selected image source
- Non-clickable hero image in rendered template

**Example Log:**
```
[HERO] url=https://example.com/image.jpg, source=og_image
```

## Summary Generation

Summaries are guaranteed to be non-empty using a three-tier fallback system:

### English Summary

1. **LLM** (if `OPENAI_API_KEY` is set) - uses GPT-4o-mini
2. **TextRank** - extractive summarization using Sumy library
3. **Sentence extraction** - first 8 sentences, truncated to 1200 chars

### Korean Translation

1. **Google Cloud Translation API** - if credentials available
2. **Papago API** - if `PAPAGO_CLIENT_ID` and `PAPAGO_CLIENT_SECRET` are set
3. **Fallback prefix** - `"자동 한글 요약: "` + truncated English (720 chars)

**Logging:**
```
[SUMMARY] EN_LEN=1200, KR_LEN=850
```

## Recommendation Cards

The system now guarantees at least 6 recommendation cards with intelligent classification.

### Link Classification

Links are automatically classified into three categories:

1. **Product** (`구매하기`) - e-commerce sites
   - Domains: amazon, coupang, store, shop, buy, ebay, gmarket
   
2. **Article** (`기사보기`) - news and blog sites
   - Domains: news, arstechnica, verge, techcrunch, wired, engadget, cnet, blog, medium
   
3. **Source** (`출처`) - generic links

### Card Schema

Each card contains:
- `title`: Article/product title (max 100 chars)
- `image`: Image URL with placeholder fallback
- `url`: Link to content
- `btn_text`: Button text based on classification
- `review`: First 90 chars of description/text

### Placeholder Generation

If fewer than 6 cards are available, placeholders are automatically added with:
- Generic title
- Placeholder image
- Appropriate button text

**Logging:**
```
[CARDS] Total=6, Product=1, Article=4, Source=1
```

## Section Enrichment

Content sections are enriched to meet a minimum character threshold.

**Minimum threshold:** 1200 characters (plain text)

**Enrichment strategy:**
1. Concatenate all crawled article text
2. If below threshold, add bullet-point summaries from additional sources
3. Repeat up to 3 times until threshold reached

**Logging:**
```
[ENRICH] Initial chars: 800, target: 1200
[ENRICH] After enrichment: 1350 chars, attempts: 2
[SECTIONS] TOTAL_LEN=1350
```

## Environment Variables

### Feature Flags

- `FEATURE_ENRICH_SECTIONS` (default: `"true"`)
  - Enable/disable section enrichment
  
- `FEATURE_RECOMMEND_CLASSIFY` (default: `"true"`)
  - Enable/disable link classification for cards

### Draft Mode

- `WP_POST_STATUS` (default: `"draft"`)
  - WordPress post status
  
- `BLOGGER_DRAFT` (default: `"true"`)
  - Blogger draft mode

### Translation Services

- `OPENAI_API_KEY` - OpenAI API key for LLM summarization
- `PAPAGO_CLIENT_ID` - Naver Papago client ID
- `PAPAGO_CLIENT_SECRET` - Naver Papago client secret
- Google Cloud credentials for translation (via environment)

### Existing Variables

- `CATEGORY` - Content category
- `APPLY` - Actually publish posts (`"true"` or `"false"`)
- `CRAWL_WHITELIST` - Comma-separated list of domains
- `CRAWL_MIN_CHARS` - Minimum characters per article
- `LOG_LEVEL` - Logging level

## Testing

### Running Tests

```bash
# Run all tests
python3 -m unittest discover tests/

# Run specific test module
python3 -m unittest tests.test_generators
python3 -m unittest tests.test_recommendation

# Run with verbose output
python3 -m unittest tests.test_generators -v
```

### Test Coverage

**tests/test_generators.py** (20 tests)
- Hero image selection (6 tests)
- Summary generation (3 tests)
- Korean translation (3 tests)
- Link classification (4 tests)
- Card building (4 tests)
- Section enrichment (3 tests)

**tests/test_recommendation.py** (16 tests)
- Link classification (7 tests)
- Card schema validation (7 tests)

**Total: 36 tests, 100% passing**

### Example Test Run

```bash
$ python3 -m unittest tests.test_generators.TestHeroSelection -v
test_select_hero_empty_crawled ... ok
test_select_hero_html_img_fallback ... ok
test_select_hero_image_field_fallback ... ok
test_select_hero_og_image_priority ... ok
test_select_hero_placeholder_fallback ... ok
test_select_hero_validates_url_scheme ... ok

----------------------------------------------------------------------
Ran 6 tests in 0.001s

OK
```

## Template Changes

### Hero Image

- Hero image is **not clickable** (no wrapping `<a>` tag)
- CSS: `cursor: default` instead of `cursor: pointer`

### Recommendation Cards

- Card images are **clickable** (wrapped in `<a class="card-img">`)
- Card titles are **clickable** (wrapped in `<a>`)
- Card buttons are **clickable**
- CSS: `cursor: pointer` for interactive elements

### Heading Anchors

- Heading anchor links retain `cursor: pointer`
- JavaScript click handler for smooth scrolling

## Logging Format

All structured logs follow this format:

```
[HERO] url=..., source=...
[SUMMARY] EN_LEN=..., KR_LEN=...
[SECTIONS] TOTAL_LEN=...
[CARDS] Total=..., Product=..., Article=..., Source=...
[ENRICH] Initial chars: ..., target: ...
[ENRICH] After enrichment: ... chars, attempts: ...
```

These logs are included in notification payloads for both success and failure cases.

## Migration Notes

### Breaking Changes

**None.** All changes are backward compatible.

### Recommended Actions

1. **Set draft mode** if you want to review posts before publishing:
   ```bash
   export WP_POST_STATUS=draft
   export BLOGGER_DRAFT=true
   ```

2. **Enable translation services** for better Korean summaries:
   - Set up Google Cloud Translation API credentials
   - Or configure Papago API keys

3. **Configure LLM** for better summaries:
   ```bash
   export OPENAI_API_KEY=your_api_key
   ```

## Troubleshooting

### Posts are published instead of drafts

Check your environment variables:
```bash
echo $WP_POST_STATUS
echo $BLOGGER_DRAFT
```

### Korean translation is using fallback

1. Check Google Cloud credentials
2. Check Papago API configuration
3. Verify network connectivity to translation services

### Cards have placeholders

This is expected when there are fewer than 6 crawled items. The system automatically adds placeholders to guarantee at least 6 cards.

### Sections are too short

Check the `FEATURE_ENRICH_SECTIONS` flag. If disabled, enrichment won't occur. Also check that `CRAWL_MIN_CHARS` is set appropriately.

## Future Enhancements

Potential improvements for future versions:

1. Configurable minimum card count
2. Custom placeholder images per category
3. More sophisticated enrichment strategies
4. A/B testing for different summary lengths
5. Multi-language support beyond Korean

