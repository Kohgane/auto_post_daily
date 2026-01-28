#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v3.8
- CATEGORY 환경변수 지원
- Replicate FileOutput 수정
- Stability API 수정
- 텔레그램 강화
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
    CATEGORY = os.getenv("CATEGORY", "").strip()  # 주제 환경변수
    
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
    "movie": {"scenes": ["Streaming device on TV", "Remote in hand screen glow", "Movie night cozy setup"]},
    "health": {"scenes": ["Fitness band wrist", "Workout tracking", "Stats satisfied"]},
    "fitness": {"scenes": ["Fitness tracker gym", "Running tracker", "Post-workout"]},
    "travel": {"scenes": ["Luggage airport sunrise", "Traveler vista", "Scenic luggage"]},
    "coffee": {"scenes": ["Pour over steam", "Coffee dripping", "Morning window"]},
    "book": {"scenes": ["Book cozy nook", "Pages turning", "Reading lamp"]},
    "k-beauty": {"scenes": ["Serum bottle glow", "Skincare routine", "Glass skin result"]},
    "fashion": {"scenes": ["Bag elegant display", "Styling outfit", "Street style"]},
    "default": {"scenes": ["Product reveal", "Using product", "Beauty shot bokeh"]},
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
        log("[TELEGRAM] No token/chat_id")
        return
    
    try:
        if credits:
            message += f"\n\n💳 크레딧: {' | '.join([f'{k}: {v}' for k, v in credits.items()])}"
        
        # 모든 중요 로그 수집 (dreaming/queued 제외)
        important = []
        for l in _log_buffer:
            if "dreaming" in l or "queued" in l:
                continue
            important.append(l)
        
        # 마지막 35개
        logs = important[-35:]
        if logs:
            message += f"\n\n📋 로그:\n<code>{chr(10).join(logs)[:3500]}</code>"
        
        r = requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": f"{'✅' if success else '❌'} [Shorts]\n\n{message}", "parse_mode": "HTML"},
            timeout=15)
        
        if r.status_code == 200:
            _telegram_sent = True
            log("[TELEGRAM] Sent!")
        else:
            log(f"[TELEGRAM] Failed: {r.status_code} - {r.text[:100]}")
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
    """바이너리 데이터 직접 저장"""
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


class LumaClient:
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key: return False
        log("[LUMA] Starting...")
        topic = product.get("blog_topic", "default") if product else "default"
        preset = get_style_preset(topic)
        visual = product.get("visual", "") if product else ""
        name = product.get("product_name", "product") if product else "product"
        
        clips = []
        for i, scene in enumerate(preset.get("scenes", [])[:3]):
            clip_path = f"/tmp/luma_clip_{i}.mp4"
            if visual:
                scene_prompt = f"{visual}. {scene}. Cinematic, NO TEXT."
            else:
                scene_prompt = f"{scene}. Product: {name}. Cinematic, NO TEXT."
            
            log(f"[LUMA] Clip {i+1}/3...")
            
            try:
                r = requests.post(f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                    json={"model": "ray-flash-2", "prompt": scene_prompt[:500], "aspect_ratio": "9:16"}, timeout=60)
                
                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, clip_path):
                        clips.append(clip_path)
                elif "credit" in r.text.lower():
                    log("[LUMA] Credits exhausted!")
                    break
                else:
                    log(f"[LUMA] Error: {r.status_code}")
            except Exception as e:
                log(f"[LUMA] Clip error: {e}")
        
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
            log(f"[LUMA] Concat {len(clips)} clips...")
            with open("/tmp/concat.txt", "w") as f:
                for c in clips: f.write(f"file '{c}'\n")
            r = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "/tmp/concat.txt", "-c", "copy", out], capture_output=True, timeout=60)
            if r.returncode == 0 and Path(out).exists():
                log(f"[LUMA] Done! {Path(out).stat().st_size/1024/1024:.2f} MB")
                return Path(out).stat().st_size > 50000
        except Exception as e:
            log(f"[LUMA] Concat error: {e}")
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
            
            log(f"[STABILITY] Image: {img_r.status_code}")
            
            if img_r.status_code != 200:
                log(f"[STABILITY] Image failed: {img_r.text[:80]}")
                return False
            
            img_path = "/tmp/stab_img.png"
            with open(img_path, 'wb') as f:
                f.write(img_r.content)
            log(f"[STABILITY] Image OK ({len(img_r.content)//1024}KB)")
            
            # Step 2: Image-to-Video
            log("[STABILITY] Creating video...")
            with open(img_path, 'rb') as f:
                vid_r = requests.post(
                    "https://api.stability.ai/v2beta/image-to-video",
                    headers={"Authorization": f"Bearer {self.key}"},
                    files={"image": ("image.png", f, "image/png")},
                    data={"seed": 0, "cfg_scale": 1.8, "motion_bucket_id": 127},
                    timeout=120)
            
            log(f"[STABILITY] Video: {vid_r.status_code}")
            
            if vid_r.status_code == 200:
                data = vid_r.json()
                gen_id = data.get("id")
                log(f"[STABILITY] ID: {gen_id}")
                if gen_id:
                    return self._wait(gen_id, out)
            
            log(f"[STABILITY] Video failed: {vid_r.text[:100]}")
                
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
                
                elapsed = int(time.time() - start)
                log(f"[STABILITY] Poll: {r.status_code} ({elapsed}s)")
                
                if r.status_code == 202:
                    pass
                elif r.status_code == 200:
                    if len(r.content) > 100000:
                        with open(out, 'wb') as f:
                            f.write(r.content)
                        log(f"[STABILITY] Done! {Path(out).stat().st_size/1024/1024:.2f} MB")
                        return Path(out).stat().st_size > 50000
                elif r.status_code == 404:
                    pass
                else:
                    log(f"[STABILITY] Error: {r.text[:80]}")
                    if 400 <= r.status_code < 500:
                        return False
                    
            except Exception as e:
                log(f"[STABILITY] Poll error: {e}")
            
            time.sleep(10)
        
        log("[STABILITY] Timeout")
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
            
            models = [
                ("minimax/video-01", {"prompt": prompt[:500], "prompt_optimizer": True}),
            ]
            
            for model_name, params in models:
                try:
                    log(f"[REPLICATE] Trying {model_name}...")
                    output = replicate.run(model_name, input=params)
                    
                    # FileOutput 처리
                    if hasattr(output, 'read'):
                        # FileOutput - 직접 읽기
                        log("[REPLICATE] Reading FileOutput...")
                        data = output.read()
                        if save_video_direct(data, out, "REPLICATE"):
                            return True
                    elif hasattr(output, 'url'):
                        # URL 속성이 있는 경우
                        log(f"[REPLICATE] URL: {output.url[:60]}...")
                        if download_video(output.url, out, "REPLICATE"):
                            return True
                    elif isinstance(output, str) and output.startswith('http'):
                        # 문자열 URL
                        log(f"[REPLICATE] URL: {output[:60]}...")
                        if download_video(output, out, "REPLICATE"):
                            return True
                    elif isinstance(output, list) and len(output) > 0:
                        item = output[0]
                        if hasattr(item, 'read'):
                            data = item.read()
                            if save_video_direct(data, out, "REPLICATE"):
                                return True
                        elif isinstance(item, str) and item.startswith('http'):
                            if download_video(item, out, "REPLICATE"):
                                return True
                    else:
                        log(f"[REPLICATE] Unknown output: {type(output)}")
                            
                except Exception as e:
                    err = str(e)
                    log(f"[REPLICATE] {model_name} error: {err[:80]}")
                    if "402" in err or "payment" in err.lower():
                        return False
                    
        except ImportError:
            log("[REPLICATE] SDK not installed!")
        except Exception as e:
            log(f"[REPLICATE] Fatal: {e}")
        
        return False


class VideoGenerator:
    def __init__(self):
        self.services = {}
        self.credits = {}

        luma = check_luma_credits()
        stab = check_stability_credits()
        if luma: self.credits["luma"] = luma
        if stab: self.credits["stability"] = stab

        # Stability 크레딧 5 이상일 때만
        if Config.STABILITY_API_KEY and (stab is None or stab > 5):
            self.services["stability"] = StabilityClient()
            log("[INIT] Stability ✓")
        elif stab and stab <= 5:
            log(f"[INIT] Stability ✗ (credits: {stab})")
            
        if Config.REPLICATE_API_TOKEN:
            self.services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")
            
        # Luma는 마지막 (비용 절감)
        if Config.LUMA_API_KEY and (luma is None or luma > 20):
            self.services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
            
        log(f"[INIT] {len(self.services)} services")

    def _get_order(self) -> list:
        weekday = datetime.now().weekday()
        # Replicate 우선 (무료/저렴)
        rotation = {
            0: ["replicate", "stability", "luma"],
            1: ["replicate", "stability", "luma"],
            2: ["replicate", "stability", "luma"],
            3: ["replicate", "stability", "luma"],
            4: ["replicate", "stability", "luma"],
            5: ["replicate", "luma", "stability"],
            6: ["replicate", "luma", "stability"],
        }
        order = rotation.get(weekday, ["replicate", "stability", "luma"])
        final = [s for s in order if s in self.services]
        log(f"[ROTATION] Day {weekday}: {' → '.join(final)}")
        return final

    def generate(self, prompt: str, out: str, product: dict = None) -> Tuple[bool, str]:
        for name in self._get_order():
            if name not in self.services: continue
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
    log(f"{'='*40}\n[SHORTS] v3.8 {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")
    credits = {}

    try:
        log("\n[0] Credits...")
        credits = check_all_credits()

        # 환경변수 CATEGORY 확인
        if Config.CATEGORY and Config.CATEGORY != "auto":
            log(f"[CONFIG] CATEGORY env: {Config.CATEGORY}")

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
            log(f"[TOPIC] Final: {product['blog_topic']} → {product['product_name']}")
        except Exception as e:
            log(f"[TOPIC] Error: {e}")
            product = {"product_name": "Smart Product", "blog_topic": "default", "visual": "", "product_context": {}}

        name = product['product_name']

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
            log(f"[UPLOAD] Error: {err[:100]}")
            if "uploadLimitExceeded" in err or "quota" in err.lower():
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
