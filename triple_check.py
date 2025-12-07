#!/usr/bin/env python3
# 진단 스크립트: deploy_all.py에서 triple-quote 위치와 미닫힘 상태를 분석합니다.
import re, sys

SRC = "deploy_all.py"
try:
    txt = open(SRC, "r", encoding="utf-8").read()
except Exception as e:
    print("Error opening", SRC, e); sys.exit(2)

# find occurrences of """ and '''
dq_positions = [m.start() for m in re.finditer(r'"""', txt)]
sq_positions = [m.start() for m in re.finditer(r"'''", txt)]

def lineno_at(pos):
    return txt.count("\n", 0, pos) + 1

print(f"Found {len(dq_positions)} occurrences of triple double-quotes (\"\"\").")
for i,p in enumerate(dq_positions,1):
    ln = lineno_at(p)
    context = txt.splitlines()[ln-1][:300]
    print(f'  #{i}: line {ln}: {context!r}')

print(f"\nFound {len(sq_positions)} occurrences of triple single-quotes ('''').")
for i,p in enumerate(sq_positions,1):
    ln = lineno_at(p)
    context = txt.splitlines()[ln-1][:300]
    print(f'  #{i}: line {ln}: {context!r}')

if len(dq_positions) % 2 != 0:
    print("\nWARNING: triple double-quotes count is odd -> probable unclosed triple double-quote.")
    # show snippet from the unmatched opener to +200 lines
    starts = dq_positions[:]
    while starts:
        a = starts.pop(0)
        if starts:
            b = starts.pop(0)
        else:
            ln = lineno_at(a)
            print(f"\n--- Unmatched triple double-quote opener at line {ln}. Showing next ~200 lines ---\n")
            tail = txt[a:a+10000]
            print("\n".join(tail.splitlines()[:200]))
            break
else:
    print("\nOK: triple double-quotes count is even.")

if len(sq_positions) % 2 != 0:
    print("\nWARNING: triple single-quotes count is odd -> probable unclosed triple single-quote.")
    starts = sq_positions[:]
    while starts:
        a = starts.pop(0)
        if starts:
            b = starts.pop(0)
        else:
            ln = lineno_at(a)
            print(f"\n--- Unmatched triple single-quote opener at line {ln}. Showing next ~200 lines ---\n")
            tail = txt[a:a+10000]
            print("\n".join(tail.splitlines()[:200]))
            break
else:
    print("\nOK: triple single-quotes count is even.")

print("\n--- Also show region around line 560..880 for quick manual inspection ---\n")
lines = txt.splitlines()
start = max(0, 560-1)
end = min(len(lines), 880)
for i in range(start, end):
    print(f"{i+1:4d}: {lines[i]}")
print("\nDONE")
