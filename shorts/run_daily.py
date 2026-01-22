#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Daily Shorts Pipeline - High Quality Only"""

import os, sys, time, hmac, hashlib, requests, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))


class Config:
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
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

def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)

def send_telegram(message: str, success: bool = True) -> None:
    global _telegram_sent
    if _telegram_sent:
        return
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    try:
        logs = [l for l in _log_buffer if any(k in l for k in ["[RUNWAY]","[POLLO]","[LUMA]","[REPLICATE]","[SUCCESS]","[FAILED]","[DONE]","error","Error"])][-15:]
        if logs:
            message += f"\n\n📋 로그:\n<code>{chr(10).join(logs)[:1500]}</code>"
        requests.post(f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}", "parse_mode": "HTML"}, timeout=10)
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
            r = requests.post(f"https://api-gateway.coupang.com{path}",
                json={"coupangUrls": [f"https://www.coupang.com/np/search?q={encoded}"]},
                headers={"Authorization": f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={dt}, signature={sig}", "Content-Type": "application/json"}, timeout=10)
            if r.status_code == 200 and r.json().get("data"):
                log("[COUPANG] ✓")
                return r.json()["data"][0].get("shortenUrl", f"https://www.coupang.com/np/search?q={encoded}")
        except: 
            pass
        return f"https://www.coupang.com/np/search?q={encoded}"

    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PA_PARTNER_TAG}" if Config.AMAZON_PA_PARTNER_TAG else f"https://www.amazon.com/s?k={encoded}"

    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        return f"https://search.shopping.naver.com/search/all? query={urllib.parse.quote(keyword)}"

    @classmethod
    def generate_all(cls, name: str) -> Dict[str, str]:
        return {"coupang": cls.generate_coupang_link(name), "amazon": cls.generate_amazon_link(name), "naver": cls.generate_naver_link(name)}


def download_video(url: str, path: str, svc: str) -> bool:
    try:
        log(f"[{svc}] Downloading...")
        r = requests.get(url, timeout=300, stream=True)
        r.raise_for_status()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
        size = Path(path).stat().st_size
        log(f"[{svc}] {size/1024/1024:.2f} MB")
        return size > 50000
    except Exception as e: 
        log(f"[{svc}] Download error: {e}")
        return False


PROMPT = "Cinematic commercial, premium product showcase in dark studio. ARRI camera, anamorphic lens, shallow DOF, dramatic lighting, slow motion reveal. NO TEXT. Pure visual."


class RunwayClient:
    """Runway API - Text to Video (올바른 파라미터)"""
    
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY
        self.url = "https://api.dev.runwayml.com/v1"
        self.headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "X-Runway-Version": "2024-11-06"
        }

    def generate(self, prompt: str, out:  str) -> bool:
        if not self.key:
            log("[RUNWAY] Not configured")
            return False
        log("[RUNWAY] Starting...")
        
        # SDK 사용
        try:
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.key
            client = RunwayML()
            
            # Text to Video 모델들과 올바른 duration
            models = [
                ("veo3.1", 8),
                ("veo3.1_fast", 8),
                ("veo3", 8),
            ]
            
            for model, duration in models:
                log(f"[RUNWAY] SDK {model} (duration={duration})")
                try:
                    task = client.text_to_video.create(
                        model=model,
                        prompt_text=prompt[:1000],
                        ratio="720:1280",  # 세로 영상
                        duration=duration
                    )
                    log("[RUNWAY] Task created, waiting...")
                    result = task.wait_for_task_output()
                    
                    if result: 
                        url = result.get("output", result.get("url")) if isinstance(result, dict) else result
                        if isinstance(url, list):
                            url = url[0]
                        if url and download_video(url, out, "RUNWAY"):
                            return True
                except Exception as e:
                    error_msg = str(e)[:150]
                    log(f"[RUNWAY] {model}: {error_msg}")
                    # 크레딧 부족이면 다음 모델 시도 안 함
                    if "credits" in error_msg.lower() or "402" in error_msg: 
                        log("[RUNWAY] Credits issue, stopping")
                        break
                    continue
        except ImportError:
            log("[RUNWAY] SDK not installed, trying REST...")
        except Exception as e:
            log(f"[RUNWAY] SDK error: {e}")
        
        # REST API fallback
        log("[RUNWAY] Trying REST API...")
        models = [
            ("veo3.1", 8),
            ("veo3.1_fast", 8),
            ("veo3", 8),
        ]
        
        for model, duration in models:
            try: 
                log(f"[RUNWAY] REST {model}")
                r = requests.post(
                    f"{self.url}/text_to_video",
                    headers=self.headers,
                    json={
                        "model": model,
                        "promptText": prompt[:1000],
                        "ratio": "720:1280",
                        "duration": duration
                    },
                    timeout=60
                )
                log(f"[RUNWAY] Response: {r.status_code}")
                
                if r.status_code in [200, 201]:
                    task_id = r.json().get("id")
                    if task_id and self._wait(task_id, out):
                        return True
                elif r.status_code == 402:
                    log("[RUNWAY] Credits issue")
                    break
                elif r.status_code == 403:
                    log(f"[RUNWAY] Model not available: {model}")
                    continue
                else:
                    log(f"[RUNWAY] Error: {r.text[:150]}")
            except Exception as e:
                log(f"[RUNWAY] REST error: {e}")
        
        return False

    def _wait(self, task_id: str, out: str) -> bool:
        log(f"[RUNWAY] Waiting:  {task_id}")
        start = time.time()
        while time.time() - start < 600: 
            try:
                r = requests.get(f"{self.url}/tasks/{task_id}", headers=self.headers, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").upper()
                    log(f"[RUNWAY] {status} ({int(time.time()-start)}s)")
                    if status == "SUCCEEDED":
                        output = data.get("output", [])
                        if output: 
                            url = output[0] if isinstance(output, list) else output
                            return download_video(url, out, "RUNWAY")
                    if status in ["FAILED", "CANCELLED"]:
                        log(f"[RUNWAY] Task {status}")
                        return False
            except: 
                pass
            time.sleep(10)
        log("[RUNWAY] Timeout")
        return False


class PolloClient:
    """Pollo 자체 모델만 사용 (외부 모델은 별도 크레딧 필요)"""
    MODELS = {"pollo/pollo-v2-0":5, "pollo/pollo-v1-5":6}

    def __init__(self):
        self.key = Config.POLLO_API_KEY

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[POLLO] Not configured")
            return False
        log(f"[POLLO] Trying {len(self.MODELS)} models...")
        
        for i, (model, length) in enumerate(self.MODELS.items(), 1):
            log(f"[POLLO] [{i}/{len(self.MODELS)}] {model}")
            try:
                r = requests.post(
                    f"https://pollo.ai/api/platform/generation/{model}",
                    json={"input": {"prompt": prompt[:500], "length": length, "resolution": "1080p", "aspectRatio": "9:16"}},
                    headers={"x-api-key": self.key, "Content-Type": "application/json"},
                    timeout=60
                )
                log(f"[POLLO] {r.status_code}")
                
                if r.status_code == 200:
                    tid = r.json().get("taskId") or r.json().get("id")
                    if tid and self._wait(tid, out):
                        return True
                elif r.status_code in [402, 403]:
                    log("[POLLO] Credits issue")
            except Exception as e:
                log(f"[POLLO] Error: {e}")
        return False

    def _wait(self, tid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"https://pollo.ai/api/platform/task/{tid}", headers={"x-api-key": self.key}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = str(data.get("status", "")).lower()
                    log(f"[POLLO] {status} ({int(time.time()-start)}s)")
                    if status in ["completed", "success", "done", "succeeded"]:
                        url = data.get("output", {}).get("video") or data.get("videoUrl") or data.get("url")
                        if url: 
                            return download_video(url, out, "POLLO")
                    if status in ["failed", "error"]:
                        return False
            except:
                pass
            time.sleep(10)
        return False


class ReplicateClient:
    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt: str, out: str) -> bool:
        if not self.token:
            log("[REPLICATE] Not configured")
            return False
        log("[REPLICATE] Starting...")
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            
            # 작동하는 모델들
            models = [
                ("minimax/video-01", {"prompt": prompt[:500]}),
                ("luma/ray", {"prompt": prompt[:500]}),
            ]
            
            for model, input_params in models:
                try:
                    log(f"[REPLICATE] {model}")
                    output = replicate.run(model, input=input_params)
                    if output:
                        url = output if isinstance(output, str) else (output[0] if isinstance(output, list) else None)
                        if url and download_video(url, out, "REPLICATE"):
                            return True
                except Exception as e:
                    log(f"[REPLICATE] {str(e)[:80]}")
        except ImportError:
            log("[REPLICATE] Not installed")
        return False


class LumaClient: 
    """Luma AI - 올바른 모델명"""
    
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[LUMA] Not configured")
            return False
        log("[LUMA] Starting...")
        
        # 올바른 모델명들
        models = ["ray-2", "ray-flash-2", "ray-1-6"]
        
        for model in models:
            try:
                log(f"[LUMA] Model: {model}")
                r = requests.post(
                    f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                    json={"model": model, "prompt": prompt[:500], "aspect_ratio": "9:16", "loop": False},
                    timeout=60
                )
                log(f"[LUMA] {r.status_code}")
                
                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, out):
                        return True
                elif r.status_code == 402:
                    log("[LUMA] Credits issue")
                    break
                else:
                    log(f"[LUMA] {r.text[:100]}")
            except Exception as e:
                log(f"[LUMA] Error: {e}")
        return False

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.url}/generations/{gid}", headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    state = data.get("state", "")
                    log(f"[LUMA] {state} ({int(time.time()-start)}s)")
                    if state == "completed":
                        url = data.get("assets", {}).get("video")
                        if url:
                            return download_video(url, out, "LUMA")
                    if state == "failed":
                        log(f"[LUMA] Failed: {data.get('failure_reason')}")
                        return False
            except:
                pass
            time.sleep(10)
        return False


class VideoGenerator:
    def __init__(self):
        self.services:  List[Tuple[str, Any]] = []
        if Config.RUNWAY_API_KEY:
            self.services.append(("Runway", RunwayClient()))
            log("[INIT] Runway ✓")
        if Config.POLLO_API_KEY: 
            self.services.append(("Pollo", PolloClient()))
            log("[INIT] Pollo ✓")
        if Config.REPLICATE_API_TOKEN:
            self.services.append(("Replicate", ReplicateClient()))
            log("[INIT] Replicate ✓")
        if Config.LUMA_API_KEY:
            self.services.append(("Luma", LumaClient()))
            log("[INIT] Luma ✓")
        log(f"[INIT] {len(self.services)} services")

    def generate(self, prompt: str, out: str) -> Tuple[bool, str]:
        for name, client in self.services:
            log(f"\n{'='*30}\n[GEN] {name}\n{'='*30}")
            try:
                if client.generate(prompt, out):
                    return True, name
            except Exception as e: 
                log(f"[GEN] {name}: {e}")
        return False, "None"


def main():
    log(f"{'='*40}\n[SHORTS] {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")

    try:
        log("\n[1] Product...")
        try:
            from shorts.ai_storyline_generator import AIStorylineGenerator
            product = AIStorylineGenerator().generate_daily_product_topic()
        except: 
            product = {"product_name": "스마트 라이프", "tagline": "더 나은 내일", "emotional_hook": "혁신"}
        name = product.get('product_name', '스마트 제품')
        log(f"[STORY] {name}")

        log("\n[2] Generate...")
        success, svc = VideoGenerator().generate(PROMPT, out)

        if not success:
            send_telegram(f"❌ 영상 생성 실패\n\n📦 {name}\n💡 모든 AI 서비스 실패", False)
            return False

        log(f"\n[SUCCESS] {svc}")

        if not Path(out).exists() or Path(out).stat().st_size < 50000:
            raise Exception("Invalid video")

        log("\n[3] Links...")
        links = AffiliateLinkGenerator.generate_all(name)

        log("\n[4] Upload...")
        title = f"{name} - {product.get('tagline', '')}"[:100]
        desc = f"""{product.get('emotional_hook', '')}

✨ {name}

🛒 구매 링크: 

📦 쿠팡: 
{links['coupang']}

🌐 아마존:
{links['amazon']}

🔍 네이버:
{links['naver']}

#shorts #추천 #꿀템"""

        try:
            from shorts.youtube_uploader import upload_video
            vid = upload_video(file_path=out, title=title, description=desc, privacy=Config.YOUTUBE_PRIVACY)
            url = f"https://youtube.com/shorts/{vid}"
            log(f"\n[DONE] ✅ {url}")
            send_telegram(f"🎬 업로드 완료!\n\n📦 {name}\n🎥 {svc}\n🔗 {url}", True)
        except Exception as e:
            log(f"[UPLOAD] Error: {e}")
            send_telegram(f"영상 생성 완료, 업로드 실패\n\n🎥 {svc}\n❌ {str(e)[:100]}", False)

        return True
    except Exception as e:
        log(f"\n[FAILED] {e}")
        send_telegram(f"실패: {str(e)[:200]}", False)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
