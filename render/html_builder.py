def build_post_html(article: dict, translated: str, topic: str) -> str:
    """포스트 HTML 생성 - 출처는 맨 밑에만"""
    
    title = article.get("title", "")
    text = article.get("text", "")
    sources = article.get("sources", [])
    domain = article.get("domain", "")
    url = article.get("url", "")
    
    # 영문 본문에서 출처 섹션 제거 (나중에 맨 밑에 추가할 거니까)
    text_without_sources = _remove_sources_section(text)
    
    # 한글 번역에서도 출처 섹션 제거
    translated_without_sources = _remove_sources_section(translated)
    
    html_parts = []
    
    # 1. 영문 본문 (출처 제외)
    html_parts.append(f"""
<div class="content-en">
{markdown_to_html(text_without_sources)}
</div>
""")
    
    # 2. 한글 번역 (출처 제외) - 초록색 상자
    html_parts.append(f"""
<div class="content-kr" style="background-color: #d4edda; padding: 15px; border-radius: 8px; margin: 20px 0;">
<h4>💬 한글</h4>
{markdown_to_html(translated_without_sources)}
</div>
""")
    
    # 3. 출처 섹션 (맨 밑에 한 번만)
    html_parts.append(f"""
<div class="sources" style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd;">
<h4>📚 Sources</h4>
<ul>
<li><strong>Primary:</strong> <a href="{url}">{domain}</a></li>
""")
    
    for src in sources:
        src_name = src.get("name", "Source")
        src_url = src.get("url", "#")
        if src_url and src_url != "#" and src_url != url:
            html_parts.append(f'<li><a href="{src_url}">{src_name}</a></li>\n')
    
    html_parts.append("</ul></div>")
    
    return "".join(html_parts)


def _remove_sources_section(text: str) -> str:
    """텍스트에서 출처 섹션 제거"""
    if not text:
        return text
    
    # 출처 섹션 시작점 찾기
    markers = [
        "## 📚 Sources",
        "## 📖 Sources",
        "## Sources",
        "---\n\n## 📚",
        "---\n\n## 📖",
    ]
    
    for marker in markers:
        if marker in text:
            idx = text.find(marker)
            # marker 앞의 --- 도 제거
            if idx > 3 and text[idx-4:idx] == "---\n":
                idx -= 4
            text = text[:idx].strip()
            break
    
    return text
