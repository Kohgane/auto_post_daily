# -*- coding: utf-8 -*-
import sys, os, json, glob

def main():
    report_path = sys.argv[1] if len(sys.argv)>1 else "out/last_run_report.json"
    try:
        data = json.load(open(report_path,"r",encoding="utf-8"))
    except:
        data = {}
    packs = sorted(glob.glob("tistory_out/*.html"))
    body = []
    body.append("BODY<<EOF")
    body.append("<h2>Deploy Report</h2>")
    body.append("<ul>")
    body.append(f"<li>Report: {report_path}</li>")
    body.append(f"<li>Tistory packs: {len(packs)}</li>")
    body.append("</ul>")
    if packs:
        body.append("<h3>Tistory Draft Packs</h3><ul>")
        for p in packs[:30]:
            body.append(f"<li>{os.path.basename(p)}</li>")
        body.append("</ul>")
    body.append("<p>Artifacts: run page → <b>last-run-artifacts</b></p>")
    body.append("EOF")
    perl -0777 -pe 'BEGIN{$old=$ENV{OLD}; $new=$ENV{NEW}} s/\Q$old\E/$new/g' -i -- file
# 또는
    perl -0777 -pe "s/\Q$OLD\E/$NEW/g" -i -- file

    print("\n".join(body))

if __name__ == "__main__":
    main()
