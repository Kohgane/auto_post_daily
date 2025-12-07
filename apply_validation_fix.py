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
