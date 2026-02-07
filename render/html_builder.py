def build_post_html(article: dict, translated: str, topic: str) -> str:
    """포스트 HTML - 링크는 맨 밑에 분리"""
    
    # 본문에서 링크 섹션 제거
    text = _remove_link_sections(article.get("text", ""))
    translated = _remove_link_sections(translated)
    
    # 링크 수집
    links = _extract_all_links(article)
    
    html = f"""
<!-- 영문 본문 -->
<div class="content-en">
{markdown_to_html(text)}
</div>

<!-- 한글 번역 (초록상자) -->
<div class="content-kr" style="background: #d4edda; padding: 15px; border-radius: 8px;">
<h4>💬 한글</h4>
{markdown_to_html(translated)}
</div>

<!-- 🔗 링크 섹션 (초록상자 바깥) -->
<div class="links-section" style="margin-top: 30px; padding: 15px; border-top: 2px solid #007bff;">
<h4>🔗 관련 링크 (Links)</h4>
<ul>
"""
    
    for link in links:
        name = link.get("name", "Link")
        url = link.get("url", "#")
        link_type = link.get("type", "")
        
        if url and url != "#":
            html += f'<li><a href="{url}" target="_blank">{name}</a>'
            if link_type:
                html += f' <span style="color: #666;">({link_type})</span>'
            html += '</li>\n'
    
    html += """
</ul>
</div>
"""
    
    return html


def _remove_link_sections(text: str) -> str:
    """본문에서 링크/출처 섹션 제거"""
    markers = [
        "## 🔗", "## 📚 Sources", "## 📖 Sources",
        "## Where to Get", "## 🛒 Where",
        "[Read/Buy]", "[Sample Chapter]",
    ]
    
    for marker in markers:
        if marker in text:
            idx = text.find(marker)
            # 해당 섹션 전체 제거
            text = text[:idx].strip()
    
    # 인라인 링크도 텍스트만 남기고 제거
    import re
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    
    return text


def _extract_all_links(article: dict) -> List[Dict]:
    """기사에서 모든 링크 추출"""
    links = []
    
    # 기본 출처
    if article.get("url"):
        links.append({
            "name": article.get("domain", "Source"),
            "url": article.get("url"),
            "type": "Primary"
        })
    
    # sources 필드
    for src in article.get("sources", []):
        if src.get("url") and src.get("url") != "#":
            links.append(src)
    
    # 중복 제거
    seen = set()
    unique = []
    for link in links:
        url = link.get("url", "")
        if url and url not in seen:
            seen.add(url)
            unique.append(link)
    
    return unique
