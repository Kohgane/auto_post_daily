#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v3.5
- 로그 통합 (print → log)
- 요일 기반 서비스 로테이션
- 디버깅 강화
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


# ============================================================
# 주제별 스타일 프리셋
# ============================================================
STYLE_PRESETS = {
    "it-tech": {
        "style": "Futuristic tech commercial",
        "scenes": [
            "Product rotating on dark surface, blue LED reflection",
            "Hand picking up device, screen glowing, modern office",
            "Close-up premium materials, metal and glass",
        ]
    },
    "music": {
        "style": "Music lifestyle commercial",
        "scenes": [
            "Premium headphones, dark background, neon lights",
            "Person putting on headphones, lost in music",
            "Product hero shot, artistic composition",
        ]
    },
    "health": {
        "style": "Energetic fitness commercial",
        "scenes": [
            "Athlete strapping on device, gym atmosphere",
            "Intense workout, sweat, determination",
            "Cool down, checking stats, satisfied smile",
        ]
    },
    "travel": {
        "style": "Epic travel commercial",
        "scenes": [
            "Luggage at airport, sunrise through windows",
            "Traveler with product, mountain vista",
            "Product on scenic overlook, golden light",
        ]
    },
    "coffee": {
        "style": "Artisan coffee ritual",
        "scenes": [
            "Coffee beans cascading, close-up texture",
            "Steam from cup, hands wrapping around mug",
            "Person sipping by window, peaceful morning",
        ]
    },
    "book": {
        "style": "Cozy reading sanctuary",
        "scenes": [
            "Book in cozy nook, warm blanket, tea",
            "Hands turning pages, soft light",
            "Reading corner, stacked books, lamp",
        ]
    },
    "default": {
        "style": "Authentic lifestyle commercial",
        "scenes": [
            "Hands discovering product, natural setting",
            "Person using product, candid moment",
            "Product beauty shot, soft bokeh",
        ]
    }
}

# ============================================================
# Logging
# ============================================================
_log_buffer = []

def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)

def send_telegram(message: str, success: bool = True, credits: dict = None) -> None:
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    try:
        if credits and isinstance(credits, dict):
            message += f"\n\n💳 크레딧: {' | '.join([f'{k}: {v}' for k, v in credits.items()])}"
        
        # 더 많은 키워드 포함
        important = []
        for l in _log_buffer:
            if "dreaming" in l or "queued" in l:
                continue
            if any(k in l for k in ["[TOPIC]", "[FALLBACK]", "[ROTATION]", "[SUCCESS]", "[FAILED]", 
                                     "[DONE]", "[GEN]", "[INIT]", "[LINKS]", 
                                     "[STABILITY]", "[REPLICATE]", "[LUMA]",
                                     "Done!", "completed", "failed", "error", "Error",
                                     "Poll", "response", "Output", "URL"]):
                important.append(l)
        
        if important:
            message += f"\n\n📋 로그:\n<code>{chr(10).join(important[-30:])[:3000]}</code>"
        
        requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}", "parse_mode": "HTML"},
            timeout=10)
    except Exception as e:
        print(f"[TELEGRAM] Error: {e}")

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
            balance = r.json().get("credit_balance", r.json().get("credits"))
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
            balance = r.json().get("credits")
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
# Video Download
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
# Style Helper
# ============================================================
def get_style_preset(topic: str) -> dict:
    topic_key = topic.lower().replace(" ", "-")
    if topic_key in STYLE_PRESETS:
        return STYLE_PRESETS[topic_key]
    for key in STYLE_PRESETS:
        if key in topic_key or topic_key in key:
            return STYLE_PRESETS[key]
    return STYLE_PRESETS["default"]


# ============================================================
# Video Clients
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
        product_name = product.get("product_name", "product") if product else "product"
        
        clips = []
        scenes = preset.get("scenes", [])[:3]
        
        for i, scene in enumerate(scenes):
            clip_path = f"/tmp/luma_clip_{i}.mp4"
            scene_prompt = f"{scene}. Product: {product_name}. {preset.get('style', '')}. NO TEXT NO LOGOS."
            log(f"[LUMA] Clip {i+1}/{len(scenes)}...")
            
            result = self._gen_single(scene_prompt[:500], clip_path)
            if result == "exhausted":
                break
            elif result == "success":
                clips.append(clip_path)
        
        if len(clips) >= 2:
            return self._concat(clips, out)
        return False

    def _gen_single(self, prompt: str, out: str) -> str:
        try:
            r = requests.post(
                f"{self.url}/generations",
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                json={"model": "ray-flash-2", "prompt": prompt, "aspect_ratio": "9:16"},
                timeout=60)
            log(f"[LUMA] Status: {r.status_code}")
            
            if r.status_code in [200, 201]:
                gid = r.json().get("id")
                if gid and self._wait(gid, out):
                    return "success"
            if "credit" in r.text.lower():
                self.credits_exhausted = True
                log("[LUMA] Credits exhausted!")
                return "exhausted"
        except Exception as e:
            log(f"[LUMA] Error: {e}")
        return "failed"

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

    def _concat(self, clips: list, out: str) -> bool:
        try:
            log(f"[LUMA] Concat {len(clips)} clips...")
            concat_file = "/tmp/concat.txt"
            with open(concat_file, "w") as f:
                for c in clips:
                    f.write(f"file '{c}'\n")
            r = subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_file, "-c", "copy", out],
                capture_output=True, timeout=60)
            if r.returncode == 0 and Path(out).exists():
                size = Path(out).stat().st_size
                log(f"[LUMA] Done! {size/1024/1024:.2f} MB")
                return size > 50000
        except Exception as e:
            log(f"[LUMA] Concat error: {e}")
        return False

class ReplicateClient:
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
            
            # 여러 모델 시도
            models = [
                ("minimax/video-01", {"prompt": prompt[:500], "prompt_optimizer": True}),
                ("wavymulder/luma-dream-machine", {"prompt": prompt[:500]}),
            ]
            
            for model_name, params in models:
                try:
                    log(f"[REPLICATE] Trying {model_name}...")
                    output = replicate.run(model_name, input=params)
                    log(f"[REPLICATE] Output: {type(output)} - {str(output)[:100]}")
                    
                    if output:
                        url = None
                        if isinstance(output, str):
                            url = output
                        elif isinstance(output, list) and len(output) > 0:
                            url = output[0]
                        elif hasattr(output, '__iter__'):
                            for item in output:
                                url = str(item)
                                break
                        
                        if url:
                            log(f"[REPLICATE] URL: {url[:80]}...")
                            if download_video(str(url), out, "REPLICATE"):
                                return True
                except Exception as e:
                    log(f"[REPLICATE] {model_name} error: {str(e)[:100]}")
                    if "402" in str(e) or "insufficient" in str(e).lower():
                        log("[REPLICATE] Payment issue, stopping")
                        return False
                    continue
                    
        except ImportError:
            log("[REPLICATE] SDK not installed! Run: pip install replicate")
        except Exception as e:
            log(f"[REPLICATE] Fatal error: {str(e)[:100]}")
        
        return False


class StabilityClient:
    def __init__(self):
        self.key = Config.STABILITY_API_KEY

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[STABILITY] No API key")
            return False
        
        log("[STABILITY] Starting...")
        try:
            # Step 1: 이미지 생성
            log("[STABILITY] Generating image...")
            img_r = requests.post(
                "https://api.stability.ai/v2beta/stable-image/generate/core",
                headers={"Authorization": f"Bearer {self.key}", "Accept": "image/*"},
                files={"none": ''},
                data={"prompt": prompt[:500], "output_format": "png", "aspect_ratio": "9:16"},
                timeout=120)
            
            log(f"[STABILITY] Image response: {img_r.status_code}")
            
            if img_r.status_code != 200:
                log(f"[STABILITY] Image failed: {img_r.text[:150]}")
                return False
            
            img_path = "/tmp/stab_img.png"
            with open(img_path, 'wb') as f:
                f.write(img_r.content)
            img_size = len(img_r.content) // 1024
            log(f"[STABILITY] Image saved ({img_size}KB)")
            
            # Step 2: Image-to-Video
            log("[STABILITY] Creating video...")
            with open(img_path, 'rb') as f:
                vid_r = requests.post(
                    "https://api.stability.ai/v2beta/image-to-video",
                    headers={"Authorization": f"Bearer {self.key}"},
                    files={"image": ("image.png", f, "image/png")},
                    data={"seed": 0, "cfg_scale": 1.8, "motion_bucket_id": 127},
                    timeout=120)
            
            log(f"[STABILITY] Video response: {vid_r.status_code}")
            
            if vid_r.status_code == 200:
                try:
                    data = vid_r.json()
                    gen_id = data.get("id")
                    log(f"[STABILITY] Generation ID: {gen_id}")
                    if gen_id:
                        return self._wait_for_result(gen_id, out)
                    else:
                        log(f"[STABILITY] No ID in response: {data}")
                except Exception as e:
                    log(f"[STABILITY] JSON parse error: {e}")
            else:
                log(f"[STABILITY] Video API failed: {vid_r.text[:150]}")
                
        except requests.exceptions.Timeout:
            log("[STABILITY] Request timeout")
        except Exception as e:
            log(f"[STABILITY] Error: {str(e)[:100]}")
        
        return False

    def _wait_for_result(self, gen_id: str, out: str) -> bool:
        start = time.time()
        poll_count = 0
        
        while time.time() - start < 600:
            poll_count += 1
            try:
                r = requests.get(
                    f"https://api.stability.ai/v2beta/image-to-video/result/{gen_id}",
                    headers={"Authorization": f"Bearer {self.key}", "Accept": "video/*"},
                    timeout=30)
                
                elapsed = int(time.time() - start)
                log(f"[STABILITY] Poll #{poll_count}: {r.status_code} ({elapsed}s)")
                
                if r.status_code == 202:
                    # 처리 중
                    pass
                    
                elif r.status_code == 200:
                    ct = r.headers.get("Content-Type", "")
                    content_len = len(r.content)
                    log(f"[STABILITY] Got 200, type={ct}, size={content_len}")
                    
                    if "video" in ct or content_len > 100000:
                        with open(out, 'wb') as f:
                            f.write(r.content)
                        size = Path(out).stat().st_size
                        log(f"[STABILITY] Done! {size/1024/1024:.2f} MB")
                        return size > 50000
                    
                    # JSON 응답 체크
                    try:
                        data = r.json()
                        log(f"[STABILITY] JSON response: {data}")
                        url = data.get("video") or data.get("output") or data.get("url")
                        if url:
                            return download_video(url, out, "STABILITY")
                    except:
                        pass
                    
                elif r.status_code == 404:
                    log(f"[STABILITY] Not ready yet ({elapsed}s)")
                    
                elif r.status_code == 500:
                    log(f"[STABILITY] Server error, retrying...")
                    
                else:
                    log(f"[STABILITY] Unexpected: {r.status_code} - {r.text[:100]}")
                    if r.status_code >= 400 and r.status_code < 500:
                        return False
                    
            except requests.exceptions.Timeout:
                log("[STABILITY] Poll timeout")
            except Exception as e:
                log(f"[STABILITY] Poll error: {e}")
            
            time.sleep(10)
        
        log("[STABILITY] Timeout after 10min")
        return False

# ============================================================
# Video Generator - 요일 기반 로테이션
# ============================================================
class VideoGenerator:
    def __init__(self):
        self.services = {}
        self.credits = {}

        luma_credits = check_luma_credits()
        stability_credits = check_stability_credits()
        
        if luma_credits is not None:
            self.credits["luma"] = luma_credits
        if stability_credits is not None:
            self.credits["stability"] = stability_credits

        if Config.LUMA_API_KEY and (luma_credits is None or luma_credits > 10):
            self.services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
        
        if Config.STABILITY_API_KEY and (stability_credits is None or stability_credits > 1):
            self.services["stability"] = StabilityClient()
            log("[INIT] Stability ✓")
        
        if Config.REPLICATE_API_TOKEN:
            self.services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")

        log(f"[INIT] {len(self.services)} services")

    def _get_order(self) -> list:
        """요일 기반 로테이션 - Luma 아끼기"""
        weekday = datetime.now().weekday()
    
        # Luma는 주말에만, 평일은 다른 서비스
        rotation = {
            0: ["stability", "replicate", "luma"],     # 월: Stability
            1: ["replicate", "stability", "luma"],     # 화: Replicate
            2: ["stability", "replicate", "luma"],     # 수: Stability
            3: ["replicate", "stability", "luma"],     # 목: Replicate
            4: ["stability", "replicate", "luma"],     # 금: Stability
            5: ["luma", "stability", "replicate"],     # 토: Luma
            6: ["luma", "replicate", "stability"],     # 일: Luma
        }
    
        order = rotation.get(weekday, ["stability", "replicate", "luma"])
    
        # 크레딧 없는 서비스는 뒤로
        final_order = []
        for svc in order:
            if svc in self.services:
                if svc == "luma" and self.credits.get("luma", 0) < 20:
                    continue
                if svc == "stability" and self.credits.get("stability", 0) < 3:
                    continue
                final_order.append(svc)
    
        # 나머지 추가
        for svc in self.services:
            if svc not in final_order:
                final_order.append(svc)
    
        log(f"[ROTATION] Day {weekday}: {' → '.join(final_order)}")
        return final_order

    def generate(self, prompt: str, out: str, product: dict = None) -> Tuple[bool, str]:
        order = self._get_order()

        for name in order:
            if name not in self.services:
                continue

            client = self.services[name]
            log(f"\n{'='*25}\n[GEN] {name.upper()}\n{'='*25}")

            try:
                if client.generate(prompt, out, product):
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
    """시각적 설명을 프롬프트에 포함"""
    name = product.get('product_name', 'product')
    visual = product.get('visual', '')
    context = product.get('product_context', {})
    features = context.get('features', [])
    
    parts = ["Cinematic commercial, shot on ARRI Alexa, anamorphic lens flare"]
    
    # 시각적 설명이 있으면 그대로 사용 (가장 중요!)
    if visual:
        parts.append(f"Scene: {visual}")
    else:
        parts.append(f"Product: {name}")
        if features:
            parts.append(f"Features: {', '.join(features[:2])}")
    
    parts.extend([
        "shallow depth of field, cinematic color grading",
        "smooth camera movement, professional lighting",
        "NO TEXT, NO LOGOS, NO WORDS, NO LETTERS on screen"
    ])
    
    prompt = ". ".join(parts)
    log(f"[PROMPT] {prompt[:80]}...")
    return prompt[:500]


# ============================================================
# Main
# ============================================================
def main():
    log(f"{'='*40}\n[SHORTS] v3.5 {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")
    
    credits = {}

    try:
        log("\n[0] Credits...")
        credits = check_all_credits()

        log("\n[1] Topic...")

        # 모듈 캐시 제거
        if 'shared.daily_topic' in sys.modules:
            del sys.modules['shared.daily_topic']

        try:
            from shared.daily_topic import load_shared_topic, get_log_buffer
            shared = load_shared_topic()
            
            # daily_topic 로그를 메인 버퍼에 추가
            topic_logs = get_log_buffer()
            _log_buffer.extend(topic_logs)
            
            product_name = shared.get("product_name", "Product")
            blog_topic = shared.get("blog_topic", "default")
            
            log(f"[TOPIC] Result: {blog_topic} → {product_name}")
            
            product = {
                "product_name": product_name,
                "tagline": f"Today's Pick: {product_name}",
                "blog_topic": blog_topic,
                "visual": shared.get("shorts_visual", ""),
                "product_context": shared.get("product_context", {}),
            }
            
        except Exception as e:
            log(f"[TOPIC] Error: {e}")
            import traceback
            log(traceback.format_exc()[:200])
            product = {
                "product_name": "Smart Lifestyle",
                "blog_topic": "default",
                "visual": "",
                "product_context": {},
            }

        name = product.get('product_name', 'Product')

        log("\n[2] Video...")
        prompt = build_prompt(product)
        log(f"[PROMPT] {prompt[:60]}...")
        
        generator = VideoGenerator()
        credits = generator.get_credits()
        success, svc = generator.generate(prompt, out, product)

        if not success:
            send_telegram(f"❌ 생성 실패\n\n📦 {name}", False, credits)
            return False

        log(f"\n[SUCCESS] {svc}")

        log("\n[3] Links...")
        topic_key = product.get("blog_topic", "").lower()
        topic_search = {
            "it-tech": "wireless earbuds",
            "music": "bluetooth headphones",
            "health": "fitness tracker",
            "fitness": "fitness tracker",
            "travel": "carry-on luggage",
            "coffee": "coffee maker",
            "book": "bestseller book",
            "movie": "streaming device",
        }
        search = topic_search.get(topic_key, name)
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
            error_msg = str(e)
            log(f"[UPLOAD] Error: {error_msg[:150]}")
            
            if "uploadLimitExceeded" in error_msg or "quota" in error_msg.lower():
                log("[UPLOAD] YouTube 일일 한도 초과!")
                send_telegram(f"🎬 영상 생성 완료!\n\n📦 {name}\n🎥 {svc}\n⚠️ YouTube 한도 초과 (내일 재시도)", True, credits)
            else:
                send_telegram(f"🎬 영상 생성, 업로드 실패\n\n📦 {name}\n🎥 {svc}\n❌ {error_msg[:80]}", False, credits)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        import traceback
        log(traceback.format_exc()[:400])
        send_telegram(f"실패: {str(e)[:150]}", False, credits)
        return False

if __name__ == "__main__":
    sys.exit(0 if main() else 1)
