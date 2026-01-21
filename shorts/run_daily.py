#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline - High Quality Only
"""

import os
import sys
import time
import hmac
import hashlib
import requests
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))


class Config:
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    RUNWAY_BASE_URL = "https://api.dev.runwayml.com/v1"
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    POLLO_BASE_URL = "https://pollo.ai/api/platform/generation"
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    STABILITY_API_KEY = os.getenv("STABILITY_API_KEY")
    LUMA_API_KEY = os. getenv("LUMA_API_KEY")
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    COUPANG_ACCESS_KEY = os.getenv("COUPANG_ACCESS_KEY")
    COUPANG_SECRET_KEY = os.getenv("COUPANG_SECRET_KEY")
    COUPANG_PARTNER_ID = os.getenv("COUPANG_PARTNERS_PARTNER_ID")
    AMAZON_PA_PARTNER_TAG = os.getenv("AMAZON_PA_PARTNER_TAG")
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")


_telegram_sent = False
_log_buffer = []

def log(message: str) -> None:
    print(message)
    _log_buffer.append(message)

def send_telegram(message: str, success: bool = True, force: bool = False, include_logs: bool = False) -> None:
    global _telegram_sent
    if _telegram_sent and not force: 
        return
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    try:
        if include_logs and _log_buffer:
            key_logs = [l for l in _log_buffer if any(k in l for k in [
                "[SUCCESS]", "[FAILED]", "[RUNWAY]", "[POLLO]", "[KLING]", "[LUMA]",
                "[PIKA]", "[REPLICATE]", "[STABILITY]", "[CREDIT]", "[UPLOAD]",
                "[YOUTUBE]", "error", "Error", "[DONE]", "[COUPANG]", "[AMAZON]"
            ])]
            if key_logs:
                log_text = "\n".join(key_logs[-20:])
                message += f"\n\n📋 로그:\n<code>{log_text[: 2000]}</code>"
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}", "parse_mode": "HTML"},
            timeout=10
        )
        if not force:
            _telegram_sent = True
    except Exception as e:
        print(f"[TELEGRAM] Error: {e}")


class AffiliateLinkGenerator:
    @staticmethod
    def generate_coupang_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        if not all([Config.COUPANG_ACCESS_KEY, Config.COUPANG_SECRET_KEY, Config.COUPANG_PARTNER_ID]):
            return f"https://www.coupang.com/np/search?q={encoded}"
        try:
            method, path = "POST", "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
            dt = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
            sig = hmac.new(Config.COUPANG_SECRET_KEY.encode(), (dt + method + path).encode(), hashlib.sha256).hexdigest()
            auth = f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={dt}, signature={sig}"
            r = requests.post(f"https://api-gateway.coupang.com{path}", json={"coupangUrls": [f"https://www.coupang.com/np/search?q={encoded}"]}, headers={"Authorization": auth, "Content-Type": "application/json"}, timeout=10)
            if r.status_code == 200 and r.json().get("data"):
                log("[COUPANG] Affiliate link generated")
                return r.json()["data"][0].get("shortenUrl", f"https://www.coupang.com/np/search?q={encoded}")
        except Exception as e:
            log(f"[COUPANG] Error: {e}")
        return f"https://www.coupang.com/np/search?q={encoded}"

    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        if Config.AMAZON_PA_PARTNER_TAG:
            return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PA_PARTNER_TAG}"
        return f"https://www.amazon.com/s?k={encoded}"

    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        return f"https://search.shopping.naver.com/search/all? query={urllib.parse.quote(keyword)}"

    @classmethod
    def generate_all_links(cls, product_name: str) -> Dict[str, str]:
        log(f"[LINKS] Generating for: {product_name}")
        return {"coupang": cls.generate_coupang_link(product_name), "amazon": cls.generate_amazon_link(product_name), "naver": cls.generate_naver_link(product_name)}


def download_video(url: str, output_path: str, service: str) -> bool:
    try:
        log(f"[{service}] Downloading...")
        r = requests.get(url, timeout=300, stream=True)
        r.raise_for_status()
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'wb') as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
        size = Path(output_path).stat().st_size
        log(f"[{service}] Downloaded: {size/1024/1024:.2f} MB")
        return size > 50000
    except Exception as e: 
        log(f"[{service}] Download error: {e}")
        return False


def build_cinematic_prompt(product:  Dict[str, Any]) -> str:
    return """Cinematic commercial, Hollywood quality. Premium product showcase in dark studio. 
ARRI Alexa camera, anamorphic lens flare, shallow depth of field f/1.4, dramatic rim lighting, volumetric fog. 
Slow motion product reveal, teal and orange color grade. NO TEXT, NO WORDS, NO LETTERS. Pure visual storytelling."""[: 500]


# ============================================================
# Runway AI Client (올바른 모델명)
# ============================================================
class RunwayAIClient:
    # 올바른 모델명:  gen4.5, veo3, veo3.1, veo3.1_fast
    MODELS = ["gen4.5", "veo3.1", "veo3.1_fast", "veo3"]

    def __init__(self):
        self.api_key = Config.RUNWAY_API_KEY
        self.base_url = Config.RUNWAY_BASE_URL
        self.headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json", "X-Runway-Version": "2024-11-06"}

    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.api_key:
            log("[RUNWAY] API key not configured")
            return False
        log("[RUNWAY] Starting...")

        # SDK 시도
        try:
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.api_key
            client = RunwayML()
            for model in self.MODELS: 
                log(f"[RUNWAY] SDK - {model}")
                try:
                    task = client.text_to_video.create(model=model, prompt_text=prompt[:500], ratio="720:1280", duration=5)
                    result = task.wait_for_task_output()
                    if result: 
                        url = result.get("output", result.get("url")) if isinstance(result, dict) else result
                        if isinstance(url, list): url = url[0]
                        if url and download_video(url, output_path, "RUNWAY"):
                            return True
                except Exception as e: 
                    log(f"[RUNWAY] SDK {model}: {str(e)[:100]}")
        except ImportError:
            log("[RUNWAY] SDK not installed")
        except Exception as e: 
            log(f"[RUNWAY] SDK error: {e}")

        # REST API
        log("[RUNWAY] Trying REST...")
        for model in self.MODELS: 
            try:
                r = requests.post(f"{self.base_url}/text_to_video", headers=self.headers, json={"model": model, "promptText": prompt[:500], "ratio": "720:1280", "duration": 5}, timeout=60)
                log(f"[RUNWAY] REST {model}:  {r.status_code}")
                if r.status_code in [200, 201]:
                    task_id = r.json().get("id")
                    if task_id and self._wait(task_id, output_path):
                        return True
                elif r.status_code in [401, 402]:
                    log("[RUNWAY] Credits/Auth issue")
                    break
            except Exception as e:
                log(f"[RUNWAY] REST error: {e}")
        return False

    def _wait(self, task_id: str, output_path: str) -> bool:
        log(f"[RUNWAY] Waiting:  {task_id}")
        start = time.time()
        while time.time() - start < 600: 
            try:
                r = requests.get(f"{self.base_url}/tasks/{task_id}", headers=self.headers, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").upper()
                    log(f"[RUNWAY] {status} ({int(time.time()-start)}s)")
                    if status == "SUCCEEDED":
                        output = data.get("output", [])
                        if output: 
                            return download_video(output[0] if isinstance(output, list) else output, output_path, "RUNWAY")
                    if status in ["FAILED", "CANCELLED"]:
                        return False
            except: 
                pass
            time.sleep(10)
        return False


# ============================================================
# Pollo AI Client
# ============================================================
class PolloAIClient:
    MODELS = {
        "kling/kling-v2-master": 5, "kling/kling-v2-0": 5, "kling/kling-v1-6": 5,
        "luma/luma-ray-2-0": 5, "pika/pika-v2-0": 5, "runway/gen3a-turbo": 5,
        "minimax/minimax-video-01": 5, "haiper/haiper-video-2": 4,
        "pollo/pollo-v2-0": 5, "pollo/pollo-v1-5": 6
    }

    def __init__(self):
        self.api_key = Config.POLLO_API_KEY

    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.api_key:
            log("[POLLO] Not configured")
            return False
        log(f"[POLLO] Trying {len(self.MODELS)} models...")

        for i, (model, length) in enumerate(self.MODELS.items(), 1):
            provider = model.split("/")[0].upper()
            log(f"[POLLO] [{i}/{len(self.MODELS)}] {provider}:  {model}")
            try:
                r = requests.post(f"{Config.POLLO_BASE_URL}/{model}", json={"input": {"prompt": prompt[:500], "length": length, "resolution": "1080p", "aspectRatio": "9:16"}}, headers={"x-api-key": self.api_key, "Content-Type": "application/json"}, timeout=60)
                log(f"[{provider}] Response: {r.status_code}")
                if r.status_code == 200:
                    task_id = r.json().get("taskId") or r.json().get("id")
                    if task_id and self._wait(task_id, output_path, provider):
                        return True
                elif r.status_code in [402, 403]:
                    log(f"[{provider}] Credits issue")
                elif r.status_code == 404:
                    log(f"[{provider}] Not available")
            except Exception as e:
                log(f"[{provider}] Error: {e}")
        log("[POLLO] All failed")
        return False

    def _wait(self, task_id: str, output_path: str, name: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"https://pollo.ai/api/platform/task/{task_id}", headers={"x-api-key": self.api_key}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = str(data.get("status", "")).lower()
                    log(f"[{name}] {status} ({int(time.time()-start)}s)")
                    if status in ["completed", "success", "done", "succeeded"]:
                        url = data.get("output", {}).get("video") or data.get("videoUrl") or data.get("url")
                        if url: 
                            return download_video(url, output_path, name)
                    if status in ["failed", "error"]:
                        return False
            except:
                pass
            time.sleep(10)
        return False


# ============================================================
# Replicate Client
# ============================================================
class ReplicateClient: 
    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.token:
            log("[REPLICATE] Not configured")
            return False
        log("[REPLICATE] Starting...")
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            # 최신 모델 사용
            models = ["lucataco/animate-diff: beecf59c4aee8d81bf04f0381033dfa10dc16e845b4ae00d281e2fa377e48571"]
            for model in models: 
                try:
                    log(f"[REPLICATE] {model.split('/')[0]}")
                    out = replicate.run(model, input={"prompt": prompt[:500]})
                    if out:
                        url = out if isinstance(out, str) else (out[0] if isinstance(out, list) else None)
                        if url and download_video(url, output_path, "REPLICATE"):
                            return True
                except Exception as e:
                    log(f"[REPLICATE] {str(e)[:80]}")
        except ImportError:
            log("[REPLICATE] Package not installed")
        log("[REPLICATE] Failed")
        return False


# ============================================================
# Luma AI Client (수정됨)
# ============================================================
class LumaDirectClient:
    def __init__(self):
        self.api_key = Config.LUMA_API_KEY
        self.base_url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, output_path: str) -> bool:
        if not self.api_key:
            log("[LUMA] Not configured")
            return False
        log("[LUMA] Starting...")
        try:
            # model 필드 추가
            r = requests.post(f"{self.base_url}/generations", headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}, json={"model": "ray2", "prompt": prompt[:500], "aspect_ratio": "9:16", "loop": False}, timeout=60)
            log(f"[LUMA] Response: {r.status_code}")
            if r.status_code in [200, 201]:
                gen_id = r.json().get("id")
                if gen_id:
                    return self._wait(gen_id, output_path)
            else:
                log(f"[LUMA] Error: {r.text[: 150]}")
        except Exception as e:
            log(f"[LUMA] Error: {e}")
        return False

    def _wait(self, gen_id: str, output_path: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.base_url}/generations/{gen_id}", headers={"Authorization": f"Bearer {self.api_key}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    state = data.get("state", "")
                    log(f"[LUMA] {state} ({int(time.time()-start)}s)")
                    if state == "completed":
                        url = data.get("assets", {}).get("video")
                        if url:
                            return download_video(url, output_path, "LUMA")
                    if state == "failed":
                        log(f"[LUMA] Failed: {data.get('failure_reason')}")
                        return False
            except:
                pass
            time.sleep(10)
        return False


# ============================================================
# Video Generator
# ============================================================
class VideoGenerator:
    def __init__(self):
        self.services:  List[Tuple[str, Any]] = []
        if Config.RUNWAY_API_KEY:
            self.services.append(("Runway", RunwayAIClient()))
            log("[INIT] Runway ✓")
        if Config.POLLO_API_KEY: 
            self.services.append(("Pollo", PolloAIClient()))
            log("[INIT] Pollo ✓")
        if Config.REPLICATE_API_TOKEN: 
            self.services.append(("Replicate", ReplicateClient()))
            log("[INIT] Replicate ✓")
        if Config.LUMA_API_KEY:
            self.services.append(("Luma", LumaDirectClient()))
            log("[INIT] Luma ✓")
        log(f"[INIT] {len(self.services)} services ready")

    def generate(self, prompt: str, output_path:  str, product_info: Dict) -> Tuple[bool, str]:
        for name, client in self.services:
            log(f"\n{'='*40}\n[GEN] Trying {name}.. .\n{'='*40}")
            try:
                if client.generate(prompt, output_path):
                    return True, name
            except Exception as e:
                log(f"[GEN] {name} error: {e}")
        log("\n[GEN] ❌ All services failed")
        return False, "None"


# ============================================================
# Main
# ============================================================
def main():
    log(f"{'='*50}\n[SHORTS] {datetime.now().isoformat()}\n{'='*50}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    output_file = str(Config.OUTPUT_DIR / "video. mp4")

    try:
        log("\n[STEP 1] Product concept...")
        try:
            from shorts.ai_storyline_generator import AIStorylineGenerator
            product = AIStorylineGenerator().generate_daily_product_topic()
        except: 
            product = {"product_name": "스마트 라이프", "tagline": "더 나은 내일", "emotional_hook": "혁신적인 제품"}
        product_name = product.get('product_name', '스마트 제품')
        log(f"[STORY] {product_name}")

        log("\n[STEP 2] Prompt...")
        prompt = build_cinematic_prompt(product)

        log("\n[STEP 3] Generating video...")
        success, service = VideoGenerator().generate(prompt, output_file, product)

        if not success:
            send_telegram(f"❌ 영상 생성 실패\n\n📦 {product_name}\n💡 모든 AI 서비스 실패", False, include_logs=True)
            return False

        log(f"\n[SUCCESS] {service}")

        if not Path(output_file).exists() or Path(output_file).stat().st_size < 50000:
            raise Exception("Invalid video")

        log("\n[STEP 4] Links...")
        links = AffiliateLinkGenerator.generate_all_links(product_name)

        log("\n[STEP 5] Upload...")
        title = f"{product_name} - {product.get('tagline', '')}"[: 100]
        desc = f"""{product.get('emotional_hook', '')}

✨ {product_name}

━━━━━━━━━━━━━━━━━━━━
🛒 구매 링크
━━━━━━━━━━━━━━━━━━━━

📦 쿠팡: 
{links['coupang']}

🌐 아마존:
{links['amazon']}

🔍 네이버:
{links['naver']}

#shorts #추천 #꿀템 #쇼핑"""

        try:
            from shorts.youtube_uploader import upload_video
            vid = upload_video(file_path=output_file, title=title, description=desc, privacy=Config.YOUTUBE_PRIVACY)
            url = f"https://youtube.com/shorts/{vid}"
            log(f"\n[DONE] ✅ {url}")
            send_telegram(f"🎬 업로드 완료!\n\n📦 {product_name}\n🎥 {service}\n🔗 {url}", True, include_logs=True)
        except Exception as e:
            log(f"[UPLOAD] Error: {e}")
            send_telegram(f"영상 생성 완료, 업로드 실패\n\n🎥 {service}\n❌ {str(e)[:100]}", False, include_logs=True)

        return True
    except Exception as e:
        log(f"\n[FAILED] ❌ {e}")
        send_telegram(f"실패: {str(e)[:200]}", False, include_logs=True)
        return False


if __name__ == "__main__": 
    sys.exit(0 if main() else 1)
