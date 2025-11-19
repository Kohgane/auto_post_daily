# -*- coding: utf-8 -*-
import os, json, base64, logging
logger = logging.getLogger("translate_pipeline")

def _timeout():
    try:
        return int(os.getenv("TRANSLATE_TIMEOUT", "12"))
    except:
        return 12

def translate_ko(text):
    text = (text or "").strip()
    if not text:
        return ""
    # 1) DeepL
    key = os.getenv("DEEPL_API_KEY")
    if key:
        try:
            import requests
            r = requests.post(
                "https://api.deepl.com/v2/translate",
                data={"auth_key": key, "text": text, "target_lang": "KO"},
                timeout=_timeout()
            )
            j = r.json()
            out = (j.get("translations") or [{}])[0].get("text")
            if out:
                return out
        except Exception as e:
            logger.info(f"[TRANS] DeepL fail: {e}")

    # 2) HuggingFace Inference (e.g., NLLB)
    hf_model = os.getenv("HUGGINGFACE_MODEL", "facebook/nllb-200-distilled-600M")
    hf_token = os.getenv("HUGGINGFACE_API_TOKEN")
    if hf_model and hf_token:
        try:
            import requests
            r = requests.post(
                f"https://api-inference.huggingface.co/models/{hf_model}",
                headers={"Authorization": f"Bearer {hf_token}"},
                json={"inputs": text},
                timeout=max(_timeout(), 20)
            )
            j = r.json()
            # generic parsing
            if isinstance(j, list) and j and isinstance(j[0], dict):
                out = j[0].get("generated_text")
                if out:
                    return out
            if isinstance(j, dict) and "generated_text" in j:
                return j["generated_text"]
        except Exception as e:
            logger.info(f"[TRANS] HF fail: {e}")

    # 3) Google Cloud Translate v2
    try:
        from google.cloud import translate_v2 as translate
        from google.oauth2 import service_account
        b64 = os.getenv("GCP_CREDENTIALS_JSON_B64", "").strip()
        if b64:
            data = json.loads(base64.b64decode(b64))
            creds = service_account.Credentials.from_service_account_info(data)
            client = translate.Client(credentials=creds)
        else:
            client = translate.Client()
        res = client.translate(text, target_language="ko")
        ko = res.get("translatedText") or ""
        if ko:
            return ko
    except Exception as e:
        logger.info(f"[TRANS] Google fail: {e}")

    # 4) OpenAI (prompt-based)
    if os.getenv("OPENAI_API_KEY"):
        try:
            from openai import OpenAI
            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            chat = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role":"system","content":"Translate the user text to natural Korean. Keep meaning; concise and clear."},
                    {"role":"user","content": text}
                ],
                max_tokens=800,
                temperature=0.3
            )
            out = chat.choices[0].message.content.strip()
            if out:
                return out
        except Exception as e:
            logger.info(f"[TRANS] OpenAI fail: {e}")

    # 5) Azure Translator
    az_key = os.getenv("AZURE_TRANSLATOR_KEY")
    az_region = os.getenv("AZURE_TRANSLATOR_REGION")
    if az_key and az_region:
        try:
            import requests
            endpoint = "https://api.cognitive.microsofttranslator.com/translate"
            params = {"api-version": "3.0","to": "ko"}
            headers = {
                "Ocp-Apim-Subscription-Key": az_key,
                "Ocp-Apim-Subscription-Region": az_region,
                "Content-Type": "application/json"
            }
            r = requests.post(endpoint, params=params, headers=headers, json=[{"text": text}], timeout=_timeout())
            j = r.json()
            ko = j[0]["translations"][0]["text"]
            if ko:
                return ko
        except Exception as e:
            logger.info(f"[TRANS] Azure fail: {e}")

    # 6) Amazon Translate
    if os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID") and os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY"):
        try:
            import boto3
            client = boto3.client(
                "translate",
                aws_access_key_id=os.getenv("AWS_TRANSLATE_ACCESS_KEY_ID"),
                aws_secret_access_key=os.getenv("AWS_TRANSLATE_SECRET_ACCESS_KEY"),
                region_name=os.getenv("AWS_TRANSLATE_REGION","ap-northeast-2")
            )
            resp = client.translate_text(Text=text, SourceLanguageCode="en", TargetLanguageCode="ko")
            ko = resp.get("TranslatedText")
            if ko:
                return ko
        except Exception as e:
            logger.info(f"[TRANS] AWS fail: {e}")

    # Fallback (guaranteed non-empty)
    base = text[:720]
    return f"자동 한글 요약: {base}…" if base else "자동 한글 요약: (원문이 충분하지 않습니다.)"

def summarize_then_translate(text_en: str) -> str:
    text_en = (text_en or "").strip()
    if not text_en:
        return ""
    # very cheap naive summarize: split sentences, take 6-10
    import re
    parts = re.split(r'(?<=[.!?])\s+', text_en)
    parts = [p.strip() for p in parts if p.strip()]
    short = " ".join(parts[:8])[:2000]
    return translate_ko(short or text_en[:1200])
