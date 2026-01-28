#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v4.0
- 영상 길이 15초로 증가
- 스토리텔링 프롬프트 강화
- 3개 씬 연결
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


# 주제별 3-Act 스토리 구조
STORY_TEMPLATES = {
    "k-beauty": {
        "act1": "Close-up of woman's tired face in morning light, looking in bathroom mirror, touching dry skin with concern",
        "act2": "Hands opening elegant serum bottle, golden liquid dropping onto fingertips, gentle application on face with satisfied smile",
        "act3": "Same woman now with glowing dewy skin, confident smile, touching radiant cheek, soft golden hour lighting",
        "emotion": "transformation, self-care ritual, confidence"
    },
    "music": {
        "act1": "Person in busy noisy city street, stressed expression, covering ears from chaos",
        "act2": "Putting on premium headphones, eyes closing, expression changing to peace as music fills",
        "act3": "Lost in music, subtle smile, world fading away, pure audio bliss, cinematic slow motion",
        "emotion": "escape, immersion, pure joy"
    },
    "movie": {
        "act1": "Empty living room, TV off, person looking bored on couch scrolling phone",
        "act2": "Plugging in streaming device, TV lighting up with content, remote in hand excitement",
        "act3": "Cozy movie night setup, popcorn, blanket, person fully immersed watching epic scene on screen",
        "emotion": "entertainment, cozy, cinematic experience"
    },
    "coffee": {
        "act1": "Early morning, person waking up groggy, yawning, reaching for something",
        "act2": "Hands carefully pouring hot water over coffee grounds, steam rising beautifully, dripping into cup",
        "act3": "First sip of fresh coffee, eyes closing in pleasure, morning sunlight, ready for the day",
        "emotion": "morning ritual, awakening, simple pleasure"
    },
    "fitness": {
        "act1": "Person preparing for workout, putting on fitness band, checking wrist display",
        "act2": "Intense workout montage, sweat glistening, tracker showing heart rate and calories",
        "act3": "Post-workout satisfaction, checking stats on band, accomplished smile, healthy glow",
        "emotion": "determination, progress, achievement"
    },
    "health": {
        "act1": "Person waking up, checking fitness tracker, reviewing sleep data",
        "act2": "Throughout day activities with tracker, walking, exercising, hydrating",
        "act3": "Evening review of daily stats, satisfied with progress, healthy lifestyle achieved",
        "emotion": "wellness, mindfulness, healthy living"
    },
    "travel": {
        "act1": "Packing suitcase, excitement visible, passport and tickets ready",
        "act2": "Airport scene, rolling carry-on luggage confidently through terminal",
        "act3": "Arriving at beautiful destination, luggage by scenic view, adventure begins",
        "emotion": "wanderlust, freedom, adventure"
    },
    "book": {
        "act1": "Person in busy stressful environment, looking overwhelmed",
        "act2": "Finding quiet corner, opening book, world starting to fade away",
        "act3": "Completely absorbed in reading, cozy blanket, warm tea, peaceful escape",
        "emotion": "escape, imagination, peace"
    },
    "fashion": {
        "act1": "Person looking at outfit options, uncertain expression",
        "act2": "Choosing the perfect bag, styling the outfit, checking mirror",
        "act3": "Confident walk down street, bag completing the look, heads turning",
        "emotion": "style, confidence, self-expression"
    },
    "default": {
        "act1": "Person discovering the product, curious expression, examining it",
        "act2": "Using the product for the first time, experiencing its features",
        "act3": "Satisfied with the product, genuine smile, improved life moment",
        "emotion": "discovery, satisfaction, improvement"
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
        
        important = [l for l in _log_buffer if "dreaming" not in l and "queued" not in l]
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


def get_story_template(topic: str) -> dict:
    tk = topic.lower().replace(" ", "-").replace("_", "-")
    if tk in STORY_TEMPLATES:
        return STORY_TEMPLATES[tk]
    for key in STORY_TEMPLATES:
        if key in tk or tk in key:
            return STORY_TEMPLATES[key]
    return STORY_TEMPLATES["default"]


# ============================================================
# Video Clients
# ============================================================

class PolloClient:
    def __init__(self):
        self.key = Config.POLLO_API_KEY
        self.base_url = "https://pollo.ai/api/platform"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        
        log("[POLLO] Starting...")
        try:
            r = requests.post(
                f"{self.base_url}/generation/pollo/pollo-v2-0",
                headers={"x-api-key": self.key, "Content-Type": "application/json"},
                json={"input": {"prompt": prompt[:500], "seed": 42, "generateAudio": False, "length": 10, "resolution": "720p"}},
                timeout=60
            )
            
            log(f"[POLLO] Response: {r.status_code}")
            if r.status_code == 200:
                data = r.json()
                task_id = data.get("taskId")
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
                r = requests.get(f"{self.base_url}/task/{task_id}", headers={"x-api-key": self.key}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").lower()
                    log(f"[POLLO] {status} ({int(time.time()-start)}s)")
                    if status in ["completed", "success", "done"]:
                        url = data.get("output", {}).get("video") or data.get("video_url")
                        if url: return download_video(url, out, "POLLO")
                    elif status in ["failed", "error"]:
                        return False
            except: pass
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
            
            # 3개 클립 생성 후 합치기
            topic = product.get("blog_topic", "default") if product else "default"
            story = get_story_template(topic)
            visual = product.get("visual", "") if product else ""
            name = product.get("product_name", "product") if product else "product"
            
            clips = []
            acts = [
                ("Act 1", story["act1"]),
                ("Act 2", story["act2"]),
                ("Act 3", story["act3"]),
            ]
            
            for act_name, act_desc in acts:
                clip_path = f"/tmp/rep_clip_{len(clips)}.mp4"
                
                # 스토리 프롬프트 생성
                story_prompt = f"{act_desc}. Product featured: {name}. {visual[:100]}. Cinematic, emotional, NO TEXT NO LOGOS."
                
                log(f"[REPLICATE] {act_name}...")
                
                try:
                    output = replicate.run(
                        "minimax/video-01",
                        input={"prompt": story_prompt[:500], "prompt_optimizer": True}
                    )
                    
                    if hasattr(output, 'read'):
                        data = output.read()
                        if save_video_direct(data, clip_path, "REPLICATE"):
                            clips.append(clip_path)
                    elif isinstance(output, str) and output.startswith('http'):
                        if download_video(output, clip_path, "REPLICATE"):
                            clips.append(clip_path)
                            
                except Exception as e:
                    log(f"[REPLICATE] {act_name} error: {str(e)[:50]}")
                    if "402" in str(e):
                        break
            
            # 클립 합치기
            if len(clips) >= 2:
                return self._concat(clips, out)
            elif len(clips) == 1:
                # 1개만 성공해도 사용
                import shutil
                shutil.copy(clips[0], out)
                log(f"[REPLICATE] Using single clip")
                return True
                
        except ImportError:
            log("[REPLICATE] SDK not installed!")
        except Exception as e:
            log(f"[REPLICATE] Error: {e}")
        return False

    def _concat(self, clips: list, out: str) -> bool:
        try:
            log(f"[REPLICATE] Concat {len(clips)} clips...")
            with open("/tmp/concat.txt", "w") as f:
                for c in clips:
                    f.write(f"file '{c}'\n")
            r = subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "/tmp/concat.txt", "-c", "copy", out],
                capture_output=True, timeout=120
            )
            if r.returncode == 0 and Path(out).exists():
                size = Path(out).stat().st_size
                log(f"[REPLICATE] Done! {size/1024/1024:.2f} MB ({len(clips)} clips)")
                return size > 50000
        except Exception as e:
            log(f"[REPLICATE] Concat error: {e}")
        return False


class HuggingFaceClient:
    def __init__(self):
        self.token = Config.HUGGINGFACE_API_TOKEN
        self.model = Config.HUGGINGFACE_MODEL

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            return False
        
        log("[HF] Starting...")
        headers = {"Authorization": f"Bearer {self.token}"}
        
        models = [self.model, "ali-vilab/text-to-video-ms-1.7b", "cerspense/zeroscope_v2_576w"]
        models = list(dict.fromkeys(models))
        
        for model in models:
            try:
                log(f"[HF] {model}...")
                r = requests.post(f"https://api-inference.huggingface.co/models/{model}",
                    headers=headers, json={"inputs": prompt[:200]}, timeout=300)
                
                if r.status_code == 200 and len(r.content) > 100000:
                    if save_video_direct(r.content, out, "HF"):
                        return True
                elif r.status_code == 503:
                    log("[HF] Model loading...")
            except Exception as e:
                log(f"[HF] {model}: {str(e)[:40]}")
        return False


class LumaClient:
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False
        
        log("[LUMA] Starting...")
        topic = product.get("blog_topic", "default") if product else "default"
        story = get_story_template(topic)
        visual = product.get("visual", "") if product else ""
        name = product.get("product_name", "product") if product else "product"
        
        clips = []
        acts = [story["act1"], story["act2"], story["act3"]]
        
        for i, act in enumerate(acts):
            clip_path = f"/tmp/luma_{i}.mp4"
            sp = f"{act}. {name}. {visual[:80]}. Cinematic, emotional, NO TEXT."
            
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
            r = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "/tmp/concat.txt", "-c", "copy", out], capture_output=True, timeout=120)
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
            
        log(f"[INIT] {len(self.services)} services ready")

    def _get_order(self) -> list:
        order = ["pollo", "replicate", "huggingface", "luma"]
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

def build_story_prompt(product: Dict[str, Any]) -> str:
    """스토리텔링 프롬프트 생성"""
    topic = product.get("blog_topic", "default")
    visual = product.get("visual", "")
    name = product.get("product_name", "product")
    story = get_story_template(topic)
    
    prompt = f"""Cinematic short film, shot on ARRI Alexa, anamorphic lens.

Story: A person discovers and falls in love with {name}.

Scene 1: {story['act1']}
Scene 2: {story['act2']}  
Scene 3: {story['act3']}

Mood: {story['emotion']}
Visual style: {visual[:100]}

Professional color grading, shallow depth of field, emotional storytelling.
NO TEXT, NO LOGOS, NO WORDS on screen."""

    log(f"[PROMPT] Story-based, 3 acts, mood: {story['emotion'][:30]}...")
    return prompt[:500]


def main():
    log(f"{'='*40}\n[SHORTS] v4.0 {datetime.now().isoformat()}\n{'='*40}")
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
                "product_context": shared.get("product_context", {}),
            }
            log(f"[TOPIC] {product['blog_topic']} → {product['product_name']}")
        except Exception as e:
            log(f"[TOPIC] Error: {e}")
            product = {"product_name": "Product", "blog_topic": "default", "visual": ""}

        name = product['product_name']

        log("\n[2] Video (3-Act Story)...")
        prompt = build_story_prompt(product)
        
        generator = VideoGenerator()
        credits = generator.get_credits()
        success, svc = generator.generate(prompt, out, product)

        if not success:
            send_telegram(f"❌ 생성 실패\n\n📦 {name}", False, credits)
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
