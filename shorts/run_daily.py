#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v2.0
- 블로그 주제 연동
- Stability AI 추가
- Failover 강화
- NO TEXT 규칙 강화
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
from typing import Dict, Any, List, Tuple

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
# Logging & Telegram
# ============================================================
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
        logs = [l for l in _log_buffer if any(k in l for k in
            ["[RUNWAY]", "[LUMA]", "[PIKA]", "[KLING]", "[REPLICATE]", "[STABILITY]",
             "[SUCCESS]", "[FAILED]", "[DONE]", "[ROTATION]", "[TOPIC]", "error", "Error"])][-15:]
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
# Prompt Builder (블로그 연동 + NO TEXT 강화)
# ============================================================
def build_prompt(product: Dict[str, Any]) -> str:
    """블로그 주제 연동 프롬프트 + NO TEXT 강화"""
    name = product.get('product_name', 'premium product')
    tagline = product.get('tagline', '')
    hook = product.get('emotional_hook', '')
    blog_topic = product.get('blog_topic', '')

    # 블로그 주제로 visual 결정
    visual = "elegant product showcase, premium quality, soft lighting"
    if blog_topic:
        try:
            from shared.daily_topic import get_shorts_info
            shorts_info = get_shorts_info(blog_topic)
            visual = shorts_info["visual"]
        except Exception as e:
            log(f"[PROMPT] shared topic failed: {e}")

    return f"""Cinematic commercial video. {hook}. {tagline}.
Product concept: {name}.
Scene: {visual}.
Style: High-end luxury advertisement, shallow depth of field, cinematic color grading, professional lighting.
Camera: Smooth slow motion, elegant camera movement, dolly shots.
Mood: Aspirational, emotional, compelling, premium feel.

ABSOLUTE RULES - MUST FOLLOW:
- NO TEXT whatsoever in the video
- NO WORDS, NO LETTERS, NO NUMBERS, NO SYMBOLS
- NO LOGOS, NO BRAND NAMES, NO WATERMARKS
- NO SUBTITLES, NO CAPTIONS, NO TITLES
- Pure visual storytelling only
- Clean frames without any written content
- Video will be rejected if any text appears"""[:1000]


# ============================================================
# Video Generation Clients
# ============================================================
class RunwayClient:
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            return False
        log("[RUNWAY] Starting...")
        try:
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.key
            client = RunwayML()
            
            # 모델 순서: Gen-3 Alpha Turbo가 이미지에 있음
            for model in ["gen3_alpha_turbo", "gen4_turbo"]:
                try:
                    log(f"[RUNWAY] Model: {model}")
                    task = client.text_to_video.create(
                        model=model,
                        prompt_text=prompt[:500],
                        ratio="9:16",  # ← 수정: 720:1280 → 9:16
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
                    log(f"[RUNWAY] {model}: {str(e)[:120]}")
                    if "credits" in str(e).lower():
                        break
        except ImportError:
            log("[RUNWAY] SDK not installed")
        except Exception as e:
            log(f"[RUNWAY] Error: {str(e)[:120]}")
        return False

class LumaClient:
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            return False
        log("[LUMA] Starting...")
        
        # 1차: 스토리 프롬프트로 시도
        story_prompt = self._build_story_prompt(prompt)
        if self._generate_single(story_prompt, out, "ray-2"):
            duration = self._get_video_duration(out)
            if duration >= 10:
                log(f"[LUMA] 스토리 영상 성공 ({duration}s)")
                return True
            log(f"[LUMA] 영상 짧음 ({duration}s), 멀티클립 시도...")
        
        # 2차: 멀티 클립 Failover
        return self._generate_multi_clip(prompt, out)

    def _build_story_prompt(self, base_prompt: str) -> str:
        """스토리텔링 프롬프트 생성"""
        return f"""{base_prompt}

STORY ARC - Must include all scenes:
SCENE 1 (0-4s): Problem - Someone needs this product
SCENE 2 (4-10s): Discovery - Product reveal, dramatic lighting
SCENE 3 (10-18s): Transformation - Using product, satisfaction  
SCENE 4 (18-25s): Hero Shot - Final glamour display

Cinematic transitions between scenes. Emotional journey.
NO TEXT. NO WORDS. NO LOGOS. Pure visual storytelling."""[:1000]

    def _generate_single(self, prompt: str, out: str, model: str = "ray-2") -> bool:
        """단일 영상 생성"""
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
                if gid:
                    return self._wait(gid, out)
            elif r.status_code == 402:
                log("[LUMA] Credits exhausted")
            else:
                log(f"[LUMA] Error: {r.text[:200]}")
        except Exception as e:
            log(f"[LUMA] {e}")
        return False

    def _generate_multi_clip(self, base_prompt: str, out: str) -> bool:
        """멀티 클립 생성 후 합치기"""
        log("[LUMA] Multi-clip mode...")
        
        # 3개 씬 프롬프트
        scene_prompts = [
            f"Opening scene: Dramatic product reveal. {base_prompt[:200]}. Spotlight, anticipation. NO TEXT.",
            f"Middle scene: Product in use, lifestyle shot. {base_prompt[:200]}. Satisfaction, happiness. NO TEXT.",
            f"Final scene: Hero shot, glamour display. {base_prompt[:200]}. Premium, aspirational. NO TEXT.",
        ]
        
        clips = []
        for i, scene_prompt in enumerate(scene_prompts):
            clip_path = f"/tmp/luma_clip_{i}.mp4"
            log(f"[LUMA] Generating clip {i+1}/3...")
            
            if self._generate_single(scene_prompt, clip_path, "ray-flash-2"):  # 빠른 모델 사용
                clips.append(clip_path)
            else:
                log(f"[LUMA] Clip {i+1} failed")
        
        if len(clips) >= 2:
            return self._concat_clips(clips, out)
        
        # 클립 1개라도 있으면 그거 사용
        if clips:
            import shutil
            shutil.copy(clips[0], out)
            return True
        
        return False

    def _concat_clips(self, clips: list, out: str) -> bool:
        """FFmpeg로 클립 합치기"""
        try:
            log(f"[LUMA] Concatenating {len(clips)} clips...")
            
            # concat 파일 생성
            concat_file = "/tmp/luma_concat.txt"
            with open(concat_file, "w") as f:
                for clip in clips:
                    f.write(f"file '{clip}'\n")
            
            # FFmpeg 실행
            import subprocess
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
        """영상 길이 확인 (초)"""
        try:
            import subprocess
            cmd = [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                path
            ]
            result = subprocess.run(cmd, capture_output=True, timeout=10)
            return float(result.stdout.decode().strip())
        except:
            return 5.0  # 기본값

    def _wait(self, gid: str, out: str) -> bool:
        """생성 완료 대기"""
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
                        log(f"[LUMA] Failed: {data.get('failure_reason', 'unknown')}")
                        return False
            except:
                pass
            time.sleep(10)
        return False

class StabilityClient:
    def __init__(self):
        self.key = Config.STABILITY_API_KEY
        if self.key:
            log(f"[STABILITY] API Key found: {self.key[:10]}...")
        else:
            log("[STABILITY] No API Key!")

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[STABILITY] Skipped - no API key")
            return False
        log("[STABILITY] Starting...")
        # ... 나머지 동일
        try:
            # Step 1: 먼저 이미지 생성
            log("[STABILITY] Generating image first...")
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
                log(f"[STABILITY] Image gen failed: {img_response.status_code} - {img_response.text[:200]}")
                return False
            
            # 이미지 저장
            img_path = "/tmp/stability_input.png"
            with open(img_path, 'wb') as f:
                f.write(img_response.content)
            log("[STABILITY] Image generated, creating video...")
            
            # Step 2: 이미지로 비디오 생성
            with open(img_path, 'rb') as img_file:
                vid_response = requests.post(
                    "https://api.stability.ai/v2beta/image-to-video",
                    headers={
                        "Authorization": f"Bearer {self.key}",
                    },
                    files={"image": img_file},
                    data={
                        "seed": 0,
                        "cfg_scale": 2.5,
                        "motion_bucket_id": 40
                    },
                    timeout=120
                )
            
            if vid_response.status_code != 200:
                log(f"[STABILITY] Video gen failed: {vid_response.status_code} - {vid_response.text[:200]}")
                return False
            
            generation_id = vid_response.json().get("id")
            if not generation_id:
                log("[STABILITY] No generation ID")
                return False
            
            log(f"[STABILITY] Video generation started: {generation_id}")
            
            # Step 3: 결과 대기
            return self._wait(generation_id, out)
            
        except Exception as e:
            log(f"[STABILITY] Error: {str(e)[:150]}")
        return False

    def _wait(self, generation_id: str, out: str) -> bool:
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
                    # 비디오 완성
                    with open(out, 'wb') as f:
                        f.write(r.content)
                    size = Path(out).stat().st_size
                    log(f"[STABILITY] Done! {size/1024/1024:.2f} MB")
                    return size > 50000
                else:
                    log(f"[STABILITY] Error: {r.status_code} - {r.text[:200]}")
                    return False
            except Exception as e:
                log(f"[STABILITY] Wait error: {e}")
            time.sleep(10)
        log("[STABILITY] Timeout")
        return False


class PikaClient:
    def __init__(self):
        self.key = Config.PIKA_API_KEY

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            return False
        log("[PIKA] Starting...")
        try:
            r = requests.post(
                "https://api.pika.art/v1/generate",
                headers={"Authorization": f"Bearer {self.key}",
                         "Content-Type": "application/json"},
                json={"prompt": prompt[:500], "aspect_ratio": "9:16"},
                timeout=60)
            log(f"[PIKA] Status: {r.status_code}")
            if r.status_code in [200, 201]:
                data = r.json()
                vid = data.get("id") or data.get("video_id")
                if vid and self._wait(vid, out):
                    return True
            else:
                log(f"[PIKA] Error: {r.text[:200]}")
        except Exception as e:
            log(f"[PIKA] {e}")
        return False

    def _wait(self, vid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(
                    f"https://api.pika.art/v1/videos/{vid}",
                    headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").lower()
                    log(f"[PIKA] {status} ({int(time.time()-start)}s)")
                    if status in ["completed", "finished"]:
                        url = data.get("video_url") or data.get("url")
                        if url:
                            return download_video(url, out, "PIKA")
                    if status == "failed":
                        return False
            except:
                pass
            time.sleep(10)
        return False


class KlingClient:
    def __init__(self):
        self.access_key = Config.KLING_ACCESS_KEY
        self.secret_key = Config.KLING_SECRET_KEY

    def generate(self, prompt: str, out: str) -> bool:
        if not self.access_key or not self.secret_key:
            return False
        log("[KLING] Starting...")
        try:
            import jwt
            timestamp = int(time.time())
            payload = {"iss": self.access_key, "exp": timestamp + 1800, "nbf": timestamp - 5}
            token = jwt.encode(payload, self.secret_key, algorithm="HS256")

            r = requests.post(
                "https://api.klingai.com/v1/videos/text2video",
                headers={"Authorization": f"Bearer {token}",
                         "Content-Type": "application/json"},
                json={"prompt": prompt[:500], "aspect_ratio": "9:16", "duration": "5"},
                timeout=60)
            log(f"[KLING] Status: {r.status_code}")
            if r.status_code == 200:
                task_id = r.json().get("data", {}).get("task_id")
                if task_id and self._wait(task_id, token, out):
                    return True
            else:
                log(f"[KLING] Error: {r.text[:200]}")
        except ImportError:
            log("[KLING] PyJWT not installed")
        except Exception as e:
            log(f"[KLING] {e}")
        return False

    def _wait(self, task_id: str, token: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(
                    f"https://api.klingai.com/v1/videos/text2video/{task_id}",
                    headers={"Authorization": f"Bearer {token}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json().get("data", {})
                    status = data.get("task_status", "").lower()
                    log(f"[KLING] {status} ({int(time.time()-start)}s)")
                    if status == "succeed":
                        videos = data.get("task_result", {}).get("videos", [])
                        if videos and videos[0].get("url"):
                            return download_video(videos[0]["url"], out, "KLING")
                    if status == "failed":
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
            return False
        log("[REPLICATE] Starting...")
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            
            # 작동하는 모델만 사용
            for model in ["minimax/video-01", "tencent/hunyuan-video", "stability-ai/stable-video-diffusion"]:
                try:
                    log(f"[REPLICATE] Model: {model}")
                    
                    if model == "stability-ai/stable-video-diffusion":
                        # SVD는 이미지 필요 - 스킵
                        continue
                    
                    output = replicate.run(model, input={"prompt": prompt[:500]})
                    if output:
                        url = output if isinstance(output, str) else (output[0] if isinstance(output, list) else None)
                        if url and download_video(url, out, "REPLICATE"):
                            return True
                except Exception as e:
                    error_str = str(e).lower()
                    log(f"[REPLICATE] {model}: {str(e)[:100]}")
                    if "402" in str(e) or "credit" in error_str or "429" in str(e):
                        log("[REPLICATE] Rate limit or credits issue")
                        continue  # 다음 모델 시도
        except ImportError:
            log("[REPLICATE] SDK not installed")
        except Exception as e:
            log(f"[REPLICATE] Error: {str(e)[:100]}")
        return False

# ============================================================
# Video Generator with Rotation
# ============================================================
class VideoGenerator:
    def __init__(self):
        self.all_services = {}

        if Config.LUMA_API_KEY:
            self.all_services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
        if Config.STABILITY_API_KEY:
            self.all_services["stability"] = StabilityClient()
            log("[INIT] Stability ✓")
        if Config.RUNWAY_API_KEY:
            self.all_services["runway"] = RunwayClient()
            log("[INIT] Runway ✓")
        if Config.PIKA_API_KEY:
            self.all_services["pika"] = PikaClient()
            log("[INIT] Pika ✓")
        if Config.KLING_ACCESS_KEY:
            self.all_services["kling"] = KlingClient()
            log("[INIT] Kling ✓")
        if Config.REPLICATE_API_TOKEN:
            self.all_services["replicate"] = ReplicateClient()
            log("[INIT] Replicate ✓")

        log(f"[INIT] {len(self.all_services)} services ready")

    def _get_daily_order(self) -> list:
        """요일별 서비스 우선순위 (크레딧 분산)"""
        weekday = datetime.now().weekday()  # 0=월, 6=일

        # 요일별 첫 번째 서비스 (Luma 구독했으니 Luma 우선)
        primary = {
            0: "luma",       # 월
            1: "stability",  # 화
            2: "luma",       # 수
            3: "runway",     # 목
            4: "luma",       # 금
            5: "stability",  # 토
            6: "luma",       # 일
        }

        first = primary.get(weekday, "luma")

        # Failover 순서: Luma → Stability → Runway → Pika → Kling → Replicate
        fallback_order = ["luma", "stability", "runway", "pika", "kling", "replicate"]

        order = [first] + [s for s in fallback_order if s != first]

        log(f"[ROTATION] 요일({weekday}): {' → '.join(order)}")
        return order

    def generate(self, prompt: str, out: str) -> Tuple[bool, str]:
        order = self._get_daily_order()

        for name in order:
            if name not in self.all_services:
                continue

            client = self.all_services[name]
            log(f"\n{'='*30}\n[GEN] {name.upper()}\n{'='*30}")

            try:
                if client.generate(prompt, out):
                    return True, name.capitalize()
            except Exception as e:
                log(f"[GEN] {name}: {e}")

        return False, "None"


# ============================================================
# Main
# ============================================================
def main():
    log(f"{'='*40}\n[SHORTS] {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")

    try:
        log("\n[1] Product (블로그 연동)...")

        # 공통 주제 시스템 사용
        try:
            from shared.daily_topic import load_shared_topic
            shared = load_shared_topic()

            product = {
                "product_name": shared["product_name"],  # 크롤링에서 추출한 제품명!
                "tagline": f"Today's Pick: {shared['product_name']}",
                "emotional_hook": "Discover the best for you",
                "blog_topic": shared["blog_topic"],
                "visual": shared["shorts_visual"],
            }
            log(f"[TOPIC] {shared['blog_topic']} → {shared['product_name']} (source: {shared['source']})")

        except Exception as e:
            log(f"[TOPIC] 공통 주제 실패: {e}, AI 생성기 사용")
            try:
                from shorts.ai_storyline_generator import AIStorylineGenerator
                product = AIStorylineGenerator().generate_daily_product_topic()
            except:
                product = {"product_name": "스마트 라이프", "tagline": "더 나은 내일", "emotional_hook": "혁신적인 제품"}

        name = product.get('product_name', '스마트 제품')
        log(f"[STORY] {name}")

        log("\n[2] Generate video...")
        prompt = build_prompt(product)
        log(f"[PROMPT] {prompt[:100]}...")
        success, svc = VideoGenerator().generate(prompt, out)

        if not success:
            send_telegram(f"❌ 영상 생성 실패\n\n📦 {name}\n💡 모든 AI 서비스 실패", False)
            return False

        log(f"\n[SUCCESS] {svc}")
        if not Path(out).exists() or Path(out).stat().st_size < 50000:
            raise Exception("Invalid video file")

        log("\n[3] Affiliate links...")
        links = AffiliateLinkGenerator.generate_all(name)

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
            send_telegram(f"🎬 업로드 완료!\n\n📦 {name}\n🎥 {svc}\n🔗 {url}", True)
        except Exception as e:
            log(f"[UPLOAD] Error: {e}")
            send_telegram(f"영상 생성 완료, 업로드 실패\n\n🎥 {svc}\n❌ {str(e)[:100]}", False)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        import traceback
        log(traceback.format_exc()[:500])
        send_telegram(f"실패: {str(e)[:200]}", False)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
