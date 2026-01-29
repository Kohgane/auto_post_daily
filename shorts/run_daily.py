#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v4.3
- 모든 클라이언트 통일된 프롬프트
- Kling AI 추가
- Runway 추가
- 실사용 중심 스토리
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
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    KLINGAI_ACCESS_KEY = os.getenv("KLINGAI_ACCESS_KEY")
    KLINGAI_SECRET_KEY = os.getenv("KLINGAI_SECRET_KEY")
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


# 실사용 중심 스토리 템플릿
STORY_TEMPLATES = {
    "k-beauty": {
        "act1": "Close-up of bathroom vanity, hand reaching for elegant glass serum bottle, soft morning light through window",
        "act2": "Extreme close-up of golden serum drops falling onto fingertips, smooth texture visible, gentle touch on cheek",
        "act3": "Mirror reflection showing glowing healthy skin, gentle smile, hand touching soft radiant cheek",
        "emotion": "self-care, glow, confidence",
        "style": "macro shots, soft diffused lighting, bathroom setting"
    },
    "music": {
        "act1": "Close-up of premium headphones on desk, hand reaching to pick them up, sleek design visible",
        "act2": "Hands placing headphones over ears, adjusting for comfort, eyes closing peacefully",
        "act3": "Person relaxed with headphones, subtle head movement to music rhythm, peaceful smile",
        "emotion": "immersion, escape, audio bliss",
        "style": "intimate close-ups, warm indoor lighting"
    },
    "movie": {
        "act1": "Close-up of hand holding small streaming device, plugging it into TV HDMI port, cable connection detail",
        "act2": "TV screen lighting up with colorful streaming interface, hand holding remote, scrolling through content",
        "act3": "POV from couch: TV playing cinematic movie scene, popcorn bowl in foreground, cozy blanket visible",
        "emotion": "entertainment, comfort, movie night",
        "style": "screen glow lighting, cozy living room, evening atmosphere"
    },
    "coffee": {
        "act1": "Close-up of hand grinding fresh coffee beans, pour-over dripper on wooden counter, morning sunlight",
        "act2": "Hot water pouring from gooseneck kettle over coffee grounds, steam rising, dripping into glass carafe",
        "act3": "Hands wrapping around warm coffee mug, first sip, steam near face, satisfied expression",
        "emotion": "morning ritual, warmth, awakening",
        "style": "steam details, warm morning light, kitchen counter"
    },
    "fitness": {
        "act1": "Close-up of wrist, hand strapping on fitness tracker band, LED display lighting up with heart icon",
        "act2": "Arm with tracker during workout, sweat droplets visible, display showing heart rate numbers",
        "act3": "Post-workout, finger tapping tracker screen, stats displayed, towel on shoulder, satisfied look",
        "emotion": "progress, achievement, health",
        "style": "gym lighting, close-up on device, active movement"
    },
    "health": {
        "act1": "Morning bedside, hand reaching for fitness band on nightstand, putting it on wrist",
        "act2": "Walking outdoors, wrist with tracker visible, step count on display, nature background",
        "act3": "Evening relaxation, checking daily stats on tracker, phone syncing data, accomplished feeling",
        "emotion": "wellness, daily tracking, healthy habits",
        "style": "natural daylight, outdoor scenes, clean aesthetics"
    },
    "travel": {
        "act1": "Hands zipping up carry-on suitcase, passport placed on top, packing complete",
        "act2": "Rolling suitcase through airport terminal, smooth wheels on floor, departure signs visible",
        "act3": "Suitcase handle extended at scenic destination viewpoint, travel adventure beginning",
        "emotion": "adventure, freedom, exploration",
        "style": "travel locations, wide shots, golden hour"
    },
    "book": {
        "act1": "Hand selecting hardcover book from shelf, beautiful cover design visible, cozy room background",
        "act2": "Book open on lap, hands turning pages, reading glasses nearby, warm lamp light",
        "act3": "Person curled up reading, tea cup steaming beside book, completely absorbed, peaceful corner",
        "emotion": "escape, imagination, cozy reading",
        "style": "warm lamp lighting, cozy interior, book details"
    },
    "fashion": {
        "act1": "Elegant leather bag displayed on shelf, hand reaching to pick it up, quality material visible",
        "act2": "Adjusting bag strap on shoulder, checking mirror reflection, styling with outfit",
        "act3": "Walking confidently, bag swinging naturally, street style shot, urban background",
        "emotion": "style, confidence, fashion forward",
        "style": "fashion photography, urban setting, stylish angles"
    },
    "default": {
        "act1": "Close-up of product packaging being opened, hands revealing the item, first impression",
        "act2": "Hands actively using the product, key features demonstrated, practical application",
        "act3": "Product integrated into daily life, user satisfied, genuine real-world usage",
        "emotion": "discovery, practical use, satisfaction",
        "style": "product focus, natural lighting, authentic moments"
    }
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
        return
    try:
        if credits:
            message += f"\n\n💳 크레딧: {' | '.join([f'{k}: {v}' for k, v in credits.items()])}"
        important = [l for l in _log_buffer if "dreaming" not in l and "queued" not in l and "Poll" not in l]
        log_text = chr(10).join(important[-35:])[:3500]
        log_text = log_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        message += f"\n\n📋 로그:\n<code>{log_text}</code>"
        full_msg = f"{'✅' if success else '❌'} [Shorts]\n\n{message}"
        if len(full_msg) > 4096:
            full_msg = full_msg[:4080] + "...</code>"
        r = requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": full_msg, "parse_mode": "HTML"},
            timeout=15
        )
        if r.status_code == 200:
            _telegram_sent = True
    except Exception as e:
        log(f"[TELEGRAM] Error: {e}")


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

    @classmethod
    def generate_all(cls, kw: str) -> Dict[str, str]:
        return {"coupang": cls.generate_coupang_link(kw), "amazon": cls.generate_amazon_link(kw)}


def download_video(url: str, path: str, svc: str) -> bool:
    try:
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


def get_story_template(topic: str) -> dict:
    tk = topic.lower().replace(" ", "-").replace("_", "-")
    if tk in STORY_TEMPLATES:
        return STORY_TEMPLATES[tk]
    for key in STORY_TEMPLATES:
        if key in tk or tk in key:
            return STORY_TEMPLATES[key]
    return STORY_TEMPLATES["default"]


def build_act_prompt(act_desc: str, act_focus: str, name: str, visual: str, style: str) -> str:
    """통일된 Act 프롬프트 생성"""
    return f"""Realistic product commercial, professional camera:

{act_desc}

Product: {name}
Focus: {act_focus}
Style: {style}
Visual: {visual[:60]}

Requirements: Photorealistic, natural hand movements, shallow depth of field.
CRITICAL: NO TEXT, NO LETTERS, NO WORDS, NO SUBTITLES anywhere on screen."""[:500]


def concat_clips(clips: list, out: str, svc: str) -> bool:
    """클립 합치기 공통 함수"""
    try:
        if len(clips) == 0:
            return False
        if len(clips) == 1:
            import shutil
            shutil.copy(clips[0], out)
            log(f"[{svc}] Using single clip")
            return Path(out).stat().st_size > 50000
            
        log(f"[{svc}] Concat {len(clips)} clips...")
        with open("/tmp/concat.txt", "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")
        r = subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "/tmp/concat.txt", "-c", "copy", out],
            capture_output=True, timeout=120
        )
        if r.returncode == 0 and Path(out).exists():
            size = Path(out).stat().st_size
            log(f"[{svc}] Done! {size/1024/1024:.2f} MB ({len(clips)} clips)")
            return size > 50000
    except Exception as e:
        log(f"[{svc}] Concat error: {e}")
    return False


# ============================================================
# Video Clients - 모든 클라이언트 통일된 구조
# ============================================================

class BaseVideoClient:
    """기본 비디오 클라이언트"""
    name = "BASE"
    
    def get_acts(self, product: dict) -> list:
        """3-Act 구조 생성"""
        topic = product.get("blog_topic", "default") if product else "default"
        story = get_story_template(topic)
        visual = product.get("visual", "") if product else ""
        name = product.get("product_name", "product") if product else "product"
        style = story.get("style", "cinematic")
        
        return [
            ("Act 1", story["act1"], "product reveal, unboxing", name, visual, style),
            ("Act 2", story["act2"], "hands-on usage, demonstration", name, visual, style),
            ("Act 3", story["act3"], "satisfaction, real-life use", name, visual, style),
        ]


class KlingClient(BaseVideoClient):
    """Kling AI"""
    name = "KLING"
    
    def __init__(self):
        self.access_key = Config.KLINGAI_ACCESS_KEY
        self.secret_key = Config.KLINGAI_SECRET_KEY
        self.base_url = "https://api.klingai.com/v1"

    def _get_token(self) -> Optional[str]:
        if not self.access_key or not self.secret_key:
            return None
        try:
            import jwt
            now = int(time.time())
            payload = {"iss": self.access_key, "exp": now + 1800, "nbf": now - 5}
            return jwt.encode(payload, self.secret_key, algorithm="HS256")
        except:
            return None

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        token = self._get_token()
        if not token:
            log("[KLING] No credentials")
            return False
        
        log("[KLING] Starting...")
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        
        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/kling_{len(clips)}.mp4"
            act_prompt = build_act_prompt(act_desc, act_focus, name, visual, style)
            
            log(f"[KLING] {act_name}...")
            try:
                r = requests.post(f"{self.base_url}/videos/text2video",
                    headers=headers,
                    json={"model": "kling-v1", "prompt": act_prompt, "duration": "5", "aspect_ratio": "9:16"},
                    timeout=60)
                
                if r.status_code == 200:
                    task_id = r.json().get("data", {}).get("task_id")
                    if task_id and self._wait(task_id, clip_path, headers):
                        clips.append(clip_path)
                        log(f"[KLING] {act_name} ✓")
                else:
                    log(f"[KLING] {act_name} failed: {r.status_code}")
            except Exception as e:
                log(f"[KLING] {act_name} error: {str(e)[:50]}")
        
        return concat_clips(clips, out, "KLING")

    def _wait(self, task_id: str, out: str, headers: dict) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.base_url}/videos/text2video/{task_id}",
                    headers=headers, timeout=30)
                if r.status_code == 200:
                    data = r.json().get("data", {})
                    status = data.get("task_status", "")
                    if status == "succeed":
                        videos = data.get("task_result", {}).get("videos", [])
                        if videos:
                            return download_video(videos[0].get("url"), out, "KLING")
                    elif status == "failed":
                        return False
            except: pass
            time.sleep(10)
        return False


class RunwayClient(BaseVideoClient):
    """Runway Gen-3"""
    name = "RUNWAY"
    
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY
        self.base_url = "https://api.dev.runwayml.com/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[RUNWAY] No API key")
            return False
        
        log("[RUNWAY] Starting...")
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        
        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/runway_{len(clips)}.mp4"
            act_prompt = build_act_prompt(act_desc, act_focus, name, visual, style)
            
            log(f"[RUNWAY] {act_name}...")
            try:
                r = requests.post(f"{self.base_url}/text_to_video",
                    headers=headers,
                    json={"model": "gen3a_turbo", "prompt": act_prompt, "duration": 5, "ratio": "9:16"},
                    timeout=60)
                
                if r.status_code in [200, 201]:
                    task_id = r.json().get("id")
                    if task_id and self._wait(task_id, clip_path, headers):
                        clips.append(clip_path)
                        log(f"[RUNWAY] {act_name} ✓")
                else:
                    log(f"[RUNWAY] {act_name}: {r.status_code} - {r.text[:50]}")
            except Exception as e:
                log(f"[RUNWAY] {act_name} error: {str(e)[:50]}")
        
        return concat_clips(clips, out, "RUNWAY")

    def _wait(self, task_id: str, out: str, headers: dict) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.base_url}/tasks/{task_id}",
                    headers=headers, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "")
                    if status == "SUCCEEDED":
                        url = data.get("output", [None])[0]
                        if url:
                            return download_video(url, out, "RUNWAY")
                    elif status == "FAILED":
                        return False
            except: pass
            time.sleep(10)
        return False


class PolloClient(BaseVideoClient):
    """Pollo AI"""
    name = "POLLO"
    
    def __init__(self):
        self.key = Config.POLLO_API_KEY
        self.base_url = "https://pollo.ai/api/platform"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        
        log("[POLLO] Starting...")
        
        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/pollo_{len(clips)}.mp4"
            act_prompt = build_act_prompt(act_desc, act_focus, name, visual, style)
            
            log(f"[POLLO] {act_name}...")
            try:
                r = requests.post(f"{self.base_url}/generation/pollo/pollo-v2-0",
                    headers={"x-api-key": self.key, "Content-Type": "application/json"},
                    json={"input": {"prompt": act_prompt, "length": 5, "resolution": "720p"}},
                    timeout=60)
                
                if r.status_code == 200:
                    task_id = r.json().get("taskId")
                    if task_id and self._wait(task_id, clip_path):
                        clips.append(clip_path)
                        log(f"[POLLO] {act_name} ✓")
                else:
                    log(f"[POLLO] {r.status_code}: {r.text[:60]}")
                    if r.status_code == 403:
                        break
            except Exception as e:
                log(f"[POLLO] {act_name} error: {str(e)[:50]}")
        
        return concat_clips(clips, out, "POLLO")

    def _wait(self, task_id: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.base_url}/task/{task_id}",
                    headers={"x-api-key": self.key}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").lower()
                    if status in ["completed", "success", "done"]:
                        url = data.get("output", {}).get("video") or data.get("video_url")
                        if url:
                            return download_video(url, out, "POLLO")
                    elif status in ["failed", "error"]:
                        return False
            except: pass
            time.sleep(10)
        return False


class ReplicateClient(BaseVideoClient):
    """Replicate - MiniMax"""
    name = "REPLICATE"
    
    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            return False
        
        log("[REPLICATE] Starting...")
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            
            clips = []
            for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
                clip_path = f"/tmp/rep_{len(clips)}.mp4"
                act_prompt = build_act_prompt(act_desc, act_focus, name, visual, style)
                
                log(f"[REPLICATE] {act_name}...")
                try:
                    output = replicate.run("minimax/video-01",
                        input={"prompt": act_prompt, "prompt_optimizer": True})
                    
                    if hasattr(output, 'read'):
                        if save_video_direct(output.read(), clip_path, "REPLICATE"):
                            clips.append(clip_path)
                            log(f"[REPLICATE] {act_name} ✓")
                    elif isinstance(output, str) and output.startswith('http'):
                        if download_video(output, clip_path, "REPLICATE"):
                            clips.append(clip_path)
                            log(f"[REPLICATE] {act_name} ✓")
                except Exception as e:
                    log(f"[REPLICATE] {act_name}: {str(e)[:50]}")
                    if "402" in str(e):
                        break
            
            return concat_clips(clips, out, "REPLICATE")
        except ImportError:
            log("[REPLICATE] SDK not installed!")
        return False


class LumaClient(BaseVideoClient):
    """Luma AI"""
    name = "LUMA"
    
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        
        log("[LUMA] Starting...")
        
        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/luma_{len(clips)}.mp4"
            act_prompt = build_act_prompt(act_desc, act_focus, name, visual, style)
            
            log(f"[LUMA] {act_name}...")
            try:
                r = requests.post(f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                    json={"model": "ray-flash-2", "prompt": act_prompt, "aspect_ratio": "9:16"},
                    timeout=60)
                
                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, clip_path):
                        clips.append(clip_path)
                        log(f"[LUMA] {act_name} ✓")
                elif "credit" in r.text.lower():
                    log("[LUMA] Credits exhausted!")
                    break
            except Exception as e:
                log(f"[LUMA] {act_name}: {str(e)[:50]}")
        
        return concat_clips(clips, out, "LUMA")

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"{self.url}/generations/{gid}",
                    headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
                if r.status_code == 200:
                    d = r.json()
                    st = d.get("state", "")
                    if st == "completed":
                        url = d.get("assets", {}).get("video")
                        if url:
                            return download_video(url, out, "LUMA")
                    if st == "failed":
                        return False
            except: pass
            time.sleep(10)
        return False


class HuggingFaceClient(BaseVideoClient):
    """HuggingFace"""
    name = "HF"
    
    def __init__(self):
        self.token = Config.HUGGINGFACE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            return False
        
        log("[HF] Starting...")
        
        # HF는 단일 영상만 (3-Act 어려움)
        topic = product.get("blog_topic", "default") if product else "default"
        story = get_story_template(topic)
        name = product.get("product_name", "product") if product else "product"
        
        full_prompt = f"Product commercial: {name}. {story['act2']}. {story['style']}. NO TEXT."
        
        models = ["ali-vilab/text-to-video-ms-1.7b", "cerspense/zeroscope_v2_576w"]
        headers = {"Authorization": f"Bearer {self.token}"}
        
        for model in models:
            try:
                log(f"[HF] {model}...")
                r = requests.post(f"https://api-inference.huggingface.co/models/{model}",
                    headers=headers, json={"inputs": full_prompt[:200]}, timeout=300)
                
                if r.status_code == 200 and len(r.content) > 100000:
                    if save_video_direct(r.content, out, "HF"):
                        return True
            except Exception as e:
                log(f"[HF] {model}: {str(e)[:40]}")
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

        # 서비스 초기화 (우선순위 순)
        if Config.KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self.services["kling"] = KlingClient()
            log("[INIT] Kling ✓")
            
        if Config.RUNWAY_API_KEY:
            self.services["runway"] = RunwayClient()
            log("[INIT] Runway ✓")
            
        if Config.POLLO_API_KEY:
            self.services["pollo"] = PolloClient()
            log("[INIT] Pollo ✓")
            
        if Config.REPLICATE_API_TOKEN:
            self.services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")
        
        if Config.HUGGINGFACE_API_TOKEN:
            self.services["huggingface"] = HuggingFaceClient()
            log("[INIT] HuggingFace ✓")
        
        if Config.LUMA_API_KEY and (luma is None or luma > 50):
            self.services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
            
        log(f"[INIT] {len(self.services)} services")

    def _get_order(self) -> list:
        # Kling → Runway → Pollo → Replicate → HF → Luma
        order = ["kling", "runway", "pollo", "replicate", "huggingface", "luma"]
        return [s for s in order if s in self.services]

    def generate(self, prompt: str, out: str, product: dict = None) -> Tuple[bool, str]:
        order = self._get_order()
        log(f"[ROTATION] {' → '.join(order)}")
        
        for name in order:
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

def build_story_prompt(product: Dict[str, Any]) -> str:
    """메인 로깅용 + 전체 스토리 요약"""
    topic = product.get("blog_topic", "default")
    visual = product.get("visual", "")
    name = product.get("product_name", "product")
    story = get_story_template(topic)
    
    prompt = f"""3-Act Product Story for {name}:

Act 1: {story['act1'][:50]}...
Act 2: {story['act2'][:50]}...
Act 3: {story['act3'][:50]}...

Style: {story['style']}
Mood: {story['emotion']}
Visual: {visual[:50]}"""

    log(f"[PROMPT] 3-Act Story, topic: {topic}, mood: {story['emotion']}")
    return prompt


def build_act_prompt(act_desc: str, act_focus: str, name: str, visual: str, style: str) -> str:
    """각 Act별 실제 프롬프트 (AI에게 전달)"""
    return f"""Realistic product commercial, professional camera:

{act_desc}

Product: {name}
Focus: {act_focus}
Style: {style}
Visual: {visual[:60]}

Requirements:
- Photorealistic humans with natural hand movements
- Shallow depth of field, professional lighting
- Smooth cinematic motion
- Focus on HANDS interacting with PRODUCT

CRITICAL: ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO SUBTITLES anywhere on screen."""[:500]

def main():
    log(f"{'='*40}\n[SHORTS] v4.3 {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")
    credits = {}

    try:
        log("\n[0] Credits...")
        credits = check_all_credits()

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
            }
            log(f"[TOPIC] {product['blog_topic']} → {product['product_name']}")
        except Exception as e:
            log(f"[TOPIC] Error: {e}")
            product = {"product_name": "Product", "blog_topic": "default", "visual": ""}

        name = product['product_name']

        log("\n[2] Video (3-Act Story)...")
        prompt = build_story_prompt(product)
        log(f"[PROMPT] {prompt[:60]}...")
        
        generator = VideoGenerator()
        credits = generator.get_credits()
        success, svc = generator.generate(prompt, out, product)

        if not success:
            send_telegram(f"❌ 생성 실패\n\n📦 {name}", False, credits)
            return False

        log(f"\n[SUCCESS] {svc}")

        log("\n[3] Links...")
        topic_search = {"music": "headphones", "movie": "streaming device", "k-beauty": "korean skincare",
            "coffee": "coffee maker", "fitness": "fitness tracker", "travel": "luggage", "book": "bestseller", "fashion": "leather bag"}
        links = AffiliateLinkGenerator.generate_all(topic_search.get(product["blog_topic"].lower(), name))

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
            log(f"[UPLOAD] Error: {str(e)[:80]}")
            send_telegram(f"🎬 영상 완료, 업로드 실패\n\n📦 {name}\n🎥 {svc}", False, credits)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        send_telegram(f"실패: {e}", False, credits)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
