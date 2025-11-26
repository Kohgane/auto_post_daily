# Save as wp_debug_helpers.py and run: python wp_debug_helpers.py
import os, requests, sys, json

WP_SITE = os.getenv("WP_SITE_URL")
WP_USER = os.getenv("WP_USERNAME")
WP_PASS = os.getenv("WP_APP_PASSWORD")

if not WP_SITE or not WP_USER or not WP_PASS:
    print("Set WP_SITE_URL, WP_USERNAME, WP_APP_PASSWORD env vars and re-run.")
    sys.exit(1)

def check_rest():
    url = WP_SITE.rstrip("/") + "/wp-json"
    print("GET", url)
    try:
        r = requests.get(url, timeout=15)
        print("status:", r.status_code)
        print("headers:", dict(r.headers))
        print("text snippet:", r.text[:800])
    except Exception as e:
        print("request error:", e)

def auth_test_post():
    url = WP_SITE.rstrip("/") + "/wp-json/wp/v2/posts"
    payload = {"title":"debug post auth test","content":"debug content","status":"draft"}
    print("POST", url)
    try:
        r = requests.post(url, auth=(WP_USER, WP_PASS), json=payload, timeout=30)
        print("status:", r.status_code)
        try:
            print("json:", json.dumps(r.json(), indent=2) )
        except Exception:
            print("text snippet:", r.text[:2000])
    except Exception as e:
        print("request error:", e)

def media_upload_test():
    # creates a small 1x1 PNG in memory and tries upload
    url = WP_SITE.rstrip("/") + "/wp-json/wp/v2/media"
    png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\nIDAT\x08\xd7c\xf8\x0f\x00\x01\x01\x01\x00\x18\xdd\x02\x9b\x00\x00\x00\x00IEND\xaeB`\x82'
    headers = {
        'Content-Disposition': 'attachment; filename="debug.png"',
        'Content-Type': 'image/png'
    }
    print("POST media", url)
    try:
        r = requests.post(url, auth=(WP_USER, WP_PASS), headers=headers, data=png, timeout=30)
        print("status:", r.status_code)
        try:
            print("json:", json.dumps(r.json(), indent=2))
        except Exception:
            print("text snippet:", r.text[:2000])
    except Exception as e:
        print("request error:", e)

if __name__ == "__main__":
    check_rest()
    print("\n--- AUTH TEST POST ---")
    auth_test_post()
    print("\n--- MEDIA UPLOAD TEST ---")
    media_upload_test()
