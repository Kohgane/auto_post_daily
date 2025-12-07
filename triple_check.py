#!/usr/bin/env python3
# 진단 스크립트: deploy_all.py에서 triple-quote의 위치와 짝 상태를 분석합니다.
import re, sys

SRC = "deploy_all.py"
try:
    txt = open(SRC, "r", encoding="utf-8").read()
except Exception as e:
    print("Error opening", SRC, e); sys.exit(2)

# find occurrences of """ and ''' including quotes occurrences counts and contexts
dq = [m.start() for m in re.finditer(r'"""', txt)]
sq = [m.start() for m in re.finditer(r"'''", txt)]

def lineno_at(pos):
    return txt.count("\n", 0, pos) + 1

print(f"Found {len(dq)} occurrences of triple double-quotes (\"\"\").")
for i,p in enumerate(dq,1):
    ln = lineno_at(p)
    context = txt.splitlines()[ln-1][:200]
    print(f'  #{i}: line {ln}: {context!r}')

print(f"Found {len(sq)} occurrences of triple single-quotes ('''').")
for i,p in enumerate(sq,1):
    ln = lineno_at(p)
    context = txt.splitlines()[ln-1][:200]
    print(f'  #{i}: line {ln}: {context!r}')

# Check parity
if len(dq) % 2 != 0:
    print("\nWARNING: triple double-quotes count is odd -> probable unclosed triple double-quote.")
else:
    print("\nOK: triple double-quotes count is even.")

if len(sq) % 2 != 0:
    print("WARNING: triple single-quotes count is odd -> probable unclosed triple single-quote.")
else:
    print("OK: triple single-quotes count is even.")

# If odd, print region from the first unmatched opener to EOF for inspection
if len(dq) % 2 != 0:
    # find the last unmatched opener index (we'll pair them sequentially)
    pairs = []
    starts = dq[:]
    while starts:
        a = starts.pop(0)
        if starts:
            b = starts.pop(0)
            pairs.append((a,b))
        else:
            # unmatched opener a
            ln = lineno_at(a)
            tail = txt[a:a+8000]
            print(f"\n--- Unmatched triple double-quote opener at line {ln}. Showing following 200 lines ---\n")
            lines = tail.splitlines()
            print("\n".join(lines[:200]))
            break

if len(sq) % 2 != 0:
    starts = sq[:]
    while starts:
        a = starts.pop(0)
        if starts:
            b = starts.pop(0)
        else:
            ln = lineno_at(a)
            tail = txt[a:a+8000]
            print(f"\n--- Unmatched triple single-quote opener at line {ln}. Showing following 200 lines ---\n")
            lines = tail.splitlines()
            print("\n".join(lines[:200]))
            break

print("\nDONE")
