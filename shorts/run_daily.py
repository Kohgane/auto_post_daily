#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v4.4
- 영상 길이 10초 (2배)
- Runway 헤더 수정
- 검색어 디테일
- 텔레그램 주제 매칭 표시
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


# 스토리 + 제품 밸런스
STORY_TEMPLATES = {
    "k-beauty": {
        "act1": "Woman looking in mirror touching dry skin, worried expression, morning bathroom light",
        "act2": "Hands opening elegant serum bottle, golden drops on fingers, applying to cheek with care",
        "act3": "Same woman hours later, glowing skin in sunlight, confident smile, touching radiant face",
        "emotion": "transformation, glow-up",
        "style": "before/after feel, skincare ritual",
        "search": "korean skincare serum hyaluronic acid vitamin c"
    },
    "music": {
        "act1": "Person on crowded subway, stressed face, noise everywhere, desperate for escape",
        "act2": "Putting on premium headphones, closing eyes, world fading to blur, music taking over",
        "act3": "Walking through same crowd now, peaceful smile, in their own world, headphones visible",
        "emotion": "escape, personal sanctuary",
        "style": "noisy vs peaceful contrast, urban setting",
        "search": "wireless noise cancelling headphones bluetooth over ear"
    },
    "movie": {
        "act1": "Person coming home exhausted, rain outside, dark empty apartment, seeking comfort",
        "act2": "Hand plugging in streaming stick, TV glowing to life, grabbing blanket and snacks",
        "act3": "Cozy on couch, face lit by screen, completely absorbed, laughing at movie scene",
        "emotion": "cozy escape, comfort",
        "style": "rainy night, warm glow, living room comfort",
        "search": "4k streaming device smart tv stick hdr"
    },
    "coffee": {
        "act1": "Groggy morning, person stumbling to kitchen, desperate need for caffeine",
        "act2": "Hands preparing pour-over, hot water spiral, steam rising, coffee dripping slowly",
        "act3": "First sip by window, sunrise, eyes widening with satisfaction, peaceful morning achieved",
        "emotion": "morning ritual, awakening",
        "style": "golden morning light, steam close-ups",
        "search": "pour over coffee maker dripper gooseneck kettle"
    },
    "k-cafe": {
        "act1": "Rushed morning, grabbing bad instant coffee, unsatisfied grimace",
        "act2": "Weekend: carefully setting up artisan dripper, patient brewing, enjoying the process",
        "act3": "Sipping perfect cup on sunny balcony, genuine contentment, slow living moment",
        "emotion": "slow living, craft appreciation",
        "style": "rush vs calm contrast, artisan process",
        "search": "artisan coffee dripper hand drip pour over set"
    },
    "fitness": {
        "act1": "Person struggling with stairs, out of breath, deciding to make a change",
        "act2": "Workout montage, fitness tracker on wrist showing heart rate, sweat and determination",
        "act3": "Weeks later, running up same stairs easily, checking achievement on tracker, proud smile",
        "emotion": "transformation, achievement",
        "style": "before/after energy, workout intensity",
        "search": "fitness tracker smart band heart rate monitor waterproof"
    },
    "health": {
        "act1": "Tossing in bed unable to sleep, checking phone anxiously, exhausted face",
        "act2": "New routine: evening walk with tracker, deep breaths, winding down properly",
        "act3": "Morning: waking naturally before alarm, stretching happily, checking great sleep score",
        "emotion": "wellness journey, better habits",
        "style": "restless vs peaceful contrast",
        "search": "health fitness tracker sleep monitor step counter"
    },
    "travel": {
        "act1": "Stuck at desk, staring at travel photos, dreaming of adventure, restless energy",
        "act2": "Packing carry-on suitcase, passport ready, excitement building, adventure calling",
        "act3": "Standing at epic viewpoint, luggage beside, arms wide, dream destination reached",
        "emotion": "wanderlust, freedom achieved",
        "style": "office escape to epic landscape",
        "search": "carry on luggage spinner suitcase lightweight"
    },
    "book": {
        "act1": "Doom-scrolling on phone, bored expression, wasting time, seeking meaning",
        "act2": "Discovering a book, curling up in cozy corner, getting lost in pages",
        "act3": "Hours later, emotional reaction to story, book clutched to chest, deeply moved",
        "emotion": "escape, imagination, emotional journey",
        "style": "phone addiction vs book peace",
        "search": "bestseller novel hardcover fiction book"
    },
    "fashion": {
        "act1": "Looking in closet frustrated, nothing feels right, lacking confidence for event",
        "act2": "Trying on outfit, adding leather bag as finishing touch, transformation in mirror",
        "act3": "Walking into event confidently, bag catching light, heads turning, owning the room",
        "emotion": "confidence transformation",
        "style": "mirror moment, street style, golden hour",
        "search": "leather crossbody bag genuine leather shoulder bag"
    },
    "default": {
        "act1": "Person facing everyday frustration, looking for solution",
        "act2": "Discovering product, trying it out, pleasant surprise",
        "act3": "Problem solved, satisfied smile, life improved",
        "emotion": "discovery, satisfaction",
        "style": "relatable daily life",
        "search": ""
    }
}

_log_buffer = []
_telegram_sent = False
_topic_matched = False  # 주제 매칭 여부


def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)


def send_telegram(message: str, success: bool = True, credits: dict = None, topic_info: dict = None) -> None:
    global _telegram_sent
    if _telegram_sent:
        log("[TELEGRAM] Already sent, skipping")
        return
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    try:
        # 주제 매칭 정보 추가
        if topic_info:
            expected = topic_info.get("expected", "")
            actual = topic_info.get("actual", "")
            matched = topic_info.get("matched", False)
            
            if matched:
                message = f"✅ 주제 일치: {actual}\n\n" + message
            else:
                message = f"⚠️ 주제 불일치!\n요청: {expected}\n실제: {actual}\n\n" + message
        
        if credits:
            message += f"\n\n💳 크레딧: {' | '.join([f'{k}: {v}' for k, v in credits.items()])}"
        
        important = [l for l in _log_buffer if "Poll" not in l and "dreaming" not in l and "waiting" not in l.lower()]
        log_text = chr(10).join(important[-25:])[:2500]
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
            log("[TELEGRAM] ✓ Sent")
        else:
            log(f"[TELEGRAM] Failed: {r.status_code}")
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
    """균형잡힌 프롬프트 - 스토리 + 제품 적당히"""
    return f"""Cinematic product story, shot on RED Komodo, 4K:

SCENE: {act_desc}

PRODUCT PLACEMENT:
- "{name}" visible but not forced
- Product is part of the story, not interrupting it
- Show product being USED naturally, not just displayed

CINEMATOGRAPHY:
- Dynamic camera movement (dolly, subtle push-in)
- Mix of wide establishing and close-up detail shots
- Shallow depth of field, cinematic color grading
- Golden hour or warm interior lighting

ENERGY:
- Each shot should have movement and life
- Avoid static boring compositions
- Capture genuine emotion and reaction

Style: {style}

RULES:
- NO text, titles, subtitles, watermarks
- NO awkward poses or fake expressions  
- NO glitches or distortions
- Feels like high-end brand commercial"""[:500]


def concat_clips(clips: list, out: str, svc: str) -> bool:
    """클립 2배 늘리기 + 합치기"""
    try:
        if len(clips) == 0:
            return False
        
        extended = []
        for i, clip in enumerate(clips):
            ext_path = f"/tmp/{svc.lower()}_ext_{i}.mp4"
            try:
                # 2배 늘리기 (setpts=2.0*PTS)
                r = subprocess.run([
                    "ffmpeg", "-y", "-i", clip,
                    "-filter:v", "setpts=2.0*PTS",
                    "-an",
                    ext_path
                ], capture_output=True, timeout=120)
                
                if r.returncode == 0 and Path(ext_path).exists() and Path(ext_path).stat().st_size > 50000:
                    extended.append(ext_path)
                    log(f"[{svc}] Clip {i+1} extended 2x")
                else:
                    extended.append(clip)
            except:
                extended.append(clip)
        
        log(f"[{svc}] Extended {len(extended)} clips (2x speed)")
        
        if len(extended) == 1:
            import shutil
            shutil.copy(extended[0], out)
            return Path(out).stat().st_size > 50000
            
        log(f"[{svc}] Concat {len(extended)} clips...")
        with open("/tmp/concat.txt", "w") as f:
            for c in extended:
                f.write(f"file '{c}'\n")
        
        r = subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "/tmp/concat.txt", "-c", "copy", out],
            capture_output=True, timeout=120
        )
        
        if r.returncode == 0 and Path(out).exists():
            size = Path(out).stat().st_size
            log(f"[{svc}] Done! {size/1024/1024:.2f} MB")
            return size > 50000
    except Exception as e:
        log(f"[{svc}] Concat error: {e}")
    return False


# ============================================================
# Video Clients - 영상 길이 10초
# ============================================================

class BaseVideoClient:
    """기본 비디오 클라이언트"""
    name = "BASE"
    duration = 10  # 10초로 증가
    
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
    """Kling AI - 10초, 고퀄"""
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
            
            configs = [
                {"model": "kling-v1-6", "duration": "10", "mode": "pro"},
                {"model": "kling-v1-5", "duration": "10", "mode": "pro"},
                {"model": "kling-v1", "duration": "10", "mode": "std"},
            ]
            
            success = False
            for cfg in configs:
                try:
                    r = requests.post(f"{self.base_url}/videos/text2video",
                        headers=headers,
                        json={"prompt": act_prompt, "aspect_ratio": "9:16", **cfg},
                        timeout=60)
                    
                    if r.status_code == 200:
                        task_id = r.json().get("data", {}).get("task_id")
                        if task_id and self._wait(task_id, clip_path, headers):
                            clips.append(clip_path)
                            log(f"[KLING] {act_name} ✓ ({cfg['model']})")
                            success = True
                            break
                    elif "credit" in r.text.lower() or r.status_code == 402:
                        log("[KLING] No credits!")
                        return concat_clips(clips, out, "KLING") if clips else False
                    else:
                        log(f"[KLING] {cfg['model']}: {r.status_code}")
                except Exception as e:
                    log(f"[KLING] {cfg['model']}: {str(e)[:40]}")
            
            if not success and clips:
                break
        
        return concat_clips(clips, out, "KLING")

    def _wait(self, task_id: str, out: str, headers: dict) -> bool:
        start = time.time()
        while time.time() - start < 900:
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
            time.sleep(15)
        return False


class RunwayClient(BaseVideoClient):
    """Runway - 최신 API"""
    name = "RUNWAY"
    
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY
        self.base_url = "https://api.dev.runwayml.com/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[RUNWAY] No API key")
            return False
        
        log("[RUNWAY] Starting...")
        headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "X-Runway-Version": "2024-11-06"
        }
        
        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/runway_{len(clips)}.mp4"
            act_prompt = build_act_prompt(act_desc, act_focus, name, visual, style)
            
            log(f"[RUNWAY] {act_name}...")
            
            # 최신 모델 순서
            configs = [
                {"model": "gen3a_turbo", "promptText": act_prompt, "duration": 10, "ratio": "9:16"},
                {"model": "gen3", "promptText": act_prompt, "duration": 10, "ratio": "9:16"},
            ]
            
            success = False
            for cfg in configs:
                try:
                    r = requests.post(f"{self.base_url}/text_to_video",
                        headers=headers,
                        json={**cfg, "watermark": False},
                        timeout=60)
                    
                    if r.status_code in [200, 201]:
                        task_id = r.json().get("id")
                        if task_id and self._wait(task_id, clip_path, headers):
                            clips.append(clip_path)
                            log(f"[RUNWAY] {act_name} ✓ ({cfg['model']})")
                            success = True
                            break
                    elif r.status_code == 402:
                        log("[RUNWAY] No credits!")
                        return concat_clips(clips, out, "RUNWAY") if clips else False
                    elif "not available" in r.text.lower() or r.status_code == 400:
                        log(f"[RUNWAY] {cfg['model']} unavailable, trying next...")
                        continue
                    else:
                        log(f"[RUNWAY] {cfg['model']}: {r.status_code}")
                except Exception as e:
                    log(f"[RUNWAY] {cfg['model']}: {str(e)[:40]}")
            
            if not success and clips:
                break
        
        return concat_clips(clips, out, "RUNWAY")

    def _wait(self, task_id: str, out: str, headers: dict) -> bool:
        start = time.time()
        while time.time() - start < 900:
            try:
                r = requests.get(f"{self.base_url}/tasks/{task_id}", headers=headers, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    if data.get("status") == "SUCCEEDED":
                        url = data.get("output", [None])[0]
                        if url:
                            return download_video(url, out, "RUNWAY")
                    elif data.get("status") == "FAILED":
                        return False
            except: pass
            time.sleep(15)
        return False

class PolloClient(BaseVideoClient):
    """Pollo AI - 10초, 고퀄"""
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
                    json={"input": {"prompt": act_prompt, "length": 10, "resolution": "1080p"}},
                    timeout=60)
                
                if r.status_code == 200:
                    task_id = r.json().get("taskId")
                    if task_id and self._wait(task_id, clip_path):
                        clips.append(clip_path)
                        log(f"[POLLO] {act_name} ✓")
                elif r.status_code == 403 or "credit" in r.text.lower():
                    log("[POLLO] No credits!")
                    return concat_clips(clips, out, "POLLO") if clips else False
                else:
                    log(f"[POLLO] {r.status_code}")
            except Exception as e:
                log(f"[POLLO] {act_name}: {str(e)[:40]}")
        
        return concat_clips(clips, out, "POLLO")

    def _wait(self, task_id: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 900:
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
            time.sleep(15)
        return False


class LumaClient(BaseVideoClient):
    """Luma AI - 10초, 고퀄리티"""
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
            
            # ray-2가 가장 고퀄 (기본 9초)
            # loop: true 옵션으로 더 자연스럽게
            configs = [
                {"model": "ray-2", "aspect_ratio": "9:16", "loop": False},
            ]
            
            success = False
            for cfg in configs:
                try:
                    r = requests.post(f"{self.url}/generations",
                        headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                        json={"prompt": act_prompt, **cfg},
                        timeout=60)
                    
                    if r.status_code in [200, 201]:
                        gid = r.json().get("id")
                        if gid and self._wait(gid, clip_path):
                            clips.append(clip_path)
                            log(f"[LUMA] {act_name} ✓ ({cfg['model']})")
                            success = True
                            break
                    elif "credit" in r.text.lower():
                        log("[LUMA] No credits!")
                        return concat_clips(clips, out, "LUMA") if clips else False
                    else:
                        log(f"[LUMA] {cfg['model']}: {r.status_code} - {r.text[:60]}")
                except Exception as e:
                    log(f"[LUMA] {cfg['model']}: {str(e)[:40]}")
            
            if not success and clips:
                log(f"[LUMA] {act_name} failed, using {len(clips)} clips")
        
        # 클립 합치기 전에 각 클립 늘리기
        if clips:
            return self._extend_and_concat(clips, out)
        return False

    def _extend_and_concat(self, clips: list, out: str) -> bool:
        """각 클립을 2배 느리게 + 합치기"""
        try:
            extended = []
            for i, clip in enumerate(clips):
                ext_path = f"/tmp/luma_ext_{i}.mp4"
                # 0.5배속으로 2배 길이 (영상이 더 부드러워짐)
                r = subprocess.run([
                    "ffmpeg", "-y", "-i", clip,
                    "-filter:v", "setpts=1.5*PTS",  # 1.5배 길이
                    "-an",  # 오디오 제거
                    ext_path
                ], capture_output=True, timeout=60)
                
                if r.returncode == 0 and Path(ext_path).exists():
                    extended.append(ext_path)
                    log(f"[LUMA] Clip {i+1} extended")
                else:
                    extended.append(clip)  # 실패시 원본 사용
            
            return concat_clips(extended, out, "LUMA")
        except Exception as e:
            log(f"[LUMA] Extend error: {e}")
            return concat_clips(clips, out, "LUMA")

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 900:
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
                        log(f"[LUMA] Failed: {d.get('failure_reason', '')[:50]}")
                        return False
            except: pass
            time.sleep(15)
        return False


class FalClient(BaseVideoClient):
    """Fal.ai - 10초, 고퀄"""
    name = "FAL"
    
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
            
            clips = []
            for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
                clip_path = f"/tmp/fal_{len(clips)}.mp4"
                act_prompt = build_act_prompt(act_desc, act_focus, name, visual, style)
                
                log(f"[FAL] {act_name}...")
                
                models = [
                    ("fal-ai/kling-video/v1.6/pro/text-to-video", {"prompt": act_prompt, "duration": "10", "aspect_ratio": "9:16"}),
                    ("fal-ai/kling-video/v1.5/pro/text-to-video", {"prompt": act_prompt, "duration": "10", "aspect_ratio": "9:16"}),
                    ("fal-ai/minimax-video", {"prompt": act_prompt}),
                    ("fal-ai/hunyuan-video", {"prompt": act_prompt}),
                ]
                
                success = False
                for model, params in models:
                    try:
                        log(f"[FAL] Trying {model.split('/')[-1]}...")
                        result = fal_client.subscribe(model, arguments=params, with_logs=False)
                        
                        url = None
                        if result:
                            if isinstance(result, dict):
                                url = result.get("video", {}).get("url") or result.get("video_url")
                        
                        if url and download_video(url, clip_path, "FAL"):
                            clips.append(clip_path)
                            log(f"[FAL] {act_name} ✓")
                            success = True
                            break
                    except Exception as e:
                        if "credit" in str(e).lower() or "402" in str(e):
                            log("[FAL] No credits!")
                            return concat_clips(clips, out, "FAL") if clips else False
                        log(f"[FAL] {model.split('/')[-1]}: {str(e)[:40]}")
                
                if not success and clips:
                    break
            
            return concat_clips(clips, out, "FAL")
        except ImportError:
            log("[FAL] SDK not installed!")
        return False

class ReplicateClient(BaseVideoClient):
    """Replicate - 최신 모델"""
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
                
                # 최신 작동하는 모델들
                models = [
                    ("minimax/video-01", {"prompt": act_prompt, "prompt_optimizer": True}),
                    ("luma/ray", {"prompt": act_prompt}),
                    ("kwaivgi/kling-v1.6-pro", {"prompt": act_prompt, "duration": 10}),
                ]
                
                success = False
                for model, params in models:
                    try:
                        log(f"[REPLICATE] Trying {model.split('/')[1]}...")
                        output = replicate.run(model, input=params)
                        
                        url = None
                        if hasattr(output, 'read'):
                            if save_video_direct(output.read(), clip_path, "REPLICATE"):
                                clips.append(clip_path)
                                log(f"[REPLICATE] {act_name} ✓")
                                success = True
                                break
                        elif isinstance(output, str) and output.startswith('http'):
                            url = output
                        elif isinstance(output, dict):
                            url = output.get("video") or output.get("url")
                        elif isinstance(output, list) and output:
                            url = output[0] if isinstance(output[0], str) else output[0].get("url")
                        
                        if url and download_video(url, clip_path, "REPLICATE"):
                            clips.append(clip_path)
                            log(f"[REPLICATE] {act_name} ✓")
                            success = True
                            break
                    except Exception as e:
                        err = str(e)
                        if "429" in err:
                            log(f"[REPLICATE] Rate limit, skipping model...")
                            continue
                        elif "402" in err or "payment" in err.lower() or "credit" in err.lower():
                            log("[REPLICATE] No credits!")
                            return concat_clips(clips, out, "REPLICATE") if clips else False
                        elif "404" in err:
                            log(f"[REPLICATE] Model not found, trying next...")
                            continue
                        else:
                            log(f"[REPLICATE] {model.split('/')[1]}: {err[:40]}")
                            continue
                
                if not success and clips:
                    break
            
            return concat_clips(clips, out, "REPLICATE")
        except ImportError:
            log("[REPLICATE] SDK not installed!")
        return False

class HuggingFaceClient(BaseVideoClient):
    """HuggingFace - 최신 모델"""
    name = "HF"
    
    def __init__(self):
        self.token = Config.HUGGINGFACE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            return False
        
        log("[HF] Starting...")
        
        topic = product.get("blog_topic", "default") if product else "default"
        story = get_story_template(topic)
        name = product.get("product_name", "product") if product else "product"
        
        full_prompt = f"4K commercial: {name}. {story['act1'][:30]}. {story['act2'][:30]}. {story['style']}. NO TEXT."
        
        # 최신 작동하는 모델
        models = [
            "ByteDance/AnimateDiff-Lightning",
            "stabilityai/stable-video-diffusion-img2vid-xt",
            "ali-vilab/text-to-video-ms-1.7b",
        ]
        headers = {"Authorization": f"Bearer {self.token}"}
        
        for model in models:
            try:
                log(f"[HF] {model.split('/')[1]}...")
                r = requests.post(f"https://api-inference.huggingface.co/models/{model}",
                    headers=headers, json={"inputs": full_prompt[:200]}, timeout=300)
                
                if r.status_code == 200 and len(r.content) > 50000:
                    if save_video_direct(r.content, out, "HF"):
                        log(f"[HF] ✓")
                        return True
                elif r.status_code == 503:
                    log(f"[HF] Model loading, skip...")
                else:
                    log(f"[HF] {r.status_code}")
            except Exception as e:
                log(f"[HF] {str(e)[:40]}")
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

        # 각 서비스 초기화 + 로그
        if Config.KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self.services["kling"] = KlingClient()
            log("[INIT] Kling ✓")
        else:
            log("[INIT] Kling ✗ (no keys)")
            
        if Config.RUNWAY_API_KEY:
            self.services["runway"] = RunwayClient()
            log("[INIT] Runway ✓")
        else:
            log("[INIT] Runway ✗ (no key)")
        
        if Config.FAL_KEY:
            self.services["fal"] = FalClient()
            log("[INIT] Fal ✓")
        else:
            log("[INIT] Fal ✗ (no key)")
            
        if Config.POLLO_API_KEY:
            self.services["pollo"] = PolloClient()
            log("[INIT] Pollo ✓")
        else:
            log("[INIT] Pollo ✗ (no key)")
            
        if Config.REPLICATE_API_TOKEN:
            self.services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")
        else:
            log("[INIT] Replicate ✗ (no token)")
        
        if Config.HUGGINGFACE_API_TOKEN:
            self.services["huggingface"] = HuggingFaceClient()
            log("[INIT] HuggingFace ✓")
        else:
            log("[INIT] HuggingFace ✗ (no token)")
        
        if Config.LUMA_API_KEY and (luma is None or luma > 50):
            self.services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
        else:
            log("[INIT] Luma ✗ (no key or low credits)")
            
        log(f"[INIT] {len(self.services)} services ready")
        log(f"[INIT] Order: {' → '.join(self._get_order())}")

    def _get_order(self) -> list:
        # 우선순위: Kling → Runway → Fal → Pollo → Replicate → HF → Luma
        order = ["kling", "runway", "fal", "pollo", "replicate", "huggingface", "luma"]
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

def main():
    log(f"{'='*40}\n[SHORTS] v4.4 {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")
    credits = {}
    topic_info = {}

    try:
        log("\n[0] Credits...")
        credits = check_all_credits()

        # 환경변수에서 요청된 주제
        expected_topic = Config.CATEGORY
        log(f"[TOPIC] Expected: '{expected_topic}'")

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
            
            actual_topic = product["blog_topic"]
            
            # 주제 매칭 확인
            topic_matched = (
                not expected_topic or 
                expected_topic.lower() == "auto" or 
                expected_topic.lower() == actual_topic.lower()
            )
            
            topic_info = {
                "expected": expected_topic if expected_topic and expected_topic.lower() != "auto" else "(auto)",
                "actual": actual_topic,
                "matched": topic_matched
            }
            
            if topic_matched:
                log(f"[TOPIC] ✅ 주제 일치: {actual_topic}")
            else:
                log(f"[TOPIC] ⚠️ 주제 불일치! 요청: {expected_topic}, 실제: {actual_topic}")
            
            log(f"[TOPIC] {product['blog_topic']} → {product['product_name']}")
        except Exception as e:
            log(f"[TOPIC] Error: {e}")
            product = {"product_name": "Product", "blog_topic": "default", "visual": ""}
            topic_info = {"expected": expected_topic, "actual": "default", "matched": False}

        name = product['product_name']

        log("\n[2] Video (3-Act Story, 10s each)...")
        story = get_story_template(product["blog_topic"])
        log(f"[PROMPT] Style: {story['style']}, Mood: {story['emotion']}")
        
        generator = VideoGenerator()
        credits = generator.get_credits()
        success, svc = generator.generate("", out, product)

        if not success:
            send_telegram(f"❌ 생성 실패\n\n📦 {name}", False, credits, topic_info)
            return False

        log(f"\n[SUCCESS] {svc}")

        log("\n[3] Links...")
        # 디테일한 검색어
        search_query = story.get("search", "")
        if not search_query:
            search_query = name
        log(f"[LINKS] Search: {search_query}")
        links = AffiliateLinkGenerator.generate_all(search_query)

        log("\n[4] Upload...")
        title = f"{name} - Today's Pick"[:100]
        desc = f"✨ {name}\n\n🛒 {links['coupang']}\n🌐 {links['amazon']}\n\n#shorts"

        try:
            from shorts.youtube_uploader import upload_video
            vid = upload_video(file_path=out, title=title, description=desc, privacy=Config.YOUTUBE_PRIVACY)
            url = f"https://youtube.com/shorts/{vid}"
            log(f"\n[DONE] ✅ {url}")
            send_telegram(f"🎬 완료!\n\n📦 {name}\n🎥 {svc}\n🔗 {url}", True, credits, topic_info)
        except Exception as e:
            log(f"[UPLOAD] Error: {str(e)[:80]}")
            send_telegram(f"🎬 영상 완료, 업로드 실패\n\n📦 {name}\n🎥 {svc}", False, credits, topic_info)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        send_telegram(f"실패: {e}", False, credits, topic_info)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
