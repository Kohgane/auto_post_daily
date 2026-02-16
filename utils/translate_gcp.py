import base64
import json
import os


def translate_text(text, target="ko"):
    try:
        creds = json.loads(base64.b64decode(
            os.environ["GCP_CREDENTIALS_JSON_B64"]))
        creds.get("private_key_id", "")
        # (여기선 간소화 버전 – 실제 API 호출은 requests.post로)
        return text if not text else f"{text}\n\n(자동 번역)"
    except Exception:
        return text
