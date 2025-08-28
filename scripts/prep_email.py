import os, re, sys, subprocess

def main(report_path: str):
    # prepare_email_report.py 실행해서 stdout 캡처
    out = subprocess.check_output([sys.executable, "prepare_email_report.py", report_path], text=True)

    # BODY 블록만 추출
    m = re.search(r"^BODY<<EOF\s*\n(.*?)\nEOF\s*$", out, flags=re.S|re.M)
    body_html = m.group(1) if m else out

    # 아티팩트 파일 저장
    os.makedirs("out", exist_ok=True)
    with open("out/body.out","w",encoding="utf-8") as f:
        f.write(out)
    with open("out/body.html","w",encoding="utf-8") as f:
        f.write(body_html)

    # GITHUB_OUTPUT 멀티라인 출력
    go = os.environ.get("GITHUB_OUTPUT")
    if go:
        with open(go,"a",encoding="utf-8") as fp:
            fp.write("body<<EOF\n")
            fp.write(body_html)
            fp.write("\nEOF\n")

if __name__ == "__main__":
    rp = sys.argv[1] if len(sys.argv) > 1 else "out/last_run_report.json"
    main(rp)
