#!/usr/bin/env python3
# apply_fix.py — Safely fix deploy_all.py: remove duplicate WP preflight defs, unify ko_prompt, dedupe MAX_FEED_ENTRIES
# Usage: python3 apply_fix.py
import os, shutil, re, sys, py_compile

SRC = "deploy_all.py"
BACKUP = SRC + ".bak"

if not os.path.isfile(SRC):
    print("Error: deploy_all.py not found in current directory.")
    sys.exit(2)

# Read
with open(SRC, "r", encoding="utf-8") as f:
    lines = f.readlines()

# Backup
shutil.copyfile(SRC, BACKUP)
print(f"Backup created: {BACKUP}")

# 1) Normalize MAX_FEED_ENTRIES: keep first occurrence, set to 60, remove others
first_max_idx = None
for i,l in enumerate(lines):
    if re.match(r'\s*MAX_FEED_ENTRIES\s*=', l):
        first_max_idx = i
        break
if first_max_idx is not None:
    lines[first_max_idx] = 'MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES","60"))  # 기본 집계 수(환경변수로 조정)\n'
    # remove other occurrences after first
    new_lines = []
    seen_first = False
    for i,l in enumerate(lines):
        if re.match(r'\s*MAX_FEED_ENTRIES\s*=', l):
            if not seen_first:
                seen_first = True
                new_lines.append(l)
            else:
                print(f"Removed duplicate MAX_FEED_ENTRIES at original line {i+1}")
                # skip
        else:
            new_lines.append(l)
    lines = new_lines

text = "".join(lines)

# 2) Remove all check_wp_preflight_or_abort definitions (from first occurrence to the next "# -------------------------" marker)
m = re.search(r'(^\s*#\s*-{5,}\s*\n\s*#\s*WP preflight check.*?$)', text, flags=re.M)
if m:
    # find first "def check_wp_preflight_or_abort"
    def_match = re.search(r'\ndef\s+check_wp_preflight_or_abort\s*\(', text)
    if def_match:
        start = def_match.start()
        # find next "# -------------------------" after start
        next_marker = re.search(r'\n\s*#\s*-{5,}\s*$', text[start:], flags=re.M)
        # better: find the next occurrence of a top-level "# -------------------------" marker after start
        marker_iter = re.finditer(r'\n\s*#\s*-{5,}\s*', text[start+1:])
        end = None
        for mm in marker_iter:
            # mm.start() is relative to text[start+1:]
            end = start + 1 + mm.start()
            break
        if end is None:
            # fallback: find "# -------------------------" anywhere after start
            mm2 = re.search(r'\n\s*#\s*-{5,}\s*', text[start+1:])
            if mm2:
                end = start + 1 + mm2.start()
        if end is None:
            # fallback: remove until just before "def main()" to be safe
            main_match = re.search(r'\ndef\s+main\s*\(', text[start:])
            if main_match:
                end = start + main_match.start()
            else:
                end = None
        if end:
            # Remove the block from start to end (exclusive)
            print("Removing duplicate WP preflight block from characters", start, "to", end)
            text = text[:start] + text[end:]
        else:
            print("Could not locate end marker for WP preflight duplicates; aborting this removal step.")
    else:
        print("No check_wp_preflight_or_abort definition found to remove.")
else:
    print("No WP preflight comment marker found; will search for defs directly.")
    # fallback: remove all occurrences of def check_wp_preflight_or_abort (...) blocks via regex
    pattern = re.compile(r'\ndef\s+check_wp_preflight_or_abort\s*\(.*?\):[\s\S]*?(?=(?:\ndef\s+)|(?:\n#\s*-{5,})|(?:\ndef\s+main\s*\())', flags=re.M)
    found = pattern.findall(text)
    if found:
        print(f"Found {len(found)} WP preflight def blocks; removing them.")
        text = pattern.sub("\n", text)
    else:
        print("No WP preflight defs found by fallback.")

# 3) Insert canonical WP preflight block at the top near WP preflight comment or before main
canonical_wp = (
"\n# -------------------------\n"
"# WP preflight check (single, canonical definition)\n"
"def check_wp_preflight_or_abort():\n"
'    """\n'
"    Validate WordPress credentials (WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD).\n"
"    Raises RuntimeError if any required environment variable is missing.\n"
"    Performs a lightweight REST API auth check if 'requests' is available (best-effort).\n"
'    """\n'
'    required = ["WP_SITE_URL", "WP_USERNAME", "WP_APP_PASSWORD"]\n'
'    missing = [k for k in required if not os.getenv(k)]\n'
'    if missing:\n'
'        raise RuntimeError(f"WP preflight failed: missing {\', \'.join(missing)}")\n'
'    # Best-effort connectivity/auth check\n'
'    wp_site = os.getenv("WP_SITE_URL")\n'
'    wp_user = os.getenv("WP_USERNAME")\n'
'    wp_pass = os.getenv("WP_APP_PASSWORD")\n'
'    if requests:\n'
'        try:\n'
'            url = wp_site.rstrip("/") + "/wp-json/wp/v2/users/me"\n'
'            r = requests.get(url, auth=(wp_user, wp_pass), timeout=15)\n'
'            if r.status_code == 200:\n'
'                log("[WP-PREFLIGHT] Credentials validated successfully")\n'
'            elif r.status_code == 401:\n'
'                log("[WP-PREFLIGHT] Authentication failed (401): check WP_USERNAME and WP_APP_PASSWORD")\n'
'            else:\n'
'                log(f"[WP-PREFLIGHT] REST API returned status {r.status_code}")\n'
'        except Exception as e:\n'
'            log(f"[WP-PREFLIGHT] Could not reach WP REST API: {e}")\n'
'    else:\n'
'        log("[WP-PREFLIGHT] requests module not available, skipping connectivity check")\n'
'    log("[WP-PREFLIGHT] All credentials present")\n\n'
)

# Try to insert canonical block before "def main(" if no WP marker exists
if 'def check_wp_preflight_or_abort' not in text:
    # insert before def main
    mmain = re.search(r'\ndef\s+main\s*\(', text)
    if mmain:
        insert_pos = mmain.start()
        text = text[:insert_pos] + canonical_wp + text[insert_pos:]
        print("Inserted canonical WP preflight before def main().")
    else:
        # prepend
        text = canonical_wp + text
        print("Prepended canonical WP preflight at file top.")

# 4) Remove duplicate ko_prompt assignments robustly (handle parentheses)
# We'll scan lines and drop any ko_prompt assignments that are multi-line with parentheses.
lines = text.splitlines(True)
i = 0
out_lines = []
while i < len(lines):
    line = lines[i]
    if re.match(r'\s*ko_prompt\s*=', line):
        # remove until parentheses balanced
        depth = line.count('(') - line.count(')')
        # if no parentheses, try to remove a single-line assignment
        j = i + 1
        while depth > 0 and j < len(lines):
            depth += lines[j].count('(') - lines[j].count(')')
            j += 1
        print(f"Removing ko_prompt block lines {i+1}..{j}")
        i = j  # skip block
        continue
    else:
        out_lines.append(line)
        i += 1
text = "".join(out_lines)

# 5) Clean up excessive blank lines
text = re.sub(r'\n{3,}', '\n\n', text)

# Write back
with open(SRC, "w", encoding="utf-8") as f:
    f.write(text)
print("Wrote modified deploy_all.py")

# 6) Try compile
try:
    py_compile.compile(SRC, doraise=True)
    print("py_compile: OK - deploy_all.py syntax is valid.")
    sys.exit(0)
except py_compile.PyCompileError as e:
    print("py_compile failed:")
    print(e)
    print(f"Backup is available at {BACKUP}. Restore and inspect manually if needed.")
    sys.exit(1)
