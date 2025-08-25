# prepare_email_report.py
import json, sys, html

def icon(ok: bool) -> str:
    return "✅" if ok else "❌"

def safe_get(d, path, default=None):
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur

def render_platform_item(item):
    platform = item.get("platform") or item.get("name") or "Unknown"
    title = item.get("title") or "(no title)"
    url = item.get("url") or ""
    checks = item.get("checks") or {}
    ad = icon(bool(checks.get("adsense")))
    cp = icon(bool(checks.get("coupang")))
    am = icon(bool(checks.get("amazon")))

    if url:
        return (
            f"<li><b>{html.escape(platform)}</b> — {html.escape(title)}<br>"
            f"<a href=\"{html.escape(url)}\">{html.escape(url)}</a><br>"
            f"AdSense:{ad} Coupang:{cp} Amazon:{am}</li>"
        )
    else:
        pack = item.get("tistory_pack")
        pack_txt = html.escape(str(pack)) if pack is not None else "None"
        return (
            f"<li><b>{html.escape(platform)}</b> — {html.escape(title)}"
            f"<br>(Tistory 반자동 팩: {pack_txt})</li>"
        )

def main(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        # BODY 한 줄짜리라도 꼭 내보내기 (다음 step이 파싱함)
        print("BODY<<EOF")
        print(f"<h3>배포 결과</h3><p>리포트를 읽는 중 오류: {html.escape(str(e))}</p>")
        print("EOF")
        return

    lines = []
    lines.append("<h3>배포 결과</h3>")

    ok = bool(data.get("ok"))
    lines.append(f"<p>전체 상태: <b>{icon(ok)}</b></p>")

    # 각 플랫폼 결과
    platforms = data.get("platforms") or data.get("results") or []
    if isinstance(platforms, list) and platforms:
        lines.append("<ol>")
        for item in platforms:
            try:
                lines.append(render_platform_item(item))
            except Exception as e:
                lines.append(f"<li>항목 렌더 중 오류: {html.escape(str(e))}</li>")
        lines.append("</ol>")

    # 요약/부가정보
    report_path = data.get("report_path") or safe_get(data, ["meta", "report_path"])
    if report_path:
        lines.append(f"<p><i>REPORT_PATH: {html.escape(report_path)}</i></p>")

    body = "\n".join(lines)

    # GitHub Actions step output (다음 step이 BODY 블록을 파싱)
    print("BODY<<EOF")
    print(body)
    print("EOF")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/last_run_report.json")
