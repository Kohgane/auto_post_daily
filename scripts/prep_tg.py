import os, re, html

def html_to_text(html_body: str) -> str:
    s = html_body
    s = re.sub(r'<h[1-6][^>]*>(.*?)</h[1-6]>', lambda m: "\n\n【"+re.sub(r'<[^>]+>','',m.group(1)).strip()+"】\n\n", s, flags=re.S|re.I)
    s = re.sub(r'</p\s*>', '\n\n', s, flags=re.I)
    s = re.sub(r'<br\s*/?>', '\n', s, flags=re.I)
    s = re.sub(r'<li\s*>', ' - ', s, flags=re.I)
    s = re.sub(r'</li\s*>', '\n', s, flags=re.I)

    def _a(m):
        href = m.group(1)
        label = re.sub(r'<[^>]+>', '', m.group(2)).strip()
        return f"{label} ({href})" if label else href

    # ✅ 고친 줄 (큰따옴표 사용 + 내부 따옴표 이스케이프)
    s = re.sub(r"<a[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", _a, s, flags=re.I | re.S)

    s = re.sub(r'<[^>]+>', '', s)
    s = re.sub(r'[ \t]+\n', '\n', s)
    s = re.sub(r'\n{3,}', '\n\n', s).strip()
    return s

# out/body.out에서 BODY 블록 추출
text = open("out/body.out", "r", encoding="utf-8", errors="ignore").read()
m = re.search(r"^BODY<<EOF\s*\n(.*?)\nEOF\s*$", text, flags=re.S | re.M)
html_body = m.group(1) if m else text

plain = html_to_text(html_body)[:3500]  # 텔레그램 제한 여유
tail = f"\n\n—\nRun: {os.environ.get('GITHUB_SERVER_URL')}/{os.environ.get('GITHUB_REPOSITORY')}/actions/runs/{os.environ.get('GITHUB_RUN_ID')}\nArtifacts: run page → last-run-artifacts\n"
plain += tail

go = os.environ.get("GITHUB_OUTPUT")
if go:
    with open(go, "a", encoding="utf-8") as fp:
        fp.write("text<<EOF\n")
        fp.write(plain)
        fp.write("\nEOF\n")