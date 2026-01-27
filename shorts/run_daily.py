#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v3.3
- 서비스 로테이션 강화 (비용 절감)
- 디버깅 로그 강화
- 모듈 캐시 제거
"""

import os
import sys
import time
import hmac
import hashlib
import requests
import subprocess
import shutil
import urllib.parse
import random
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================
# Config
# ============================================================
class Config:
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
    PIKA_API_KEY = os.getenv("PIKA_API_KEY")
    KLING_ACCESS_KEY = os.getenv("KLING_ACCESS_KEY")
    KLING_SECRET_KEY = os.getenv("KLING_SECRET_KEY")
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    STABILITY_API_KEY = os.getenv("STABILITY_API_KEY")
    
    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    COUPANG_ACCESS_KEY = os.getenv("COUPANG_ACCESS_KEY")
    COUPANG_SECRET_KEY = os.getenv("COUPANG_SECRET_KEY")
    COUPANG_PARTNER_ID = os.getenv("COUPANG_PARTNERS_PARTNER_ID")
    AMAZON_PA_PARTNER_TAG = os.getenv("AMAZON_PA_PARTNER_TAG")
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")
    
    # 서비스 사용 기록 파일
    SERVICE_HISTORY_FILE = Path("artifacts/service_history.json")


# ============================================================
# 주제별 스타일 프리셋
# ============================================================
STYLE_PRESETS = {
    "it-tech": {
        "style": "Futuristic tech commercial, clean minimal aesthetic",
        "lighting": "blue LED accents, sleek studio lighting, dark background",
        "camera": "smooth gimbal movement, slow reveal",
        "mood": "innovative, premium, cutting-edge",
        "scenes": [
            "Product rotating on dark reflective surface, blue LED reflection",
            "Human hand picking up device, screen glowing, modern office",
            "Close-up premium materials, metal and glass details",
        ]
    },
    "travel": {
        "style": "Epic adventure travel commercial, wanderlust",
        "lighting": "golden hour, natural sunlight, scenic vistas",
        "camera": "dynamic drone shots, sweeping landscapes",
        "mood": "freedom, adventure, exploration",
        "scenes": [
            "Luggage at airport terminal, sunrise through windows",
            "Traveler with product, mountain or beach vista",
            "Product on scenic overlook, epic landscape",
        ]
    },
    "health": {
        "style": "Energetic fitness commercial, athletic motivation",
        "lighting": "bright gym light, dramatic sweat glistening",
        "camera": "dynamic tracking, slow-motion power moves",
        "mood": "powerful, determined, transformation",
        "scenes": [
            "Athlete hands strapping on device, gym atmosphere",
            "Intense workout, sweat drops, determined expression",
            "Cool down, checking stats, satisfied smile",
        ]
    },
    "music": {
        "style": "Music lifestyle commercial, audio experience",
        "lighting": "neon accents, studio atmosphere, mood lighting",
        "camera": "rhythm movement, close-up reactions",
        "mood": "emotional, immersive, musical journey",
        "scenes": [
            "Premium headphones with light reflections, dark background",
            "Person putting on headphones, lost in music, bliss",
            "Product hero shot, artistic composition",
        ]
    },
    "coffee": {
        "style": "Artisan coffee ritual, warm comfort",
        "lighting": "warm golden tones, steam catching sunlight",
        "camera": "slow intimate close-ups, steam rising",
        "mood": "cozy, meditative, morning ritual",
        "scenes": [
            "Coffee beans cascading, close-up texture",
            "Steam from cup, hands wrapping around mug",
            "Person sipping by window, peaceful morning",
        ]
    },
    "fashion": {
        "style": "High fashion editorial, luxury runway",
        "lighting": "dramatic spotlight, bold shadows",
        "camera": "confident slow motion, striking angles",
        "mood": "elegant, aspirational, confident",
        "scenes": [
            "Luxury item on velvet, spotlight revealing",
            "Hand touching premium fabric, texture shot",
            "Stylish person with product, urban street",
        ]
    },
    "book": {
        "style": "Cozy reading sanctuary, intellectual",
        "lighting": "warm lamp glow, rainy window light",
        "camera": "intimate close-ups, peaceful stillness",
        "mood": "contemplative, cozy, escape",
        "scenes": [
            "Book in cozy nook, warm blanket, tea",
            "Hands turning pages, soft light",
            "Reading corner, stacked books, lamp",
        ]
    },
    "default": {
        "style": "Authentic lifestyle commercial, premium feel",
        "lighting": "natural daylight, golden hour warmth",
        "camera": "handheld authentic, documentary style",
        "mood": "genuine, relatable, everyday luxury",
        "scenes": [
            "Hands discovering product, natural home setting",
            "Person using product, candid moment, smile",
            "Product beauty shot, soft bokeh",
        ]
    }
}


# ============================================================
# Logging & Telegram
# ============================================================
_telegram_sent = False
_log_buffer = []


def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)


def send_telegram(message: str, success: bool = True, credits: dict = None) -> None:
    global _telegram_sent
    if _telegram_sent:
        return
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    try:
        if credits and isinstance(credits, dict):
            credit_str = " | ".join([f"{k}: {v}" for k, v in credits.items()])
            message += f"\n\n💳 크레딧: {credit_str}"
        
        # 더 많은 로그 포함 (TOPIC, FALLBACK 포함)
        logs = [l for l in _log_buffer if any(k in l for k in
            ["[LUMA]", "[STABILITY]", "[REPLICATE]", "[RUNWAY]",
             "[SUCCESS]", "[FAILED]", "[DONE]", "[TOPIC]", "[FALLBACK]",
             "[CREDITS]", "[LINKS]", "[STORY]", "[ROTATION]", "error"])][-25:]
        if logs:
            message += f"\n\n📋 로그:\n<code>{chr(10).join(logs)[:2500]}</code>"
        
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID,
                  "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}",
                  "parse_mode": "HTML"},
            timeout=10)
        _telegram_sent = True
    except Exception as e:
        print(f"[TELEGRAM] Error: {e}")


# ============================================================
# Service History (로테이션용)
# ============================================================
def load_service_history() -> dict:
    """최근 서비스 사용 기록 로드"""
    try:
        if Config.SERVICE_HISTORY_FILE.exists():
            with open(Config.SERVICE_HISTORY_FILE, "r") as f:
                return json.load(f)
    except:
        pass
    return {"last_service": None, "last_date": None, "usage_count": {}}


def save_service_history(service: str) -> None:
    """서비스 사용 기록 저장"""
    try:
        Config.SERVICE_HISTORY_FILE.parent.mkdir(exist_ok=True)
        history = load_service_history()
        
        today = datetime.now().strftime("%Y-%m-%d")
        history["last_service"] = service
        history["last_date"] = today
        
        # 사용 횟수 기록
        if "usage_count" not in history:
            history["usage_count"] = {}
        history["usage_count"][service] = history["usage_count"].get(service, 0) + 1
        
        with open(Config.SERVICE_HISTORY_FILE, "w") as f:
            json.dump(history, f)
    except Exception as e:
        log(f"[HISTORY] Save failed: {e}")


# ============================================================
# Credit Monitoring
# ============================================================
def check_luma_credits() -> Optional[float]:
    if not Config.LUMA_API_KEY:
        return None
    try:
        r = requests.get(
            "https://api.lumalabs.ai/dream-machine/v1/credits",
            headers={"Authorization": f"Bearer {Config.LUMA_API_KEY}"},
            timeout=10)
        if r.status_code == 200:
            data = r.json()
            balance = data.get("credit_balance", data.get("credits"))
            if balance is not None:
                log(f"[CREDITS] Luma: {balance:.2f}")
                return float(balance)
    except Exception as e:
        log(f"[CREDITS] Luma error: {e}")
    return None


def check_stability_credits() -> Optional[float]:
    if not Config.STABILITY_API_KEY:
        return None
    try:
        r = requests.get(
            "https://api.stability.ai/v1/user/balance",
            headers={"Authorization": f"Bearer {Config.STABILITY_API_KEY}"},
            timeout=10)
        if r.status_code == 200:
            data = r.json()
            balance = data.get("credits")
            if balance is not None:
                log(f"[CREDITS] Stability: {balance:.2f}")
                return float(balance)
    except Exception as e:
        log(f"[CREDITS] Stability error: {e}")
    return None


def check_all_credits() -> dict:
    credits = {}
    luma = check_luma_credits()
    if luma is not None:
        credits["luma"] = round(luma, 2)
    stability = check_stability_credits()
    if stability is not None:
        credits["stability"] = round(stability, 2)
    return credits


# ============================================================
# Affiliate Links
# ============================================================
class AffiliateLinkGenerator:
    @staticmethod
    def generate_coupang_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        if not all([Config.COUPANG_ACCESS_KEY, Config.COUPANG_SECRET_KEY, Config.COUPANG_PARTNER_ID]):
            return f"https://www.coupang.com/np/search?q={encoded}"
        try:
            method, path = "POST", "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
            dt = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
            sig = hmac.new(Config.COUPANG_SECRET_KEY.encode(),
                          (dt + method + path).encode(), hashlib.sha256).hexdigest()
            r = requests.post(
                f"https://api-gateway.coupang.com{path}",
                json={"coupangUrls": [f"https://www.coupang.com/np/search?q={encoded}"]},
                headers={"Authorization": f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={dt}, signature={sig}",
                         "Content-Type": "application/json"}, timeout=10)
            if r.status_code == 200 and r.json().get("data"):
                return r.json()["data"][0].get("shortenUrl", f"https://www.coupang.com/np/search?q={encoded}")
        except:
            pass
        return f"https://www.coupang.com/np/search?q={encoded}"

    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        if Config.AMAZON_PA_PARTNER_TAG:
            return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PA_PARTNER_TAG}"
        return f"https://www.amazon.com/s?k={encoded}"

    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        return f"https://search.shopping.naver.com/search/all?query={urllib.parse.quote(keyword)}"

    @classmethod
    def generate_all(cls, name: str) -> Dict[str, str]:
        return {
            "coupang": cls.generate_coupang_link(name),
            "amazon": cls.generate_amazon_link(name),
            "naver": cls.generate_naver_link(name)
        }


# ============================================================
# Video Download Helper
# ============================================================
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


# ============================================================
# Style Preset Helper
# ============================================================
def get_style_preset(topic: str) -> dict:
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    if topic_key in STYLE_PRESETS:
        return STYLE_PRESETS[topic_key]
    for key in STYLE_PRESETS:
        if key in topic_key or topic_key in key:
            return STYLE_PRESETS[key]
    return STYLE_PRESETS["default"]


# ============================================================
# Video Generation Clients
# ============================================================
class LumaClient:
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"
        self.credits_exhausted = False

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key or self.credits_exhausted:
            return False
        
        log("[LUMA] Starting...")
        topic = product.get("blog_topic", "default") if product else "default"
        preset = get_style_preset(topic)
        
        # 멀티클립 모드
        return self._generate_multi_clip(prompt, preset, product, out)

    def _generate_multi_clip(self, base_prompt: str, preset: dict, product: dict, out: str) -> bool:
        product_name = product.get("product_name", "product") if product else "product"
        log(f"[LUMA] Multi-clip for: {product_name}")
        
        scene_prompts = []
        for scene_desc in preset.get("scenes", [])[:3]:
            prompt = f"{scene_desc}. Product: {product_name}. {preset.get('style', '')}. NO TEXT NO LOGOS."
            scene_prompts.append(prompt[:500])
        
        clips = []
        for i, scene_prompt in enumerate(scene_prompts):
            clip_path = f"/tmp/luma_clip_{i}.mp4"
            log(f"[LUMA] Clip {i+1}/{len(scene_prompts)}...")
            
            result = self._generate_single(scene_prompt, clip_path, "ray-flash-2")
            if result == "credits_exhausted":
                break
            elif result == "success":
                clips.append(clip_path)
        
        if len(clips) >= 2:
            return self._concat_clips(clips, out)
        
        return False

    def _generate_single(self, prompt: str, out: str, model: str) -> str:
        try:
            r = requests.post(
                f"{self.url}/generations",
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                json={"model": model, "prompt": prompt, "aspect_ratio": "9:16", "loop": False},
                timeout=60)
            log(f"[LUMA] Status: {r.status_code}")
            
            if r.status_code in [200, 201]:
                gid = r.json().get("id")
                if gid and self._wait(gid, out):
                    return "success"
            elif "insufficient credits" in r.text.lower() or "credit" in r.text.lower():
                self.credits_exhausted = True
                return "credits_exhausted"
        except Exception as e:
            log(f"[LUMA] Error: {e}")
        return "failed"

    def _concat_clips(self, clips: list, out: str) -> bool:
        try:
            log(f"[LUMA] Concat {len(clips)} clips...")
            concat_file = "/tmp/luma_concat.txt"
            with open(concat_file, "w") as f:
                for clip in clips:
                    f.write(f"file '{clip}'\n")
            result = subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_file, "-c", "copy", out],
                capture_output=True, timeout=60)
            if result.returncode == 0 and Path(out).exists():
                size = Path(out).stat().st_size
                log(f"[LUMA] Done! {size/1024/1024:.2f} MB")
                return size > 50000
        except Exception as e:
            log(f"[LUMA] Concat error: {e}")
        return False

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.url}/generations/{gid}",
                    headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    state = data.get("state", "")
                    log(f"[LUMA] {state} ({int(time.time()-start)}s)")
                    if state == "completed":
                        url = data.get("assets", {}).get("video")
                        if url:
                            return download_video(url, out, "LUMA")
                    if state == "failed":
                        return False
            except:
                pass
            time.sleep(10)
        return False


class StabilityClient:
    def __init__(self):
        self.key = Config.STABILITY_API_KEY

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        
        log("[STABILITY] Starting...")
        return self._try_image_to_video(prompt, out)

    def _try_image_to_video(self, prompt: str, out: str) -> bool:
        try:
            log("[STABILITY] Generating image...")
            img_response = requests.post(
                "https://api.stability.ai/v2beta/stable-image/generate/core",
                headers={"Authorization": f"Bearer {self.key}", "Accept": "image/*"},
                files={"none": ''},
                data={"prompt": prompt[:500], "output_format": "png", "aspect_ratio": "9:16"},
                timeout=120)
            
            if img_response.status_code != 200:
                log(f"[STABILITY] Image failed: {img_response.status_code}")
                return False
            
            img_path = "/tmp/stability_input.png"
            with open(img_path, 'wb') as f:
                f.write(img_response.content)
            
            log("[STABILITY] Creating video...")
            with open(img_path, 'rb') as img_file:
                vid_response = requests.post(
                    "https://api.stability.ai/v2beta/image-to-video",
                    headers={"Authorization": f"Bearer {self.key}"},
                    files={"image": ("image.png", img_file, "image/png")},
                    data={"seed": 0, "cfg_scale": 2.5, "motion_bucket_id": 127},
                    timeout=120)
            
            if vid_response.status_code == 200:
                gen_id = vid_response.json().get("id")
                if gen_id:
                    return self._wait(gen_id, out)
            else:
                log(f"[STABILITY] Video failed: {vid_response.status_code}")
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
                if r.status_code == 202:
                    log(f"[STABILITY] Processing... ({int(time.time()-start)}s)")
                elif r.status_code == 200:
                    with open(out, 'wb') as f:
                        f.write(r.content)
                    size = Path(out).stat().st_size
                    log(f"[STABILITY] Done! {size/1024/1024:.2f} MB")
                    return size > 50000
                else:
                    return False
            except:
                pass
            time.sleep(10)
        return False


class ReplicateClient:
    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            return False
        
        log("[REPLICATE] Starting...")
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            
            models = [
                ("minimax/video-01", {"prompt": prompt[:500], "prompt_optimizer": True}),
                ("luma/ray", {"prompt": prompt[:500], "aspect_ratio": "9:16"}),
            ]
            
            for model_name, params in models:
                try:
                    log(f"[REPLICATE] {model_name}...")
                    output = replicate.run(model_name, input=params)
                    if output:
                        url = output if isinstance(output, str) else (output[0] if isinstance(output, list) else None)
                        if url and download_video(str(url), out, "REPLICATE"):
                            return True
                except Exception as e:
                    log(f"[REPLICATE] {model_name}: {str(e)[:60]}")
                    if "402" in str(e) or "payment" in str(e).lower():
                        return False
        except ImportError:
            log("[REPLICATE] SDK not installed")
        return False


class RunwayClient:
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        log("[RUNWAY] Starting...")
        try:
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.key
            client = RunwayML()
            
            task = client.text_to_video.create(
                model="gen3a_turbo",
                prompt_text=prompt[:500],
                ratio="9:16",
                duration=5)
            result = task.wait_for_task_output()
            if result:
                url = result.get("output") or result.get("url")
                if isinstance(url, list):
                    url = url[0]
                if url and download_video(url, out, "RUNWAY"):
                    return True
        except Exception as e:
            log(f"[RUNWAY] Error: {str(e)[:80]}")
        return False


# ============================================================
# Video Generator - 로테이션 강화
# ============================================================
class VideoGenerator:
    def __init__(self):
        self.all_services = {}
        self.credits = {}

        luma_credits = check_luma_credits()
        stability_credits = check_stability_credits()
        
        if luma_credits is not None:
            self.credits["luma"] = luma_credits
        if stability_credits is not None:
            self.credits["stability"] = stability_credits

        # 서비스 초기화
        if Config.LUMA_API_KEY and (luma_credits is None or luma_credits > 10):
            self.all_services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
        
        if Config.STABILITY_API_KEY and (stability_credits is None or stability_credits > 1):
            self.all_services["stability"] = StabilityClient()
            log("[INIT] Stability ✓")
        
        if Config.REPLICATE_API_TOKEN:
            self.all_services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")
        
        if Config.RUNWAY_API_KEY:
            self.all_services["runway"] = RunwayClient()
            log("[INIT] Runway ✓")

        log(f"[INIT] {len(self.all_services)} services ready")

    def _get_rotation_order(self) -> list:
        """로테이션 기반 순서 결정 - 어제 쓴 서비스는 맨 뒤로"""
        
        # 기본 순서 (크레딧 기반)
        base_order = []
        if self.credits.get("stability", 0) > 3:
            base_order.append("stability")
        if self.credits.get("luma", 0) > 50:
            base_order.append("luma")
        base_order.extend(["replicate", "runway"])
        
        # 어제 쓴 서비스 확인
        history = load_service_history()
        last_service = history.get("last_service")
        last_date = history.get("last_date")
        today = datetime.now().strftime("%Y-%m-%d")
        
        # 오늘 이미 성공한 서비스가 있으면 다른 서비스 우선
        if last_service and last_date == today:
            log(f"[ROTATION] Today already used: {last_service}")
            if last_service in base_order:
                base_order.remove(last_service)
                base_order.append(last_service)  # 맨 뒤로
        
        # 어제 쓴 서비스도 뒤로
        elif last_service and last_service in base_order:
            log(f"[ROTATION] Yesterday used: {last_service}")
            base_order.remove(last_service)
            base_order.append(last_service)
        
        # 요일 기반 추가 로테이션
        weekday = datetime.now().weekday()
        if weekday % 2 == 0:  # 짝수 요일: stability 우선
            if "stability" in base_order and base_order[0] != "stability":
                base_order.remove("stability")
                base_order.insert(0, "stability")
        else:  # 홀수 요일: 다른 서비스
            if "stability" in base_order and base_order[0] == "stability" and len(base_order) > 1:
                base_order.remove("stability")
                base_order.insert(1, "stability")
        
        log(f"[ROTATION] Order: {' → '.join(base_order)}")
        return base_order

    def generate(self, prompt: str, out: str, product: dict = None) -> Tuple[bool, str]:
        order = self._get_rotation_order()

        for name in order:
            if name not in self.all_services:
                continue

            client = self.all_services[name]
            log(f"\n{'='*30}\n[GEN] {name.upper()}\n{'='*30}")

            try:
                if client.generate(prompt, out, product):
                    # 성공한 서비스 기록
                    save_service_history(name)
                    return True, name.capitalize()
                log(f"[GEN] {name} failed, next...")
            except Exception as e:
                log(f"[GEN] {name} error: {e}")

        return False, "None"
    
    def get_credits(self) -> dict:
        return self.credits


# ============================================================
# Prompt Builder
# ============================================================
def build_prompt(product: Dict[str, Any]) -> str:
    name = product.get('product_name', 'premium product')
    visual = product.get('visual', '')
    context = product.get('product_context', {})
    
    features = context.get('features', [])
    
    prompt_parts = [
        "Cinematic commercial film, ARRI Alexa, anamorphic lens",
        f"Product: {name}",
    ]
    
    if features:
        prompt_parts.append(f"Features: {', '.join(features[:2])}")
    
    if visual:
        prompt_parts.append(f"Scene: {visual[:150]}")
    
    prompt_parts.extend([
        "shallow depth of field, professional color grading",
        "NO TEXT, NO LOGOS, NO WORDS"
    ])
    
    return ". ".join(prompt_parts)[:500]


# ============================================================
# Main
# ============================================================
def main():
    log(f"{'='*40}\n[SHORTS] {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")
    
    credits = {}

    try:
        log("\n[0] Credit check...")
        credits = check_all_credits()
        if credits:
            log(f"[CREDITS] {' | '.join([f'{k}: {v}' for k, v in credits.items()])}")

        log("\n[1] Product...")

        # 모듈 캐시 제거
        if 'shared.daily_topic' in sys.modules:
            del sys.modules['shared.daily_topic']

        try:
            from shared.daily_topic import load_shared_topic
            shared = load_shared_topic()
            
            product_name = shared.get("product_name", "Product")
            blog_topic = shared.get("blog_topic", "default")
            
            log(f"[TOPIC] Final: {blog_topic} → {product_name}")
            
            product = {
                "product_name": product_name,
                "tagline": f"Today's Pick: {product_name}",
                "emotional_hook": "Discover the best for you",
                "blog_topic": blog_topic,
                "visual": shared.get("shorts_visual", ""),
                "product_context": shared.get("product_context", {}),
            }
            
        except Exception as e:
            log(f"[TOPIC] Failed: {e}")
            product = {
                "product_name": "Smart Lifestyle",
                "tagline": "Upgrade Your Life",
                "blog_topic": "default",
                "visual": "",
                "product_context": {},
            }

        name = product.get('product_name', 'Product')
        log(f"[STORY] {name}")

        log("\n[2] Generate video...")
        prompt = build_prompt(product)
        log(f"[PROMPT] {prompt[:80]}...")
        
        generator = VideoGenerator()
        credits = generator.get_credits()
        success, svc = generator.generate(prompt, out, product)

        if not success:
            send_telegram(f"❌ 영상 생성 실패\n\n📦 {name}\n💡 모든 서비스 실패", False, credits)
            return False

        log(f"\n[SUCCESS] {svc}")

        log("\n[3] Affiliate links...")
        
        search_keyword = name
        topic_key = product.get("blog_topic", "").lower().replace(" ", "-")
        
        topic_search = {
            "it-tech": "wireless earbuds bluetooth",
            "travel": "carry-on luggage",
            "health": "fitness tracker",
            "fitness": "fitness tracker",
            "k-beauty": "korean skincare",
            "fashion": "leather bag",
            "coffee": "coffee maker",
            "book": "bestseller book",
            "music": "bluetooth headphones",
            "movie": "streaming device",
        }
        
        if "Essential" in name or "Kit" in name:
            search_keyword = topic_search.get(topic_key, name)
        
        log(f"[LINKS] Search: {search_keyword}")
        links = AffiliateLinkGenerator.generate_all(search_keyword)

        log("\n[4] Upload...")
        title = f"{name} - Today's Pick"[:100]
        desc = f"""✨ {name}

🛒 쿠팡: {links['coupang']}
🌐 아마존: {links['amazon']}
🔍 네이버: {links['naver']}

#shorts #추천 #꿀템"""

        try:
            from shorts.youtube_uploader import upload_video
            vid = upload_video(file_path=out, title=title, description=desc, privacy=Config.YOUTUBE_PRIVACY)
            url = f"https://youtube.com/shorts/{vid}"
            log(f"\n[DONE] ✅ {url}")
            send_telegram(f"🎬 업로드 완료!\n\n📦 {name}\n🎥 {svc}\n🔗 {url}", True, credits)
        except Exception as e:
            log(f"[UPLOAD] Error: {e}")
            send_telegram(f"영상 완료, 업로드 실패\n\n🎥 {svc}\n❌ {str(e)[:100]}", False, credits)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        import traceback
        log(traceback.format_exc()[:500])
        send_telegram(f"실패: {str(e)[:200]}", False, credits)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
