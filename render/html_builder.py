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

def _build_links_section(sources: List[Dict]) -> str:
    """링크 섹션 - 이미지 포함"""
    if not sources:
        return ""
    
    html = """
<div class="links-section" style="margin-top: 40px; padding: 20px; border-top: 3px solid #007bff; background: #f8f9fa;">
<h3>🔗 관련 링크 (Related Links)</h3>
<div style="display: flex; flex-wrap: wrap; gap: 15px; margin-top: 15px;">
"""
    
    for src in sources[:6]:  # 최대 6개
        name = src.get("name", "Source")
        url = src.get("url", "#")
        link_type = src.get("type", "")
        image = src.get("image", "")
        
        if not url or url == "#":
            continue
        
        # 이미지가 있으면 카드 스타일
        if image:
            html += f"""
<div style="width: 180px; border: 1px solid #ddd; border-radius: 8px; overflow: hidden; background: white;">
    <a href="{url}" target="_blank" style="text-decoration: none; color: inherit;">
        <img src="{image}" alt="{name}" style="width: 100%; height: 100px; object-fit: cover;">
        <div style="padding: 10px;">
            <strong style="font-size: 12px; color: #333;">{name}</strong>
            <br><span style="font-size: 10px; color: #666;">{link_type}</span>
        </div>
    </a>
</div>
"""
        else:
            # 이미지 없으면 텍스트 링크
            html += f"""
<div style="padding: 10px; border: 1px solid #ddd; border-radius: 8px; background: white;">
    <a href="{url}" target="_blank" style="text-decoration: none;">
        <strong>{name}</strong>
        <br><span style="font-size: 11px; color: #666;">{link_type}</span>
    </a>
</div>
"""
    
    html += """
</div>
</div>
"""
    
    return html


def _build_affiliate_links(article: dict) -> str:
    """외부 링크 섹션 - 실제 콘텐츠 기반 키워드"""
    
    goods_keywords = article.get("goods_keywords", [])
    
    if not goods_keywords:
        return ""
    
    html = """
<div class="affiliate-links" style="margin-top: 30px; padding: 20px; background: #f8f9fa; border-radius: 8px;">
<h4>🛒 관련 제품 보기</h4>
<div style="display: flex; flex-wrap: wrap; gap: 10px; margin-top: 15px;">
"""
    
    for kr_keyword, en_keyword in goods_keywords[:4]:
        # 쿠팡 링크
        coupang_url = f"https://www.coupang.com/np/search?q={en_keyword.replace(' ', '+')}"
        # 아마존 링크
        amazon_url = f"https://www.amazon.com/s?k={en_keyword.replace(' ', '+')}"
        
        html += f"""
<div style="flex: 1; min-width: 200px; padding: 10px; border: 1px solid #ddd; border-radius: 8px; background: white;">
    <strong>{kr_keyword}</strong>
    <div style="margin-top: 8px;">
        <a href="{coupang_url}" target="_blank" style="margin-right: 10px;">🛒 쿠팡</a>
        <a href="{amazon_url}" target="_blank">🌐 Amazon</a>
    </div>
</div>
"""
    
    html += """
</div>
</div>
"""
    
    return html
