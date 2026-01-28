#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v3.9
- Fal.ai 추가
- HuggingFace 추가 (HUGGINGFACE_API_TOKEN)
- Pollo 추가 (POLLO_API_KEY)
- 더 많은 Failover
"""

import os
import sys
import time
import hmac
import hashlib
import requests
import subprocess
import urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Tuple, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))


class Config:
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    STABILITY_API_KEY = os.getenv("STABILITY_API_KEY")
    FAL_KEY = os.getenv("FAL_KEY") or os.getenv("FAL_API_KEY")
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    HUGGINGFACE_API_TOKEN = os.getenv("HUGGINGFACE_API_TOKEN")
    HUGGINGFACE_MODEL = os.getenv("HUGGINGFACE_MODEL", "ali-vilab/text-to-video-ms-1.7b")
    CATEGORY = os.getenv("CATEGORY", "").strip()
    
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    COUPANG_ACCESS_KEY = os.getenv("COUPANG_ACCESS_KEY")
    COUPANG_SECRET_KEY = os.getenv("COUPANG_SECRET_KEY")
    COUPANG_PARTNER_ID = os.getenv("COUPANG_PARTNERS_PARTNER_ID")
    AMAZON_PA_PARTNER_TAG = os.getenv("AMAZON_PA_PARTNER_TAG")
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")


STYLE_PRESETS = {
    "music": {"scenes": ["Premium headphones neon", "Person headphones bliss", "Headphones artistic"]},
    "movie": {"scenes": ["Streaming device TV glow", "Remote screen cinema", "Movie night cozy"]},
    "health": {"scenes": ["Fitness band wrist gym", "Workout tracking sweat", "Stats check smile"]},
    "fitness": {"scenes": ["Fitness tracker athlete", "Running with device", "Post-workout satisfied"]},
    "travel": {"scenes": ["Luggage airport sunrise", "Traveler scenic vista", "Adventure gear"]},
    "coffee": {"scenes": ["Pour over steam rising", "Coffee dripping golden", "Morning sip window"]},
    "book": {"scenes": ["Book cozy blanket tea", "Pages turning soft light", "Reading nook lamp"]},
    "k-beauty": {"scenes": ["Serum bottle glow drop", "Skincare routine mirror", "Glass skin result"]},
    "fashion": {"scenes": ["Bag elegant pedestal", "Styling outfit mirror", "Street style walk"]},
    "default": {"scenes": ["Product reveal premium", "Hands using product", "Beauty shot bokeh"]},
}

_log_buffer = []
_telegram_sent = False


def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)


def send_telegram(message: str, success: bool = True, credits: dict = None) -> None:
    global _telegram_sent
    if _telegram_sent:
        return
    
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        log("[TELEGRAM] Missing credentials")
        return
    
    try:
        if credits:
            message += f"\n\n💳 크레딧: {' | '.join([f'{k}: {v}' for k, v in credits.items()])}"
        
        # 로그 수집 (특수문자 이스케이프)
        important = [l for l in _log_buffer if "dreaming" not in l and "queued" not in l]
        log_text = chr(10).join(important[-35:])[:3500]
        # HTML 특수문자 이스케이프
        log_text = log_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        
        message += f"\n\n📋 로그:\n<code>{log_text}</code>"
        
        full_msg = f"{'✅' if success else '❌'} [Shorts]\n\n{message}"
        
        # 길이 제한
        if len(full_msg) > 4096:
            full_msg = full_msg[:4080] + "...</code>"
        
        log(f"[TELEGRAM] Sending ({len(full_msg)} chars)...")
        
        r = requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": full_msg, "parse_mode": "HTML"},
            timeout=15
        )
        
        if r.status_code == 200:
            _telegram_sent = True
            log("[TELEGRAM] ✓ Sent")
        else:
            log(f"[TELEGRAM] ✗ {r.status_code}: {r.text[:80]}")
            
    except Exception as e:
        log(f"[TELEGRAM] ✗ {e}")

def check_luma_credits() -> Optional[float]:
    if not Config.LUMA_API_KEY: return None
    try:
        r = requests.get("https://api.lumalabs.ai/dream-machine/v1/credits",
            headers={"Authorization": f"Bearer {Config.LUMA_API_KEY}"}, timeout=10)
        if r.status_code == 200:
            b = r.json().get("credit_balance", r.json().get("credits"))
            if b: log(f"[CREDITS] Luma: {b:.2f}"); return float(b)
    except: pass
    return None


def check_stability_credits() -> Optional[float]:
    if not Config.STABILITY_API_KEY: return None
    try:
        r = requests.get("https://api.stability.ai/v1/user/balance",
            headers={"Authorization": f"Bearer {Config.STABILITY_API_KEY}"}, timeout=10)
        if r.status_code == 200:
            b = r.json().get("credits")
            if b: log(f"[CREDITS] Stability: {b:.2f}"); return float(b)
    except: pass
    return None


def check_all_credits() -> dict:
    c = {}
    l = check_luma_credits()
    if l: c["luma"] = round(l, 2)
    s = check_stability_credits()
    if s: c["stability"] = round(s, 2)
    return c


class AffiliateLinkGenerator:
    @staticmethod
    def generate_coupang_link(kw: str) -> str:
        enc = urllib.parse.quote(kw)
        if not all([Config.COUPANG_ACCESS_KEY, Config.COUPANG_SECRET_KEY, Config.COUPANG_PARTNER_ID]):
            return f"https://www.coupang.com/np/search?q={enc}"
        try:
            m, p = "POST", "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
            dt = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
            sig = hmac.new(Config.COUPANG_SECRET_KEY.encode(), (dt+m+p).encode(), hashlib.sha256).hexdigest()
            r = requests.post(f"https://api-gateway.coupang.com{p}",
                json={"coupangUrls": [f"https://www.coupang.com/np/search?q={enc}"]},
                headers={"Authorization": f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={dt}, signature={sig}"}, timeout=10)
            if r.status_code == 200 and r.json().get("data"):
                return r.json()["data"][0].get("shortenUrl", f"https://www.coupang.com/np/search?q={enc}")
        except: pass
        return f"https://www.coupang.com/np/search?q={enc}"

    @staticmethod
    def generate_amazon_link(kw: str) -> str:
        enc = urllib.parse.quote(kw)
        tag = Config.AMAZON_PA_PARTNER_TAG
        return f"https://www.amazon.com/s?k={enc}&tag={tag}" if tag else f"https://www.amazon.com/s?k={enc}"

    @staticmethod
    def generate_naver_link(kw: str) -> str:
        return f"https://search.shopping.naver.com/search/all?query={urllib.parse.quote(kw)}"

    @classmethod
    def generate_all(cls, kw: str) -> Dict[str, str]:
        return {"coupang": cls.generate_coupang_link(kw), "amazon": cls.generate_amazon_link(kw), "naver": cls.generate_naver_link(kw)}


def download_video(url: str, path: str, svc: str) -> bool:
    try:
        log(f"[{svc}] Downloading...")
        r = requests.get(url, timeout=300, stream=True)
        r.raise_for_status()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as f:
            for chunk in r.iter_content(8192): f.write(chunk)
        size = Path(path).stat().st_size
        log(f"[{svc}] Downloaded {size/1024/1024:.2f} MB")
        return size > 50000
    except Exception as e:
        log(f"[{svc}] Download error: {e}")
        return False


def save_video_direct(data: bytes, path: str, svc: str) -> bool:
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
        size = len(data)
        log(f"[{svc}] Saved {size/1024/1024:.2f} MB")
        return size > 50000
    except Exception as e:
        log(f"[{svc}] Save error: {e}")
        return False


def get_style_preset(topic: str) -> dict:
    tk = topic.lower().replace(" ", "-")
    return STYLE_PRESETS.get(tk, STYLE_PRESETS["default"])


# ============================================================
# Video Clients
# ============================================================

class PolloClient:
    """Pollo AI - Video Generation (Pollo 2.0)"""
    def __init__(self):
        self.key = Config.POLLO_API_KEY
        self.base_url = "https://pollo.ai/api/platform"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[POLLO] No API key")
            return False
        
        log("[POLLO] Starting...")
        
        try:
            # Pollo 2.0 Text-to-Video
            log("[POLLO] Creating video (Pollo 2.0)...")
            
            r = requests.post(
                f"{self.base_url}/generation/pollo/pollo-v2-0",
                headers={
                    "x-api-key": self.key,
                    "Content-Type": "application/json"
                },
                json={
                    "input": {
                        "prompt": prompt[:500],
                        "seed": 42,
                        "generateAudio": False,
                        "length": 5,
                        "resolution": "720p"
                    }
                },
                timeout=60
            )
            
            log(f"[POLLO] Response: {r.status_code}")
            
            if r.status_code == 200:
                data = r.json()
                task_id = data.get("taskId")
                status = data.get("status")
                
                log(f"[POLLO] Task: {task_id}, Status: {status}")
                
                if task_id:
                    return self._wait(task_id, out)
            else:
                log(f"[POLLO] Error: {r.text[:100]}")
                
        except Exception as e:
            log(f"[POLLO] Error: {e}")
        
        return False

    def _wait(self, task_id: str, out: str) -> bool:
        start = time.time()
        
        while time.time() - start < 600:
            try:
                # Task 상태 확인
                r = requests.get(
                    f"{self.base_url}/task/{task_id}",
                    headers={"x-api-key": self.key},
                    timeout=30
                )
                
                elapsed = int(time.time() - start)
                
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").lower()
                    
                    log(f"[POLLO] {status} ({elapsed}s)")
                    
                    if status in ["completed", "success", "done", "finished"]:
                        # 비디오 URL 찾기
                        video_url = (
                            data.get("output", {}).get("video") or
                            data.get("output", {}).get("url") or
                            data.get("video_url") or
                            data.get("videoUrl") or
                            data.get("url")
                        )
                        
                        if video_url:
                            log(f"[POLLO] URL: {video_url[:50]}...")
                            return download_video(video_url, out, "POLLO")
                        else:
                            log(f"[POLLO] No URL in: {data}")
                            
                    elif status in ["failed", "error"]:
                        log(f"[POLLO] Failed: {data.get('error', 'Unknown')}")
                        return False
                        
                    elif status in ["waiting", "processing", "pending", "running"]:
                        pass  # 계속 대기
                        
                else:
                    log(f"[POLLO] Poll error: {r.status_code}")
                        
            except Exception as e:
                log(f"[POLLO] Poll error: {e}")
            
            time.sleep(10)
        
        log("[POLLO] Timeout")
        return False

class FalClient:
    """Fal.ai - 빠르고 다양한 모델"""
    def __init__(self):
        self.key = Config.FAL_KEY

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[FAL] No API key")
            return False
        
        log("[FAL] Starting...")
        
        try:
            import fal_client
            os.environ["FAL_KEY"] = self.key
            
            models = [
                "fal-ai/minimax-video",
                "fal-ai/hunyuan-video", 
                "fal-ai/luma-dream-machine",
                "fal-ai/kling-video/v1/standard/text-to-video",
            ]
            
            for model in models:
                try:
                    log(f"[FAL] {model}...")
                    
                    result = fal_client.subscribe(
                        model,
                        arguments={"prompt": prompt[:500]},
                        with_logs=False,
                    )
                    
                    video_url = None
                    if isinstance(result, dict):
                        video_url = (result.get("video", {}).get("url") if isinstance(result.get("video"), dict) else result.get("video")) or result.get("video_url") or result.get("url")
                    
                    if video_url:
                        log(f"[FAL] URL: {video_url[:50]}...")
                        if download_video(video_url, out, "FAL"):
                            return True
                        
                except Exception as e:
                    log(f"[FAL] {model}: {str(e)[:60]}")
                    if "402" in str(e) or "insufficient" in str(e).lower():
                        return False
                    continue
                    
        except ImportError:
            log("[FAL] SDK not installed!")
        except Exception as e:
            log(f"[FAL] Error: {e}")
        
        return False


class HuggingFaceClient:
    """HuggingFace Inference API"""
    def __init__(self):
        self.token = Config.HUGGINGFACE_API_TOKEN
        self.model = Config.HUGGINGFACE_MODEL

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            log("[HF] No token")
            return False
        
        log("[HF] Starting...")
        
        models = [
            self.model,  # 환경변수 모델 우선
            "ali-vilab/text-to-video-ms-1.7b",
            "damo-vilab/text-to-video-ms-1.7b",
            "cerspense/zeroscope_v2_576w",
        ]
        # 중복 제거
        models = list(dict.fromkeys(models))
        
        headers = {"Authorization": f"Bearer {self.token}"}
        
        for model in models:
            try:
                log(f"[HF] {model}...")
                
                r = requests.post(
                    f"https://api-inference.huggingface.co/models/{model}",
                    headers=headers,
                    json={"inputs": prompt[:200]},
                    timeout=300
                )
                
                log(f"[HF] Response: {r.status_code}")
                
                if r.status_code == 200:
                    ct = r.headers.get("Content-Type", "")
                    if "video" in ct or len(r.content) > 100000:
                        if save_video_direct(r.content, out, "HF"):
                            return True
                    try:
                        data = r.json()
                        if isinstance(data, list) and len(data) > 0:
                            url = data[0].get("url") or data[0].get("generated_video")
                            if url and download_video(url, out, "HF"):
                                return True
                    except: pass
                elif r.status_code == 503:
                    log("[HF] Model loading...")
                else:
                    log(f"[HF] Error: {r.text[:60]}")
                    
            except Exception as e:
                log(f"[HF] {model}: {str(e)[:50]}")
        
        return False


class ReplicateClient:
    """Replicate - 다중 모델"""
    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            log("[REPLICATE] No token")
            return False
        
        log("[REPLICATE] Starting...")
        
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            
            models = [
                ("minimax/video-01", {"prompt": prompt[:500], "prompt_optimizer": True}),
                ("minimax/video-01-live", {"prompt": prompt[:500]}),
                ("luma/ray", {"prompt": prompt[:500], "aspect_ratio": "9:16"}),
                ("genmo/mochi-1-preview", {"prompt": prompt[:500]}),
                ("lightricks/ltx-video", {"prompt": prompt[:500]}),
                ("tencent/hunyuan-video", {"prompt": prompt[:500], "width": 544, "height": 960}),
            ]
            
            for model_name, params in models:
                try:
                    log(f"[REPLICATE] {model_name}...")
                    output = replicate.run(model_name, input=params)
                    
                    if hasattr(output, 'read'):
                        log("[REPLICATE] Reading FileOutput...")
                        data = output.read()
                        if save_video_direct(data, out, "REPLICATE"):
                            return True
                    elif hasattr(output, 'url'):
                        if download_video(output.url, out, "REPLICATE"):
                            return True
                    elif isinstance(output, str) and output.startswith('http'):
                        if download_video(output, out, "REPLICATE"):
                            return True
                    elif isinstance(output, list) and len(output) > 0:
                        item = output[0]
                        if hasattr(item, 'read'):
                            if save_video_direct(item.read(), out, "REPLICATE"):
                                return True
                        elif isinstance(item, str) and item.startswith('http'):
                            if download_video(item, out, "REPLICATE"):
                                return True
                    elif hasattr(output, '__iter__'):
                        for item in output:
                            if hasattr(item, 'read'):
                                if save_video_direct(item.read(), out, "REPLICATE"):
                                    return True
                            break
                            
                except Exception as e:
                    err = str(e)
                    log(f"[REPLICATE] {model_name}: {err[:50]}")
                    if "402" in err or "payment" in err.lower():
                        return False
                    continue
                    
        except ImportError:
            log("[REPLICATE] SDK not installed!")
        
        return False


class StabilityClient:
    """Stability AI"""
    def __init__(self):
        self.key = Config.STABILITY_API_KEY

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        
        log("[STABILITY] Starting...")
        
        try:
            log("[STABILITY] Image...")
            img_r = requests.post(
                "https://api.stability.ai/v2beta/stable-image/generate/core",
                headers={"Authorization": f"Bearer {self.key}", "Accept": "image/*"},
                files={"none": ''},
                data={"prompt": prompt[:500], "output_format": "png", "aspect_ratio": "9:16"},
                timeout=120)
            
            log(f"[STABILITY] Image: {img_r.status_code}")
            if img_r.status_code != 200:
                return False
            
            img_path = "/tmp/stab.png"
            with open(img_path, 'wb') as f:
                f.write(img_r.content)
            
            log("[STABILITY] Video...")
            with open(img_path, 'rb') as f:
                vid_r = requests.post(
                    "https://api.stability.ai/v2beta/image-to-video",
                    headers={"Authorization": f"Bearer {self.key}"},
                    files={"image": ("img.png", f, "image/png")},
                    data={"seed": 0, "cfg_scale": 1.8, "motion_bucket_id": 127},
                    timeout=120)
            
            log(f"[STABILITY] Video: {vid_r.status_code}")
            if vid_r.status_code == 200:
                gen_id = vid_r.json().get("id")
                if gen_id:
                    return self._wait(gen_id, out)
                    
        except Exception as e:
            log(f"[STABILITY] Error: {e}")
        
        return False

    def _wait(self, gen_id: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(
                    f"https://api.stability.ai/v2beta/image-to-video/result/{gen_id}",
                    headers={"Authorization": f"Bearer {self.key}", "Accept": "video/*"},
                    timeout=30)
                
                log(f"[STABILITY] Poll: {r.status_code} ({int(time.time()-start)}s)")
                
                if r.status_code == 200 and len(r.content) > 100000:
                    with open(out, 'wb') as f:
                        f.write(r.content)
                    log(f"[STABILITY] Done! {Path(out).stat().st_size/1024/1024:.2f} MB")
                    return True
                elif r.status_code in [202, 404]:
                    pass
                elif 400 <= r.status_code < 500:
                    return False
            except: pass
            time.sleep(10)
        return False


class LumaClient:
    """Luma - 마지막 보루"""
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        
        log("[LUMA] Starting...")
        topic = product.get("blog_topic", "default") if product else "default"
        preset = get_style_preset(topic)
        visual = product.get("visual", "") if product else ""
        name = product.get("product_name", "product") if product else "product"
        
        clips = []
        for i, scene in enumerate(preset.get("scenes", [])[:3]):
            clip_path = f"/tmp/luma_{i}.mp4"
            sp = f"{visual}. {scene}. Cinematic, NO TEXT." if visual else f"{scene}. {name}. Cinematic, NO TEXT."
            
            log(f"[LUMA] Clip {i+1}/3...")
            try:
                r = requests.post(f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                    json={"model": "ray-flash-2", "prompt": sp[:500], "aspect_ratio": "9:16"}, timeout=60)
                
                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, clip_path):
                        clips.append(clip_path)
                elif "credit" in r.text.lower():
                    log("[LUMA] Credits exhausted!")
                    break
            except Exception as e:
                log(f"[LUMA] Error: {e}")
        
        return self._concat(clips, out) if len(clips) >= 2 else False

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.url}/generations/{gid}", headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
                if r.status_code == 200:
                    d = r.json()
                    st = d.get("state", "")
                    log(f"[LUMA] {st} ({int(time.time()-start)}s)")
                    if st == "completed":
                        url = d.get("assets", {}).get("video")
                        if url: return download_video(url, out, "LUMA")
                    if st == "failed": return False
            except: pass
            time.sleep(10)
        return False

    def _concat(self, clips: list, out: str) -> bool:
        try:
            log(f"[LUMA] Concat {len(clips)}...")
            with open("/tmp/concat.txt", "w") as f:
                for c in clips: f.write(f"file '{c}'\n")
            r = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "/tmp/concat.txt", "-c", "copy", out], capture_output=True, timeout=60)
            if r.returncode == 0:
                log(f"[LUMA] Done! {Path(out).stat().st_size/1024/1024:.2f} MB")
                return Path(out).stat().st_size > 50000
        except Exception as e:
            log(f"[LUMA] Concat error: {e}")
        return False


# ============================================================
# Video Generator
# ============================================================

class VideoGenerator:
    def __init__(self):
        self.services = {}
        self.credits = {}

        luma = check_luma_credits()
        stab = check_stability_credits()
        if luma: self.credits["luma"] = luma
        if stab: self.credits["stability"] = stab

        # 서비스 초기화 (저렴한 순서)
        if Config.POLLO_API_KEY:
            self.services["pollo"] = PolloClient()
            log("[INIT] Pollo ✓")
            
        if Config.FAL_KEY:
            self.services["fal"] = FalClient()
            log("[INIT] Fal ✓")
        
        if Config.REPLICATE_API_TOKEN:
            self.services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")
        
        if Config.HUGGINGFACE_API_TOKEN:
            self.services["huggingface"] = HuggingFaceClient()
            log("[INIT] HuggingFace ✓")
        
        if Config.STABILITY_API_KEY and (stab is None or stab > 5):
            self.services["stability"] = StabilityClient()
            log("[INIT] Stability ✓")
        
        if Config.LUMA_API_KEY and (luma is None or luma > 30):
            self.services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
            
        log(f"[INIT] {len(self.services)} services ready")

    def _get_order(self) -> list:
        # Pollo → Fal → Replicate → HF → Stability → Luma
        order = ["pollo", "fal", "replicate", "huggingface", "stability", "luma"]
        final = [s for s in order if s in self.services]
        log(f"[ROTATION] {' → '.join(final)}")
        return final

    def generate(self, prompt: str, out: str, product: dict = None) -> Tuple[bool, str]:
        for name in self._get_order():
            if name not in self.services:
                continue
            log(f"\n{'='*25}\n[GEN] {name.upper()}\n{'='*25}")
            try:
                if self.services[name].generate(prompt, out, product):
                    return True, name.capitalize()
                log(f"[GEN] {name} failed, next...")
            except Exception as e:
                log(f"[GEN] {name} error: {e}")
        return False, "None"

    def get_credits(self) -> dict:
        return self.credits


# ============================================================
# Main
# ============================================================

def build_prompt(product: Dict[str, Any]) -> str:
    visual = product.get('visual', '')
    name = product.get('product_name', 'product')
    
    parts = ["Cinematic commercial, ARRI Alexa, anamorphic lens"]
    if visual:
        parts.append(f"Scene: {visual[:150]}")
    else:
        parts.append(f"Product: {name}")
    parts.append("shallow depth of field, professional lighting, NO TEXT NO LOGOS")
    
    return ". ".join(parts)[:500]


def main():
    log(f"{'='*40}\n[SHORTS] v3.9 {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")
    credits = {}

    try:
        log("\n[0] Credits...")
        credits = check_all_credits()

        if Config.CATEGORY and Config.CATEGORY != "auto":
            log(f"[CONFIG] CATEGORY: {Config.CATEGORY}")

        log("\n[1] Topic...")
        if 'shared.daily_topic' in sys.modules:
            del sys.modules['shared.daily_topic']

        try:
            from shared.daily_topic import load_shared_topic, get_log_buffer
            shared = load_shared_topic()
            _log_buffer.extend(get_log_buffer())
            
            product = {
                "product_name": shared.get("product_name", "Product"),
                "blog_topic": shared.get("blog_topic", "default"),
                "visual": shared.get("shorts_visual", ""),
                "product_context": shared.get("product_context", {}),
            }
            log(f"[TOPIC] {product['blog_topic']} → {product['product_name']}")
        except Exception as e:
            log(f"[TOPIC] Error: {e}")
            product = {"product_name": "Product", "blog_topic": "default", "visual": ""}

        name = product['product_name']

        log("\n[2] Video...")
        prompt = build_prompt(product)
        log(f"[PROMPT] {prompt[:60]}...")
        
        generator = VideoGenerator()
        credits = generator.get_credits()
        success, svc = generator.generate(prompt, out, product)

        if not success:
            send_telegram(f"❌ 생성 실패\n\n📦 {name}\n💡 모든 서비스 실패", False, credits)
            return False

        log(f"\n[SUCCESS] {svc}")

        log("\n[3] Links...")
        topic_search = {
            "music": "bluetooth headphones", "movie": "streaming device",
            "health": "fitness tracker", "fitness": "fitness tracker",
            "travel": "luggage", "coffee": "coffee maker",
            "book": "bestseller", "k-beauty": "korean skincare",
            "fashion": "leather bag"
        }
        search = topic_search.get(product["blog_topic"].lower(), name)
        log(f"[LINKS] {search}")
        links = AffiliateLinkGenerator.generate_all(search)

        log("\n[4] Upload...")
        title = f"{name} - Today's Pick"[:100]
        desc = f"✨ {name}\n\n🛒 {links['coupang']}\n🌐 {links['amazon']}\n\n#shorts"

        try:
            from shorts.youtube_uploader import upload_video
            vid = upload_video(file_path=out, title=title, description=desc, privacy=Config.YOUTUBE_PRIVACY)
            url = f"https://youtube.com/shorts/{vid}"
            log(f"\n[DONE] ✅ {url}")
            send_telegram(f"🎬 완료!\n\n📦 {name}\n🎥 {svc}\n🔗 {url}", True, credits)
        except Exception as e:
            err = str(e)
            log(f"[UPLOAD] Error: {err[:80]}")
            if "uploadLimitExceeded" in err:
                send_telegram(f"🎬 영상 완료!\n\n📦 {name}\n🎥 {svc}\n⚠️ YouTube 한도", True, credits)
            else:
                send_telegram(f"🎬 영상 완료, 업로드 실패\n\n📦 {name}\n🎥 {svc}", False, credits)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        import traceback
        log(traceback.format_exc()[:300])
        send_telegram(f"실패: {e}", False, credits)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
