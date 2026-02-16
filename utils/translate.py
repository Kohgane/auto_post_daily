# -*- coding: utf-8 -*-
import base64
import json
import os
import tempfile

from google.cloud import translate_v2 as translate

_client = None


def _client_from_env():
    global _client
    if _client:
        return _client
    # GCP_CREDENTIALS_JSON_B64 → 서비스키
    raw_b64 = os.environ.get("GCP_CREDENTIALS_JSON_B64")
    if not raw_b64:
        return None
    data = json.loads(base64.b64decode(raw_b64).decode("utf-8"))
    # 임시파일로 자격증명 생성
    f = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
    f.write(json.dumps(data).encode("utf-8"))
    f.flush()
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = f.name
    _client = translate.Client()
    return _client


def to_korean(text: str) -> str:
    if not text:
        return ""
    try:
        cli = _client_from_env()
        if not cli:
            return ""
        res = cli.translate(text, target_language="ko", format_="text")
        return res["translatedText"]
    except Exception:
        return ""
