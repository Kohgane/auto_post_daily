#!/usr/bin/env python3
# Repair helper for deploy_all.py
# Usage: python3 repair_deploy_all.py
import re, sys, os, shutil, py_compile

SRC = "deploy_all.py"
BACKUP = SRC + ".bak"

if not os.path.exists(SRC):
    print("Error: deploy_all.py not found in current directory.")
    sys.exit(2)

# Read original
with open(SRC, "r", encoding="utf-8") as f:
    orig = f.read()

# Backup
shutil.copyfile(SRC, BACKUP)
print(f"Backup written to {BACKUP}")

s = orig

# 1) Normalize MAX_FEED_ENTRIES: keep first occurrence and set to 60
lines = s.splitlines()
idxs = [i for i,l in enumerate(lines) if l.strip().startswith("MAX_FEED_ENTRIES")]
if len(idxs) > 1:
    first = idxs[0]
    lines[first] = 'MAX_FEED_ENTRIES = int(os.getenv("MAX_FEED_ENTRIES","60"))  # 기본 집계 수(환경변수로 조정)'
    for i in reversed(idxs[1:]):
        print(f"Removing duplicate MAX_FEED_ENTRIES at line {i+1}")
        lines.pop(i)
    s = "\n".join(lines)

# 2) Remove all existing check_wp_preflight_or_abort definitions (any duplicates)
pattern_wp = re.compile(r'def\s+check_wp_preflight_or_abort\s*\(.*?\):[\s\S]*?(?=(?:\ndef\s+)|(?:\n#\s*WP)|(?:\n#\s*-)|\Z)', re.M)
matches = list(pattern_wp.finditer(s))
if matches:
    print(f"Found {len(matches)} check_wp_preflight_or_abort definitions, removing them...")
    s = pattern_wp.sub("\n", s)

# 3) Insert canonical WP preflight block at the WP preflight comment marker if possible,
#    otherwise append near top after the WP preflight comment if that exists.
canonical_wp = '''
# -------------------------
# WP preflight check (single, canonical definition)
def check_wp_preflight_or_abort():
    """
    Validate WordPress credentials (WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD).
    Raises RuntimeError if any required environment variable is missing.
    Performs a lightweight REST API auth check if 'requests' is available (best-effort).
    """
    required = ["WP_SITE_URL", "WP_USERNAME", "WP_APP_PASSWORD"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError(f"WP preflight failed: missing {', '.join(missing)}")
    # Best-effort connectivity/auth check
    wp_site = os.getenv("WP_SITE_URL")
    wp_user = os.getenv("WP_USERNAME")
    wp_pass = os.getenv("WP_APP_PASSWORD")
    if requests:
        try:
            url = wp_site.rstrip("/") + "/wp-json/wp/v2/users/me"
            r = requests.get(url, auth=(wp_user, wp_pass), timeout=15)
            if r.status_code == 200:
                log("[WP-PREFLIGHT] Credentials validated successfully")
            elif r.status_code == 401:
                log("[WP-PREFLIGHT] Authentication failed (401): check WP_USERNAME and WP_APP_PASSWORD")
            else:
                log(f"[WP-PREFLIGHT] REST API returned status {r.status_code}")
        except Exception as e:
            log(f"[WP-PREFLIGHT] Could not reach WP REST API: {e}")
    else:
        log("[WP-PREFLIGHT] requests module not available, skipping connectivity check")
    log("[WP-PREFLIGHT] All credentials present")
'''
# Try to locate WP preflight comment marker
marker = re.search(r'#\s*-{5,}\s*\n#\s*WP preflight check', s)
if marker:
    # find position to insert: after the marker line block end
    insert_pos = marker.start()
    # find next " # -------------------------" after marker to replace region between markers
    next_marker = re.search(r'\n#\s*-{5,}', s[marker.end():])
    if next_marker:
        # replace from marker.start() up to marker.end()+next_marker.start() with marker header + canonical
        start = marker.start()
        end = marker.end() + next_marker.start()
        s = s[:start] + '# -------------------------\n# WP preflight check\n' + canonical_wp + s[end:]
        print("Inserted canonical WP preflight block at existing marker.")
    else:
        # No next marker, insert canonical after marker
        pos = marker.end()
        s = s[:pos] + canonical_wp + s[pos:]
        print("Inserted canonical WP preflight block after marker (no closing marker found).")
else:
    # Fallback: append canonical near start after imports
    import_marker = re.search(r'from slugify import slugify', s)
    if import_marker:
        pos = import_marker.end()
        s = s[:pos] + "\n\n" + canonical_wp + s[pos:]
        print("No WP marker found; appended canonical WP preflight after imports.")
    else:
        s = canonical_wp + s
        print("No imports found; prepended canonical WP preflight at file top.")

# 4) Remove duplicated ko_prompt assignments
# Remove any block that starts with ko_prompt = ( ... ) including multiline parentheses
ko_pattern = re.compile(r'ko_prompt\s*=\s*\(\s*[\s\S]*?\)\s*', re.M)
kore_matches = ko_pattern.findall(s)
if kore_matches:
    print(f"Found {len(kore_matches)} ko_prompt assignments, removing them...")
    s = ko_pattern.sub("\n", s)

# 5) Insert canonical ko_prompt after the first en_raw assignment
# Find the first occurrence of a line that sets en_raw =
en_raw_match = re.search(r'(^\s*en_raw\s*=.*?$)', s, flags=re.M)
canonical_ko = '''
# 한글 변환/요약/결론용 단일 프롬프트 (en_raw 존재 시에만 사용)
ko_prompt = (
    "Translate & rewrite the following English article into very natural, friendly Korean blog style (~해요). "
    "Structure the output as follows:\\n"
    "1. Translation: A natural Korean translation of the article in HTML paragraphs (<p>...</p>).\\n"
    "2. 요약 (Summary): A section titled \\\"<h3>📝 요약</h3>\\\" containing bullet points formatted as <ul><li>...</li></ul>.\\n"
    "3. 결론 (Conclusion): A section titled \\\"<h3>💡 결론</h3>\\\" with a short concluding paragraph.\\n"
    "Tone should remain friendly (~해요). Output only HTML fragments (paragraphs/headings). EN_START\\n"
    + en_raw[:32000]
    + "\\nEN_END"
)
'''
if en_raw_match:
    # insert after the en_raw line
    insert_pos = en_raw_match.end()
    s = s[:insert_pos] + canonical_ko + s[insert_pos:]
    print("Inserted canonical ko_prompt after first en_raw assignment.")
else:
    # fallback: append at end
    s = s + "\n" + canonical_ko
    print("No en_raw assignment found; appended canonical ko_prompt at file end (fallback).")

# 6) Clean up excessive blank lines
s = re.sub(r'\n{3,}', '\n\n', s)

# Write back
with open(SRC, "w", encoding="utf-8") as f:
    f.write(s)
print("deploy_all.py updated. Running python -m py_compile to verify syntax...")

# 7) Try compile
try:
    py_compile.compile(SRC, doraise=True)
    print("py_compile: OK - deploy_all.py syntax is valid.")
    sys.exit(0)
except py_compile.PyCompileError as e:
    print("py_compile failed:")
    print(e)
    print(f"Backup is available at {BACKUP}. Restore and inspect manually.")
    sys.exit(1)
