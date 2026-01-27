#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v3.1
- Failover 강화
- 크레딧 부족 시 즉시 다음 서비스로
- 클립 1개만 성공해도 실패 처리 → 다음 서비스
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


# ============================================================
# 주제별 스타일 프리셋
# ============================================================
STYLE_PRESETS = {
    "it-tech": {
        "style": "Futuristic tech commercial, clean minimal aesthetic",
        "lighting": "blue LED accents, sleek studio lighting, dark background with glow",
        "camera": "smooth gimbal movement, slow reveal, reflection shots on glass",
        "mood": "innovative, premium, cutting-edge technology",
        "scenes": [
            "Product rotating slowly on dark reflective surface, blue LED light reflection, smoke wisps",
            "Human hand picking up sleek device, screen glowing, modern minimalist office background",
            "Extreme close-up of premium materials, brushed metal and glass details, light reflecting",
        ]
    },
    "tech": {
        "style": "Futuristic tech commercial, clean minimal aesthetic",
        "lighting": "blue LED accents, sleek studio lighting, dark background with glow",
        "camera": "smooth gimbal movement, slow reveal, reflection shots on glass",
        "mood": "innovative, premium, cutting-edge technology",
        "scenes": [
            "Product rotating slowly on dark reflective surface, blue LED light reflection",
            "Human hand picking up device, screen illuminating face, modern desk setup",
            "Close-up premium build quality, metal and glass, satisfying details",
        ]
    },
    "k-beauty": {
        "style": "Soft Korean beauty commercial, dewy fresh glass-skin aesthetic",
        "lighting": "soft pink and white diffused light, morning window glow, dreamy ethereal",
        "camera": "gentle floating movement, macro shots of water droplets and textures",
        "mood": "fresh, hydrating, peaceful self-care ritual moment",
        "scenes": [
            "Crystal water droplets falling on glass bottle, splash ripples, soft pink background",
            "Delicate hands applying serum, dewy glowing skin texture, bright spa bathroom",
            "Product arranged on white marble with pink flowers, morning dew drops, dreamy bokeh",
        ]
    },
    "beauty": {
        "style": "Soft beauty commercial, dewy fresh aesthetic",
        "lighting": "soft diffused light, golden hour through sheer curtains",
        "camera": "gentle movement, macro skin texture, product details",
        "mood": "radiant, self-care, confidence",
        "scenes": [
            "Product bottle with light rays, water droplets on surface",
            "Hands applying product, smooth skin, bathroom mirror",
            "Final product shot with soft flowers and natural elements",
        ]
    },
    "travel": {
        "style": "Epic adventure travel commercial, wanderlust inspiration",
        "lighting": "golden hour magic, natural dramatic sunlight, scenic vistas",
        "camera": "dynamic drone shots, handheld adventure feel, sweeping landscapes",
        "mood": "freedom, adventure, exploration, life-changing journey",
        "scenes": [
            "Sleek luggage at airport terminal, dramatic sunrise through huge windows, anticipation",
            "Traveler walking through beautiful destination with product, mountain or beach vista behind",
            "Product placed on scenic overlook, epic landscape stretching to horizon, golden light",
        ]
    },
    "health": {
        "style": "Energetic fitness commercial, athletic motivation",
        "lighting": "bright natural gym light, dramatic sweat glistening, high energy",
        "camera": "dynamic tracking shots, slow-motion power moves, intense close-ups",
        "mood": "powerful, determined, transformation, peak performance",
        "scenes": [
            "Athlete hands strapping on fitness device, focused preparation, gym atmosphere",
            "Intense workout moment, muscles engaged, sweat drops, determined expression",
            "Cool down stretch, checking device stats, satisfied accomplished smile, sunrise",
        ]
    },
    "fitness": {
        "style": "Athletic performance commercial, motivation vibes",
        "lighting": "dramatic gym lighting, silhouette shots, energy",
        "camera": "action tracking, slow-motion impact, dynamic angles",
        "mood": "strength, determination, achievement",
        "scenes": [
            "Pre-workout preparation, putting on gear, focused mindset",
            "Peak action moment, full effort, powerful movement",
            "Victory moment, checking results, satisfaction",
        ]
    },
    "coffee": {
        "style": "Artisan coffee ritual commercial, warm comfort aesthetic",
        "lighting": "warm golden morning tones, steam catching sunlight, cozy atmosphere",
        "camera": "slow intimate close-ups, steam rising details, pour-over flow",
        "mood": "cozy, meditative, morning ritual sanctuary",
        "scenes": [
            "Rich coffee beans cascading in slow motion, close-up glossy texture, aromatic",
            "Hot steam swirling up from fresh cup, hands lovingly wrapping around warm mug",
            "Person savoring first sip by sunny window, peaceful morning, contentment",
        ]
    },
    "k-cafe": {
        "style": "Korean cafe aesthetic commercial, Instagram-worthy vibes",
        "lighting": "bright airy cafe light, natural window glow, clean minimal",
        "camera": "aesthetic angles, dessert close-ups, lifestyle moments",
        "mood": "trendy, photogenic, sweet indulgence",
        "scenes": [
            "Beautiful Korean dessert placed on aesthetic table, cafe interior background",
            "Hands holding pretty drink, taking photo moment, stylish setting",
            "Cozy cafe corner, product with pastry, warm afternoon light",
        ]
    },
    "fashion": {
        "style": "High fashion editorial commercial, luxury runway feel",
        "lighting": "dramatic spotlight contrast, editorial studio, bold shadows",
        "camera": "confident slow motion, model movement, striking angles",
        "mood": "elegant, aspirational, bold confidence, haute couture",
        "scenes": [
            "Luxury item on velvet pedestal, spotlight slowly revealing, dramatic shadow",
            "Elegant hand gracefully touching premium fabric, extreme detail texture shot",
            "Stylish person walking urban street with product, confident stride, city backdrop",
        ]
    },
    "living": {
        "style": "Modern home lifestyle commercial, interior design aesthetic",
        "lighting": "natural window light, warm afternoon glow, Scandinavian minimal",
        "camera": "smooth dolly through space, detail vignettes, lifestyle moments",
        "mood": "peaceful, organized, sanctuary, modern comfort",
        "scenes": [
            "Product in beautifully styled room corner, plants and books nearby, afternoon light",
            "Hands arranging or using item, cozy home environment, relaxed moment",
            "Wide shot of modern living space with product as accent, aspirational home",
        ]
    },
    "book": {
        "style": "Cozy reading sanctuary commercial, intellectual aesthetic",
        "lighting": "warm lamp glow, fireplace ambiance, rainy window light",
        "camera": "intimate close-ups, page details, peaceful stillness",
        "mood": "contemplative, cozy, knowledge, escape",
        "scenes": [
            "Book or reading product in cozy nook, warm blanket, steaming tea nearby",
            "Hands turning pages or using product, focused reading moment, soft light",
            "Reading corner vignette, stacked books, warm lamp, peaceful evening",
        ]
    },
    "music": {
        "style": "Music lifestyle commercial, audio experience aesthetic",
        "lighting": "concert vibes, neon accents, studio atmosphere, mood lighting",
        "camera": "rhythm-synced movement, close-up reactions, immersive feel",
        "mood": "emotional, immersive, musical journey, pure audio bliss",
        "scenes": [
            "Premium audio product with subtle light reflections, dark aesthetic background",
            "Person putting on headphones, closing eyes, lost in music moment, bliss",
            "Product hero shot with sound wave visualizations suggested, artistic composition",
        ]
    },
    "movie": {
        "style": "Cinematic home theater commercial, movie night magic",
        "lighting": "dramatic screen glow, dark room ambiance, cinema atmosphere",
        "camera": "epic reveals, reaction shots, immersive perspective",
        "mood": "excitement, immersion, blockbuster experience at home",
        "scenes": [
            "Home theater setup reveal, screen glowing in dark room, anticipation",
            "Family or person reacting to exciting scene, popcorn, engagement",
            "Product showcase with cinematic light, premium entertainment setup",
        ]
    },
    "photo": {
        "style": "Photography gear commercial, creative artist aesthetic",
        "lighting": "golden hour outdoor, studio creative lighting, artistic",
        "camera": "through-the-lens shots, creative angles, photographer POV",
        "mood": "creative, professional, capturing moments, artistic vision",
        "scenes": [
            "Camera or gear with beautiful bokeh background, premium build quality",
            "Photographer hands adjusting settings, preparing for perfect shot",
            "Final image being captured, beautiful subject, creative satisfaction",
        ]
    },
    "self-improvement": {
        "style": "Personal growth commercial, motivation and clarity",
        "lighting": "bright morning light, clean workspace, fresh start energy",
        "camera": "organized details, achievement moments, clarity focus",
        "mood": "motivated, organized, growth mindset, new chapter",
        "scenes": [
            "Planner or productivity tool on clean desk, morning coffee, fresh start",
            "Hands writing goals or using tool, focused determination, progress",
            "Accomplished moment, checked tasks, satisfied smile, bright future",
        ]
    },
    "blockchain": {
        "style": "Fintech future commercial, digital innovation aesthetic",
        "lighting": "blue and purple tech glow, data visualization, modern",
        "camera": "futuristic transitions, holographic feel, clean tech",
        "mood": "innovative, secure, future of finance, cutting edge",
        "scenes": [
            "Hardware wallet or tech on sleek surface, subtle digital elements",
            "Secure transaction moment, confidence, modern lifestyle",
            "Product with abstract tech background, trust and innovation",
        ]
    },
    "economy": {
        "style": "Professional business commercial, success aesthetic",
        "lighting": "bright office light, city skyline, executive feel",
        "camera": "confident movements, success imagery, professional",
        "mood": "professional, ambitious, wealth building, smart decisions",
        "scenes": [
            "Business product on executive desk, city view through window",
            "Professional using tool, focused work, success environment",
            "Achievement moment, growth charts suggested, confident future",
        ]
    },
    "parenting": {
        "style": "Warm family lifestyle commercial, nurturing moments",
        "lighting": "soft natural home light, warm golden tones, cozy",
        "camera": "gentle handheld, intimate family moments, authentic",
        "mood": "loving, supportive, joyful family life",
        "scenes": [
            "Parent and child moment, product naturally integrated, warm home",
            "Hands using product while caring for family, multitasking parent",
            "Happy family scene, product as helpful companion, peaceful home",
        ]
    },
    # 기본값
    "default": {
        "style": "Authentic lifestyle commercial, real-life premium feel",
        "lighting": "natural daylight, golden hour warmth, window light",
        "camera": "handheld authentic movement, gentle documentary style",
        "mood": "genuine, relatable, everyday luxury, real moments",
        "scenes": [
            "Human hands unboxing or discovering product, natural home setting, anticipation",
            "Person genuinely using product, candid real moment, natural smile",
            "Product beauty shot on natural surface, soft bokeh, lifestyle context",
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
        # 크레딧 정보 추가
        if credits and isinstance(credits, dict):
            credit_str = " | ".join([f"{k}: {v}" for k, v in credits.items()])
            message += f"\n\n💳 크레딧: {credit_str}"
        
        logs = [l for l in _log_buffer if any(k in l for k in
            ["[RUNWAY]", "[LUMA]", "[PIKA]", "[KLING]", "[REPLICATE]", "[STABILITY]",
             "[SUCCESS]", "[FAILED]", "[DONE]", "[ROTATION]", "[TOPIC]", "[STYLE]",
             "[CREDITS]", "error", "Error"])][-15:]
        if logs:
            message += f"\n\n📋 로그:\n<code>{chr(10).join(logs)[:1500]}</code>"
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
# Credit Monitoring
# ============================================================
def check_luma_credits() -> Optional[float]:
    """Luma 크레딧 잔액 확인"""
    if not Config.LUMA_API_KEY:
        return None
    try:
        r = requests.get(
            "https://api.lumalabs.ai/dream-machine/v1/credits",
            headers={"Authorization": f"Bearer {Config.LUMA_API_KEY}"},
            timeout=10
        )
        if r.status_code == 200:
            data = r.json()
            balance = data.get("credit_balance", data.get("credits"))
            if balance is not None:
                log(f"[CREDITS] Luma: {balance:.2f} remaining")
                return float(balance)
    except Exception as e:
        log(f"[CREDITS] Luma error: {e}")
    return None


def check_stability_credits() -> Optional[float]:
    """Stability 크레딧 잔액 확인"""
    if not Config.STABILITY_API_KEY:
        return None
    try:
        r = requests.get(
            "https://api.stability.ai/v1/user/balance",
            headers={"Authorization": f"Bearer {Config.STABILITY_API_KEY}"},
            timeout=10
        )
        if r.status_code == 200:
            data = r.json()
            balance = data.get("credits")
            if balance is not None:
                log(f"[CREDITS] Stability: {balance:.2f} remaining")
                return float(balance)
    except Exception as e:
        log(f"[CREDITS] Stability error: {e}")
    return None


def check_all_credits() -> dict:
    """모든 서비스 크레딧 체크"""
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
    """주제에 맞는 스타일 프리셋 가져오기"""
    topic_key = topic.lower().replace(" ", "-").replace("_", "-")
    
    if topic_key in STYLE_PRESETS:
        return STYLE_PRESETS[topic_key]
    
    for key in STYLE_PRESETS:
        if key in topic_key or topic_key in key:
            return STYLE_PRESETS[key]
    
    return STYLE_PRESETS["default"]


# ============================================================
# Video Generation Clients - Failover 강화
# ============================================================

class LumaClient:
    """Luma AI - 크레딧 부족 시 즉시 False 반환"""
    
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"
        self.credits_exhausted = False  # 크레딧 소진 플래그

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[LUMA] No API key")
            return False
        
        if self.credits_exhausted:
            log("[LUMA] Credits already exhausted, skipping")
            return False
        
        log("[LUMA] Starting...")
        
        topic = product.get("blog_topic", "default") if product else "default"
        preset = get_style_preset(topic)
        log(f"[STYLE] {topic} → {preset['mood'][:30]}...")
        
        # 1차: 스토리 프롬프트로 시도
        story_prompt = self._build_story_prompt(prompt, preset)
        result = self._generate_single(story_prompt, out, "ray-2")
        
        if result == "credits_exhausted":
            return False
        
        if result == "success":
            duration = self._get_video_duration(out)
            if duration >= 8:
                log(f"[LUMA] Story video success ({duration:.1f}s)")
                return True
            log(f"[LUMA] Video too short ({duration:.1f}s), trying multi-clip...")
        
        # 2차: 멀티 클립 Failover
        return self._generate_multi_clip(prompt, preset, product, out)

    def _build_story_prompt(self, base_prompt: str, preset: dict) -> str:
        return f"""{base_prompt}

COMMERCIAL STYLE: {preset['style']}
LIGHTING: {preset['lighting']}
CAMERA: {preset['camera']}
MOOD: {preset['mood']}

SCENE FLOW:
1. Opening - Discovery/Reveal moment
2. Middle - Product in use, lifestyle context  
3. Ending - Hero shot, aspirational finish

Smooth transitions between scenes.
NO TEXT. NO LOGOS. NO WORDS. Pure visual storytelling."""[:1000]

    def _generate_multi_clip(self, base_prompt: str, preset: dict, product: dict, out: str) -> bool:
        product_name = product.get("product_name", "product") if product else "product"
        
        log(f"[LUMA] Multi-clip mode ({preset['mood'][:20]}...)")
        
        scene_prompts = []
        for scene_desc in preset["scenes"]:
            prompt = f"""{scene_desc}
Product: {product_name}.
Style: {preset['style']}.
Lighting: {preset['lighting']}.
Camera: {preset['camera']}.
Mood: {preset['mood']}.
NO TEXT. NO LOGOS. NO WORDS. NO LETTERS. Pure visual only."""
            scene_prompts.append(prompt[:500])
        
        clips = []
        for i, scene_prompt in enumerate(scene_prompts):
            clip_path = f"/tmp/luma_clip_{i}.mp4"
            log(f"[LUMA] Generating clip {i+1}/{len(scene_prompts)}...")
            
            result = self._generate_single(scene_prompt, clip_path, "ray-flash-2")
            
            if result == "credits_exhausted":
                log("[LUMA] Credits exhausted during multi-clip, stopping")
                break
            elif result == "success":
                clips.append(clip_path)
            else:
                log(f"[LUMA] Clip {i+1} failed")
        
        # 최소 2개 클립 필요
        if len(clips) >= 2:
            return self._concat_clips(clips, out)
        
        # 클립 1개 이하면 실패 → Failover
        log(f"[LUMA] Only {len(clips)} clip(s), not enough. Failover to next service.")
        return False

    def _generate_single(self, prompt: str, out: str, model: str = "ray-2") -> str:
        """반환값: 'success', 'failed', 'credits_exhausted'"""
        try:
            log(f"[LUMA] Model: {model}")
            r = requests.post(
                f"{self.url}/generations",
                headers={"Authorization": f"Bearer {self.key}",
                         "Content-Type": "application/json"},
                json={
                    "model": model,
                    "prompt": prompt[:500],
                    "aspect_ratio": "9:16",
                    "loop": False
                },
                timeout=60)
            log(f"[LUMA] Status: {r.status_code}")
            
            if r.status_code in [200, 201]:
                gid = r.json().get("id")
                if gid and self._wait(gid, out):
                    return "success"
                return "failed"
            elif r.status_code in [400, 402]:
                error_text = r.text.lower()
                if "insufficient credits" in error_text or "credit" in error_text:
                    log("[LUMA] Credits exhausted!")
                    self.credits_exhausted = True
                    return "credits_exhausted"
                log(f"[LUMA] Error: {r.text[:200]}")
                return "failed"
            else:
                log(f"[LUMA] Error: {r.text[:200]}")
                return "failed"
        except Exception as e:
            log(f"[LUMA] {e}")
            return "failed"

    def _concat_clips(self, clips: list, out: str) -> bool:
        try:
            log(f"[LUMA] Concatenating {len(clips)} clips...")
            
            concat_file = "/tmp/luma_concat.txt"
            with open(concat_file, "w") as f:
                for clip in clips:
                    f.write(f"file '{clip}'\n")
            
            cmd = [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_file,
                "-c", "copy",
                out
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=60)
            
            if result.returncode == 0 and Path(out).exists():
                size = Path(out).stat().st_size
                log(f"[LUMA] Concat success! {size/1024/1024:.2f} MB")
                return size > 50000
            else:
                log(f"[LUMA] FFmpeg error: {result.stderr.decode()[:200]}")
        except Exception as e:
            log(f"[LUMA] Concat error: {e}")
        return False

    def _get_video_duration(self, path: str) -> float:
        try:
            cmd = [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                path
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=10)
            return float(result.stdout.decode().strip())
        except:
            return 5.0

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(
                    f"{self.url}/generations/{gid}",
                    headers={"Authorization": f"Bearer {self.key}"},
                    timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    state = data.get("state", "")
                    log(f"[LUMA] {state} ({int(time.time()-start)}s)")
                    if state == "completed":
                        url = data.get("assets", {}).get("video")
                        if url:
                            return download_video(url, out, "LUMA")
                    if state == "failed":
                        reason = data.get("failure_reason", "unknown")
                        log(f"[LUMA] Failed: {reason}")
                        if "credit" in reason.lower():
                            self.credits_exhausted = True
                        return False
            except:
                pass
            time.sleep(10)
        return False


class StabilityClient:
    """Stability AI - 수정된 API 엔드포인트"""
    
    def __init__(self):
        self.key = Config.STABILITY_API_KEY

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[STABILITY] No API key")
            return False
        
        log("[STABILITY] Starting...")
        
        # 방법 1: Image-to-Video (가장 안정적)
        if self._try_image_to_video(prompt, out):
            return True
        
        log("[STABILITY] All methods failed")
        return False

    def _try_image_to_video(self, prompt: str, out: str) -> bool:
        """이미지 생성 후 비디오 변환"""
        try:
            # Step 1: 이미지 생성
            log("[STABILITY] Generating image...")
            img_response = requests.post(
                "https://api.stability.ai/v2beta/stable-image/generate/sd3",
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "Accept": "image/*"
                },
                files={"none": ''},
                data={
                    "prompt": prompt[:500],
                    "output_format": "png",
                    "aspect_ratio": "9:16",
                    "model": "sd3-large"
                },
                timeout=120
            )
            
            # SD3 실패하면 Core로 시도
            if img_response.status_code != 200:
                log(f"[STABILITY] SD3 failed ({img_response.status_code}), trying Core...")
                img_response = requests.post(
                    "https://api.stability.ai/v2beta/stable-image/generate/core",
                    headers={
                        "Authorization": f"Bearer {self.key}",
                        "Accept": "image/*"
                    },
                    files={"none": ''},
                    data={
                        "prompt": prompt[:500],
                        "output_format": "png",
                        "aspect_ratio": "9:16"
                    },
                    timeout=120
                )
            
            if img_response.status_code != 200:
                log(f"[STABILITY] Image gen failed: {img_response.status_code}")
                return False
            
            img_path = "/tmp/stability_input.png"
            with open(img_path, 'wb') as f:
                f.write(img_response.content)
            log(f"[STABILITY] Image saved ({len(img_response.content)/1024:.1f} KB)")
            
            # Step 2: Image-to-Video
            log("[STABILITY] Starting video generation...")
            with open(img_path, 'rb') as img_file:
                vid_response = requests.post(
                    "https://api.stability.ai/v2beta/image-to-video",
                    headers={"Authorization": f"Bearer {self.key}"},
                    files={"image": ("image.png", img_file, "image/png")},
                    data={
                        "seed": 0,
                        "cfg_scale": 2.5,
                        "motion_bucket_id": 127
                    },
                    timeout=120
                )
            
            log(f"[STABILITY] Video API response: {vid_response.status_code}")
            
            if vid_response.status_code == 200:
                data = vid_response.json()
                generation_id = data.get("id")
                if generation_id:
                    log(f"[STABILITY] Generation ID: {generation_id}")
                    return self._wait_for_result(generation_id, out)
                else:
                    log(f"[STABILITY] No generation ID in response: {data}")
            else:
                log(f"[STABILITY] Video gen failed: {vid_response.text[:200]}")
                
        except Exception as e:
            log(f"[STABILITY] Error: {str(e)[:150]}")
        return False

    def _wait_for_result(self, generation_id: str, out: str) -> bool:
        """결과 대기"""
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(
                    f"https://api.stability.ai/v2beta/image-to-video/result/{generation_id}",
                    headers={
                        "Authorization": f"Bearer {self.key}",
                        "Accept": "video/*"
                    },
                    timeout=30
                )
                
                if r.status_code == 202:
                    log(f"[STABILITY] Processing... ({int(time.time()-start)}s)")
                elif r.status_code == 200:
                    # Content-Type 확인
                    content_type = r.headers.get("Content-Type", "")
                    if "video" in content_type or len(r.content) > 100000:
                        with open(out, 'wb') as f:
                            f.write(r.content)
                        size = Path(out).stat().st_size
                        log(f"[STABILITY] Done! {size/1024/1024:.2f} MB")
                        return size > 50000
                    else:
                        # JSON 응답일 수 있음
                        try:
                            data = r.json()
                            if data.get("video"):
                                return download_video(data["video"], out, "STABILITY")
                        except:
                            pass
                        log(f"[STABILITY] Unexpected response: {r.text[:100]}")
                elif r.status_code == 404:
                    log(f"[STABILITY] Not found yet... ({int(time.time()-start)}s)")
                else:
                    log(f"[STABILITY] Status {r.status_code}: {r.text[:100]}")
                    if r.status_code >= 400:
                        return False
                        
            except Exception as e:
                log(f"[STABILITY] Wait error: {e}")
            time.sleep(10)
        
        log("[STABILITY] Timeout")
        return False

class ReplicateClient:
    """Replicate - 수정된 모델/파라미터"""
    
    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            log("[REPLICATE] No API token")
            return False
        
        log("[REPLICATE] Starting...")
        
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            
            # 작동하는 모델들 (2024년 기준)
            models_to_try = [
                # MiniMax Video-01
                {
                    "model": "minimax/video-01",
                    "input": {
                        "prompt": prompt[:500],
                        "prompt_optimizer": True,
                    }
                },
                # Kling AI
                {
                    "model": "fofr/kling-video",
                    "input": {
                        "prompt": prompt[:500],
                        "duration": 5,
                        "aspect_ratio": "9:16",
                    }
                },
                # Luma via Replicate
                {
                    "model": "luma/ray",
                    "input": {
                        "prompt": prompt[:500],
                        "aspect_ratio": "9:16",
                    }
                },
                # Hunyuan Video
                {
                    "model": "tencent/hunyuan-video",
                    "input": {
                        "prompt": prompt[:500],
                        "width": 544,
                        "height": 960,
                    }
                },
            ]
            
            for model_config in models_to_try:
                model_name = model_config["model"]
                input_params = model_config["input"]
                
                try:
                    log(f"[REPLICATE] Trying: {model_name}")
                    output = replicate.run(model_name, input=input_params)
                    
                    if output:
                        # output이 URL이거나 리스트일 수 있음
                        url = None
                        if isinstance(output, str):
                            url = output
                        elif isinstance(output, list) and len(output) > 0:
                            url = output[0]
                        elif hasattr(output, 'url'):
                            url = output.url
                        
                        if url:
                            log(f"[REPLICATE] Got URL: {str(url)[:80]}...")
                            if download_video(str(url), out, "REPLICATE"):
                                return True
                                
                except Exception as e:
                    error_str = str(e).lower()
                    log(f"[REPLICATE] {model_name}: {str(e)[:80]}")
                    
                    # 심각한 에러면 중단
                    if any(x in error_str for x in ["402", "payment", "billing", "quota"]):
                        log("[REPLICATE] Payment/quota issue, stopping")
                        return False
                    
                    # 404는 모델 없음, 다음 시도
                    if "404" in str(e) or "not found" in error_str:
                        continue
                    
                    # 422는 파라미터 문제, 다음 시도
                    if "422" in str(e) or "validation" in error_str:
                        continue
                        
        except ImportError:
            log("[REPLICATE] SDK not installed")
        except Exception as e:
            log(f"[REPLICATE] Error: {str(e)[:100]}")
        
        return False

class RunwayClient:
    """Runway ML"""
    
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[RUNWAY] No API key")
            return False
        
        log("[RUNWAY] Starting...")
        try:
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.key
            client = RunwayML()
            
            # 모델명 시도 (API 문서에 따라 조정 필요)
            models = ["gen3a_turbo", "gen-3-alpha-turbo", "gen3_alpha_turbo"]
            
            for model in models:
                try:
                    log(f"[RUNWAY] Model: {model}")
                    task = client.text_to_video.create(
                        model=model,
                        prompt_text=prompt[:500],
                        ratio="9:16",
                        duration=5
                    )
                    result = task.wait_for_task_output()
                    if result:
                        url = result.get("output") or result.get("url")
                        if isinstance(url, list):
                            url = url[0]
                        if url and download_video(url, out, "RUNWAY"):
                            return True
                except Exception as e:
                    error_str = str(e).lower()
                    log(f"[RUNWAY] {model}: {str(e)[:100]}")
                    if "credits" in error_str or "402" in str(e):
                        log("[RUNWAY] Credits exhausted")
                        break
                    # invalid_value는 모델명 문제, 다음 시도
                    if "invalid_value" in error_str:
                        continue
                        
        except ImportError:
            log("[RUNWAY] SDK not installed")
        except Exception as e:
            log(f"[RUNWAY] Error: {str(e)[:100]}")
        return False


# ============================================================
# Video Generator - Failover 강화
# ============================================================
class VideoGenerator:
    def __init__(self):
        self.all_services = {}
        self.credits = {}

        # 크레딧 체크 먼저
        luma_credits = check_luma_credits()
        stability_credits = check_stability_credits()
        
        if luma_credits is not None:
            self.credits["luma"] = luma_credits
        if stability_credits is not None:
            self.credits["stability"] = stability_credits

        # 서비스 초기화 (크레딧 있는 것만)
        if Config.LUMA_API_KEY:
            if luma_credits is None or luma_credits > 10:  # 최소 10 크레딧
                self.all_services["luma"] = LumaClient()
                log("[INIT] Luma ✓")
            else:
                log(f"[INIT] Luma ✗ (credits: {luma_credits:.1f})")
        
        if Config.STABILITY_API_KEY:
            if stability_credits is None or stability_credits > 1:  # 최소 1 크레딧
                self.all_services["stability"] = StabilityClient()
                log("[INIT] Stability ✓")
            else:
                log(f"[INIT] Stability ✗ (credits: {stability_credits:.1f})")
        
        if Config.REPLICATE_API_TOKEN:
            self.all_services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")
        
        if Config.RUNWAY_API_KEY:
            self.all_services["runway"] = RunwayClient()
            log("[INIT] Runway ✓")

        log(f"[INIT] {len(self.all_services)} services ready")

    def _get_order(self) -> list:
        """크레딧 기반 우선순위"""
        # 크레딧 많은 순으로 정렬
        order = []
        
        # Luma 크레딧 충분하면 먼저
        if self.credits.get("luma", 0) > 50:
            order.append("luma")
        
        # Stability 다음
        if self.credits.get("stability", 0) > 5:
            order.append("stability")
        
        # Replicate (pay-as-you-go)
        order.append("replicate")
        
        # Runway
        order.append("runway")
        
        # Luma 크레딧 적으면 나중에
        if "luma" not in order and "luma" in self.all_services:
            order.append("luma")
        
        # Stability 크레딧 적으면 나중에
        if "stability" not in order and "stability" in self.all_services:
            order.append("stability")
        
        log(f"[ROTATION] Order: {' → '.join(order)}")
        return order

    def generate(self, prompt: str, out: str, product: dict = None) -> Tuple[bool, str]:
        order = self._get_order()

        for name in order:
            if name not in self.all_services:
                continue

            client = self.all_services[name]
            log(f"\n{'='*30}\n[GEN] {name.upper()}\n{'='*30}")

            try:
                if client.generate(prompt, out, product):
                    return True, name.capitalize()
                else:
                    log(f"[GEN] {name} failed, trying next...")
            except Exception as e:
                log(f"[GEN] {name} error: {e}")

        return False, "None"
    
    def get_credits(self) -> dict:
        return self.credits


# ============================================================
# Prompt Builder
# ============================================================
def build_prompt(product: Dict[str, Any]) -> str:
    """
    영화급 시네마틱 프롬프트 생성
    크롤링 컨텍스트 기반
    """
    name = product.get('product_name', 'premium product')
    visual = product.get('visual', '')
    context = product.get('product_context', {})
    
    # 컨텍스트에서 추가 정보 추출
    features = context.get('features', [])
    scenarios = context.get('scenarios', [])
    colors = context.get('colors', [])
    
    # 영화급 프롬프트 구성
    prompt_parts = []
    
    # 1. 촬영 스타일
    prompt_parts.append("Cinematic commercial film, shot on ARRI Alexa, anamorphic lens flare")
    
    # 2. 제품 설명 (컨텍스트 기반)
    product_desc = f"Product: {name}"
    if features:
        product_desc += f" ({', '.join(features[:2])})"
    if colors:
        product_desc += f", {colors[0]} color"
    prompt_parts.append(product_desc)
    
    # 3. 씬 설명
    if visual:
        prompt_parts.append(f"Scene: {visual}")
    
    # 4. 영화적 요소
    cinematic_elements = [
        "shallow depth of field, bokeh background",
        "professional color grading, teal and orange tones",
        "smooth dolly movement, elegant camera motion",
        "dramatic lighting, rim light on product",
        "8K resolution, photorealistic quality",
    ]
    prompt_parts.append(random.choice(cinematic_elements))
    
    # 5. 분위기
    mood_by_scenario = {
        "travel": "sense of adventure and freedom, wanderlust feeling",
        "office": "professional success, ambitious mood",
        "outdoor": "epic and breathtaking, adventure spirit", 
        "gym": "powerful energy, determination and strength",
        "home": "cozy comfort, peaceful relaxation",
        "cafe": "warm and inviting, morning ritual bliss",
    }
    
    if scenarios:
        mood = mood_by_scenario.get(scenarios[0], "aspirational luxury lifestyle")
        prompt_parts.append(mood)
    else:
        prompt_parts.append("premium luxury, aspirational lifestyle")
    
    # 6. 필수 규칙
    prompt_parts.append("NO TEXT, NO LOGOS, NO WORDS, NO LETTERS, NO NUMBERS on screen")
    
    # 조합
    prompt = ". ".join(prompt_parts)
    
    return prompt[:500]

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
            credit_msg = " | ".join([f"{k}: {v}" for k, v in credits.items()])
            log(f"[CREDITS] {credit_msg}")
        else:
            log("[CREDITS] No credit info available")

        log("\n[1] Product (블로그 연동)...")

        try:
            from shared.daily_topic import load_shared_topic
            shared = load_shared_topic()

            product = {
                "product_name": shared.get("product_name", shared.get("shorts_category", "Product")),
                "tagline": f"Today's Pick: {shared.get('product_name', 'Premium')}",
                "emotional_hook": "Discover the best for you",
                "blog_topic": shared.get("blog_topic", "default"),
                "visual": shared.get("shorts_visual", ""),
                "product_context": shared.get("product_context", {}),  # 추가!
            }
            log(f"[TOPIC] {shared.get('blog_topic')} → {product['product_name']}")

        except Exception as e:
            log(f"[TOPIC] Shared topic failed: {e}")
            product = {
                "product_name": "Smart Lifestyle",
                "tagline": "Upgrade Your Life",
                "emotional_hook": "Innovation meets elegance",
                "blog_topic": "default",
                "visual": "",
            }

        name = product.get('product_name', 'Product')
        topic = product.get('blog_topic', 'default')
        log(f"[STORY] {name} (style: {topic})")

        log("\n[2] Generate video...")
        prompt = build_prompt(product)
        log(f"[PROMPT] {prompt[:80]}...")
        
        generator = VideoGenerator()
        credits = generator.get_credits()  # 최신 크레딧 정보
        success, svc = generator.generate(prompt, out, product)

        if not success:
            send_telegram(f"❌ 영상 생성 실패\n\n📦 {name}\n💡 모든 AI 서비스 실패", False, credits)
            return False

        log(f"\n[SUCCESS] {svc}")
        if not Path(out).exists() or Path(out).stat().st_size < 50000:
            raise Exception("Invalid video file")

        log("\n[3] Affiliate links...")

        # 검색어 결정 - Fallback인 경우 주제 기반
        search_keyword = name
        topic_key = product.get("blog_topic", "").lower().replace(" ", "-")

        # 주제별 검색어 매핑
        topic_search_keywords = {
            "it-tech": "wireless earbuds bluetooth",
            "tech": "smartwatch fitness tracker",
            "travel": "carry-on luggage suitcase",
            "health": "fitness tracker band",
            "fitness": "fitness tracker smartwatch",
            "k-beauty": "korean skincare serum",
            "beauty": "skincare set",
            "fashion": "leather bag crossbody",
            "coffee": "pour over coffee maker",
            "k-cafe": "coffee dripper set",
            "book": "bestseller book",
            "living": "desk lamp LED",
            "music": "bluetooth speaker portable",
            "movie": "streaming device 4K",
            "photo": "mirrorless camera",
            "parenting": "baby monitor camera",
            "self-improvement": "planner productivity",
            "blockchain": "hardware wallet crypto",
            "economy": "investment book",
        }

        # Fallback 제품이면 주제 기반 검색어 사용
        if "Essential" in name or "Premium" in name or "Kit" in name:
            for key, kw in topic_search_keywords.items():
                if key in topic_key:
                    search_keyword = kw
                    break
            if search_keyword == name:
                search_keyword = topic_key.replace("-", " ")

        log(f"[LINKS] Search: {search_keyword}")
        links = AffiliateLinkGenerator.generate_all(search_keyword)

        log("\n[4] Upload to YouTube...")
        title = f"{name} - {product.get('tagline', '')}"[:100]
        desc = f"""{product.get('emotional_hook', '')}

✨ {name}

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
            send_telegram(f"영상 생성 완료, 업로드 실패\n\n🎥 {svc}\n❌ {str(e)[:100]}", False, credits)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        import traceback
        log(traceback.format_exc()[:500])
        send_telegram(f"실패: {str(e)[:200]}", False, credits)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
