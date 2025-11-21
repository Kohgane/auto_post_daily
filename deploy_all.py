# ... (imports 생략) ...
# ...

def find_source_url_aggressive(html_raw, category):
    """
    HTML 내에서 외부 링크를 필사적으로 찾는다.
    없으면 RSS 피드를 직접 조회해서라도 URL을 가져온다.
    """
    # 1. HTML 내 링크 탐색
    soup = BS(html_raw, "html.parser")
    candidates = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        # 제외할 도메인들
        if any(x in href for x in ["google", "facebook", "twitter", "instagram", "wp-json", "xmlrpc"]):
            continue
        if "http" in href and len(href) > 20:
            candidates.append(href)
    
    if candidates:
        # 가장 그럴듯한(긴) URL 반환
        return max(candidates, key=len)

    # 2. RSS Fallback (최후의 수단)
    import feedparser
    rss_map = {
        "arstechnica.com": "https://arstechnica.com/feed/",
        "tech": "https://techcrunch.com/feed/",
        "news": "http://feeds.bbci.co.uk/news/rss.xml"
    }
    feed_url = rss_map.get(category) or rss_map.get("arstechnica.com") # Default to ars
    
    try:
        f = feedparser.parse(feed_url)
        if f.entries:
            print(f"[UrlFinder] Fallback to RSS latest: {f.entries[0].link}")
            return f.entries[0].link
    except:
        pass
        
    return None

def regenerate_post_content(current_html, category):
    # ... (기존 로직) ...
    
    # [수정] 강력한 URL 찾기
    source_url = find_source_url_aggressive(current_html, category)
    
    # ... (크롤링 로직) ...

    # [수정] 크롤링 실패 시에도 LLM 강제 실행
    if not full_text or len(full_text) < 500:
        print("[Regen] Full text failed. Using existing HTML content for LLM.")
        full_text = BS(current_html, "html.parser").get_text()

    # ... (LLM 호출 부분은 동일하지만, 프롬프트 강화) ...
    prompt = f"""
    (전략)
    **CRITICAL:** 
    - NEVER use the domain name (e.g., 'Arstechnica.com') as the title.
    - Create a provocative, click-bait KOREAN title.
    - If content is short, use your imagination to expand on the topic significantly.
    (후략)
    """
    # ...
