#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Daily Shorts Pipeline - Extended Failover System"""

import os, sys, time, hmac, hashlib, requests, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple

sys.path.insert(0, str(Path(__file__).parent. parent))


class Config:
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
    PIKA_API_KEY = os.getenv("PIKA_API_KEY")  # 🔧 추가
    KLING_ACCESS_KEY = os.getenv("KLING_ACCESS_KEY")  # 🔧 추가
    KLING_SECRET_KEY = os.getenv("KLING_SECRET_KEY")  # 🔧 추가
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    GENMO_API_KEY = os.getenv("GENMO_API_KEY")  # 🔧 추가
    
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
        logs = [l for l in _log_buffer if any(k in l for k in ["[RUNWAY]","[LUMA]","[PIKA]","[KLING]","[REPLICATE]","[GENMO]","[SUCCESS]","[FAILED]","[DONE]","error","Error"])][-15:]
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
            sig = hmac.new(Config.COUPANG_SECRET_KEY. encode(), (dt + method + path).encode(), hashlib.sha256).hexdigest()
            r = requests.post(f"https://api-gateway.coupang.com{path}",
                json={"coupangUrls": [f"https://www.coupang.com/np/search?q={encoded}"]},
                headers={"Authorization": f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={dt}, signature={sig}", "Content-Type": "application/json"}, timeout=10)
            if r.status_code == 200 and r.json().get("data"):
                return r.json()["data"][0].get("shortenUrl", f"https://www.coupang.com/np/search? q={encoded}")
        except:  pass
        return f"https://www.coupang.com/np/search? q={encoded}"

    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PA_PARTNER_TAG}" if Config.AMAZON_PA_PARTNER_TAG else f"https://www.amazon.com/s?k={encoded}"

    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        return f"https://search.shopping.naver.com/search/all?query={urllib.parse.quote(keyword)}"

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


def build_prompt(product:  Dict[str, Any]) -> str:
    """제품 카테고리별 맞춤 프롬프트"""
    name = product.get('product_name', 'premium product')
    tagline = product.get('tagline', '')
    hook = product.get('emotional_hook', '')
    name_lower = name.lower()
    
    if any(k in name_lower for k in ['슬립', 'sleep', '수면', '베개', '매트리스', '이불', '잠']):
        visual = "cozy bedroom, moonlight, peaceful sleeping, fluffy pillows, calming blue"
    elif any(k in name_lower for k in ['백', 'bag', '가방', '트래블', '에코', '여행']):
        visual = "adventure travel, beautiful landscape, sunset, stylish bag"
    elif any(k in name_lower for k in ['뷰티', 'beauty', '스킨', '화장', '크림']):
        visual = "spa aesthetic, water droplets, dewy skin, soft pink lighting"
    elif any(k in name_lower for k in ['테크', 'tech', '스마트', '전자', '워치']):
        visual = "futuristic, holographic, sleek metallic, blue LED"
    elif any(k in name_lower for k in ['푸드', 'food', '음식', '커피', '건강']):
        visual = "warm kitchen, steam, fresh ingredients, appetizing"
    elif any(k in name_lower for k in ['펫', 'pet', '반려', '강아지', '고양이']):
        visual = "happy pets, cozy home, soft fur, warm sunlight"
    elif any(k in name_lower for k in ['피트니스', 'fitness', '운동', '헬스']):
        visual = "dynamic gym, athletic movement, energetic"
    elif any(k in name_lower for k in ['가족', 'family', '키즈', '아이', '육아']):
        visual = "happy family, warm living room, children laughing, golden light"
    elif any(k in name_lower for k in ['게임', 'game', '큐브', '퍼즐', '장난감']):
        visual = "colorful playroom, fun activity, bright cheerful"
    elif any(k in name_lower for k in ['시간', 'time', '순간', '모먼트']):
        visual = "precious moments, golden hour, emotional storytelling"
    else:
        visual = "elegant dark studio, dramatic spotlight, luxury"
    
    return f"""Cinematic commercial for "{name}". {hook}. {tagline}.  
Scene:  {visual}.Style: High-end ad, shallow DOF, cinematic color. 
Camera:  Smooth slow motion, elegant transitions. Mood: Aspirational, emotional. 
NO TEXT, NO WORDS, NO LETTERS. Pure visual storytelling."""[:1000]


# ============================================================
# 1. Runway Client (구독)
# ============================================================
class RunwayClient: 
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[RUNWAY] Not configured")
            return False
        log("[RUNWAY] Starting...")
        try: 
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.key
            client = RunwayML()
            for model, dur in [("veo3.1", 8), ("veo3.1_fast", 8)]:
                log(f"[RUNWAY] {model}")
                try:
                    task = client.text_to_video.create(model=model, prompt_text=prompt[:1000], ratio="720:1280", duration=dur)
                    result = task.wait_for_task_output()
                    if result: 
                        url = result.get("output", result.get("url")) if isinstance(result, dict) else result
                        if isinstance(url, list):url = url[0]
                        if url and download_video(url, out, "RUNWAY"):
                            return True
                except Exception as e:
                    log(f"[RUNWAY] {str(e)[:80]}")
                    if "credits" in str(e).lower():break
        except ImportError:
            log("[RUNWAY] SDK not installed")
        return False


# ============================================================
# 2. Luma Client (무료 30/월) - 현재 메인! 
# ============================================================
class LumaClient:
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[LUMA] Not configured")
            return False
        log("[LUMA] Starting...")
        for model in ["ray-2", "ray-flash-2"]:
            try: 
                log(f"[LUMA] Model: {model}")
                r = requests.post(f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                    json={"model": model, "prompt": prompt[:500], "aspect_ratio": "9:16", "loop": True}, timeout=60)
                log(f"[LUMA] {r.status_code}")
                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, out): return True
                elif r.status_code == 402:
                    log("[LUMA] Credits exhausted")
                    break
            except Exception as e: 
                log(f"[LUMA] {e}")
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
                        if url: return download_video(url, out, "LUMA")
                    if state == "failed":  return False
            except:  pass
            time.sleep(10)
        return False


# ============================================================
# 🔧 3. Pika Client (무료 250 + 30/일) - 새로 추가!
# ============================================================
class PikaClient: 
    def __init__(self):
        self.key = Config.PIKA_API_KEY
        self.url = "https://api.pika.art/v1"

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[PIKA] Not configured")
            return False
        log("[PIKA] Starting...")
        try:
            r = requests.post(f"{self.url}/generate",
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                json={"prompt": prompt[:500], "aspect_ratio": "9:16", "duration":10}, timeout=60)
            log(f"[PIKA] {r.status_code}")
            if r.status_code in [200, 201]:
                data = r.json()
                video_id = data.get("id") or data.get("video_id")
                if video_id and self._wait(video_id, out): return True
            elif r.status_code == 402:
                log("[PIKA] Credits exhausted")
        except Exception as e: 
            log(f"[PIKA] {e}")
        return False

    def _wait(self, vid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try: 
                r = requests.get(f"{self.url}/videos/{vid}", headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").lower()
                    log(f"[PIKA] {status} ({int(time.time()-start)}s)")
                    if status in ["completed", "finished", "success"]:
                        url = data.get("video_url") or data.get("url")
                        if url: return download_video(url, out, "PIKA")
                    if status == "failed":  return False
            except: pass
            time.sleep(10)
        return False


# ============================================================
# 🔧 4. Kling Client (직접 API) - 새로 추가!
# ============================================================
class KlingClient: 
    def __init__(self):
        self.access_key = Config.KLING_ACCESS_KEY
        self.secret_key = Config.KLING_SECRET_KEY
        self.url = "https://api.klingai.com/v1"

    def generate(self, prompt: str, out: str) -> bool:
        if not self.access_key or not self.secret_key:
            log("[KLING] Not configured")
            return False
        log("[KLING] Starting...")
        try:
            import jwt
            timestamp = int(time.time())
            payload = {"iss": self.access_key, "exp": timestamp + 1800, "nbf": timestamp - 5}
            token = jwt.encode(payload, self.secret_key, algorithm="HS256")
            
            r = requests.post(f"{self.url}/videos/text2video",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={"prompt": prompt[:500], "aspect_ratio": "9:16", "duration":"5"}, timeout=60)
            log(f"[KLING] {r.status_code}")
            if r.status_code == 200:
                task_id = r.json().get("data", {}).get("task_id")
                if task_id and self._wait(task_id, token, out): return True
        except ImportError:
            log("[KLING] PyJWT not installed")
        except Exception as e:
            log(f"[KLING] {e}")
        return False

    def _wait(self, task_id: str, token: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try: 
                r = requests.get(f"{self.url}/videos/text2video/{task_id}",
                    headers={"Authorization": f"Bearer {token}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json().get("data", {})
                    status = data.get("task_status", "").lower()
                    log(f"[KLING] {status} ({int(time.time()-start)}s)")
                    if status == "succeed":
                        videos = data.get("task_result", {}).get("videos", [])
                        if videos and videos[0].get("url"):
                            return download_video(videos[0]["url"], out, "KLING")
                    if status == "failed": return False
            except: pass
            time.sleep(10)
        return False


# ============================================================
# 5. Replicate Client (무료 티어)
# ============================================================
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
            models = ["minimax/video-01", "luma/ray"]
            for model in models: 
                try:
                    log(f"[REPLICATE] {model}")
                    output = replicate.run(model, input={"prompt": prompt[:500]})
                    if output:
                        url = output if isinstance(output, str) else (output[0] if isinstance(output, list) else None)
                        if url and download_video(url, out, "REPLICATE"): return True
                except Exception as e:
                    log(f"[REPLICATE] {str(e)[:80]}")
        except ImportError: 
            log("[REPLICATE] Not installed")
        return False


# ============================================================
# 🔧 6. Genmo Client (무료 Beta) - 새로 추가!
# ============================================================
class GenmoClient:
    def __init__(self):
        self.key = Config.GENMO_API_KEY
        self.url = "https://api.genmo.ai/v1"

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[GENMO] Not configured")
            return False
        log("[GENMO] Starting...")
        try: 
            r = requests.post(f"{self.url}/generate",
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                json={"prompt": prompt[:500], "type": "video"}, timeout=60)
            log(f"[GENMO] {r.status_code}")
            if r.status_code in [200, 201]: 
                data = r.json()
                url = data.get("url") or data.get("video_url")
                if url and download_video(url, out, "GENMO"): return True
        except Exception as e:
            log(f"[GENMO] {e}")
        return False


# ============================================================
# Video Generator - 확장된 Failover 시스템
# ============================================================
class VideoGenerator: 
    def __init__(self):
        self.services: List[Tuple[str, Any]] = []
        
        # Failover 순서
        if Config.RUNWAY_API_KEY: 
            self.services.append(("Runway", RunwayClient()))
            log("[INIT] Runway ✓")
        if Config.LUMA_API_KEY: 
            self.services.append(("Luma", LumaClient()))
            log("[INIT] Luma ✓")
        if Config.PIKA_API_KEY:   # 🔧 추가
            self.services.append(("Pika", PikaClient()))
            log("[INIT] Pika ✓")
        if Config.KLING_ACCESS_KEY:  # 🔧 추가
            self.services.append(("Kling", KlingClient()))
            log("[INIT] Kling ✓")
        if Config.REPLICATE_API_TOKEN: 
            self.services.append(("Replicate", ReplicateClient()))
            log("[INIT] Replicate ✓")
        if Config.GENMO_API_KEY:  # 🔧 추가
            self.services.append(("Genmo", GenmoClient()))
            log("[INIT] Genmo ✓")
        
        log(f"[INIT] {len(self.services)} services ready")

    def generate(self, prompt: str, out: str) -> Tuple[bool, str]:
        for name, client in self.services:
            log(f"\n{'='*30}\n[GEN] {name}\n{'='*30}")
            try:
                if client.generate(prompt, out):
                    return True, name
            except Exception as e:
                log(f"[GEN] {name}:  {e}")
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
            product = {"product_name": "스마트 라이프", "tagline": "더 나은 내일", "emotional_hook": "혁신적인 제품"}
        name = product.get('product_name', '스마트 제품')
        log(f"[STORY] {name}")

        log("\n[2] Generate...")
        prompt = build_prompt(product)
        log(f"[PROMPT] {prompt[: 80]}...")
        success, svc = VideoGenerator().generate(prompt, out)

        if not success:
            send_telegram(f"❌ 영상 생성 실패\n\n📦 {name}\n💡 모든 AI 서비스 실패", False)
            return False

        log(f"\n[SUCCESS] {svc}")
        if not Path(out).exists() or Path(out).stat().st_size < 50000:
            raise Exception("Invalid video")

        log("\n[3] Links...")
        links = AffiliateLinkGenerator.generate_all(name)

        log("\n[4] Upload...")
        title = f"{name} - {product.get('tagline', '')}"[: 100]
        desc = f"""{product.get('emotional_hook', '')}

✨ {name}

🛒 쿠팡
{links['coupang']}

🌐 아마존
{links['amazon']}

🔍 네이버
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
