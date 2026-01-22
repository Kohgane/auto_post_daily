#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Daily Shorts Pipeline"""

import os, sys, time, hmac, hashlib, requests, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))


class Config:
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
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
        logs = [l for l in _log_buffer if any(k in l for k in ["[RUNWAY]","[POLLO]","[LUMA]","[REPLICATE]","[SUCCESS]","[FAILED]","[DONE]","error","Error"])][-15:]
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
            sig = hmac.new(Config.COUPANG_SECRET_KEY.encode(), (dt + method + path).encode(), hashlib.sha256).hexdigest()
            r = requests.post(f"https://api-gateway.coupang.com{path}",
                json={"coupangUrls": [f"https://www.coupang.com/np/search?q={encoded}"]},
                headers={"Authorization": f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={dt}, signature={sig}", "Content-Type": "application/json"}, timeout=10)
            if r.status_code == 200 and r.json().get("data"):
                log("[COUPANG] ✓")
                return r.json()["data"][0].get("shortenUrl", f"https://www.coupang.com/np/search?q={encoded}")
        except: 
            pass
        return f"https://www.coupang.com/np/search?q={encoded}"

    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PA_PARTNER_TAG}" if Config.AMAZON_PA_PARTNER_TAG else f"https://www.amazon.com/s?k={encoded}"

    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        return f"https://search.shopping.naver.com/search/all? query={urllib.parse.quote(keyword)}"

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

# shorts/run_daily.py - build_prompt 함수 수정

# ============================================================
# 🔧 수정됨:  더 많은 카테고리 + 가족/키즈/게임 추가
# ============================================================
def build_prompt(product:  Dict[str, Any]) -> str:
    """제품 특징을 반영한 맞춤 프롬프트 생성"""
    name = product.get('product_name', 'premium product')
    tagline = product.get('tagline', '')
    hook = product.get('emotional_hook', '')
    
    name_lower = name.lower()
    
    # 카테고리별 시각적 요소 (더 많은 키워드 추가)
    if any(k in name_lower for k in ['슬립', 'sleep', '수면', '베개', '매트리스', '이불', '잠', '침대']):
        visual = "cozy bedroom at night, soft moonlight, person peacefully sleeping, fluffy pillows, calming blue"
        product_shot = "luxurious bedding floating in dreamy clouds"
    
    elif any(k in name_lower for k in ['백', 'bag', '가방', '배낭', '캐리어', '트래블', '에코', '여행']):
        visual = "adventure travel, beautiful landscape, sunset, person with stylish bag, wanderlust"
        product_shot = "premium travel bag on exotic location"
    
    elif any(k in name_lower for k in ['뷰티', 'beauty', '스킨', '화장', '크림', '세럼', '마스크팩']):
        visual = "clean spa aesthetic, water droplets, dewy skin, soft pink lighting"
        product_shot = "skincare product with water splash"
    
    elif any(k in name_lower for k in ['테크', 'tech', '스마트', '전자', '기기', '워치', '이어폰', '충전']):
        visual = "futuristic environment, holographic displays, sleek metallic, blue LED"
        product_shot = "gadget with glowing interface"
    
    elif any(k in name_lower for k in ['푸드', 'food', '음식', '커피', '차', '건강', '영양', '비타민']):
        visual = "warm kitchen, steam rising, fresh ingredients, appetizing"
        product_shot = "delicious food with fresh garnish"
    
    elif any(k in name_lower for k in ['펫', 'pet', '반려', '강아지', '고양이', '애견', '애묘']):
        visual = "happy pets playing, cozy home, soft fur, warm sunlight"
        product_shot = "pet product with adorable animal"
    
    elif any(k in name_lower for k in ['피트니스', 'fitness', '운동', '헬스', '요가', '다이어트', '근육']):
        visual = "dynamic gym, athletic movement, energetic mood"
        product_shot = "fitness equipment in action"
    
    elif any(k in name_lower for k in ['홈', 'home', '인테리어', '가구', '리빙', '수납', '정리']):
        visual = "stylish modern interior, natural light, minimalist design"
        product_shot = "home decor in beautiful room"
    
    # 🔧 추가: 가족/키즈/게임/교육
    elif any(k in name_lower for k in ['가족', 'family', '키즈', 'kids', '아이', '어린이', '육아', '베이비']):
        visual = "happy family together, warm living room, children laughing, joyful moments, soft golden light"
        product_shot = "family product with happy parents and kids playing together"
    
    elif any(k in name_lower for k in ['게임', 'game', '큐브', '퍼즐', '보드', '장난감', '토이', '놀이']):
        visual = "colorful playroom, fun activity, hands playing with toy, bright cheerful atmosphere"
        product_shot = "interactive toy or game being enjoyed"
    
    elif any(k in name_lower for k in ['교육', 'edu', '학습', '공부', '책', 'book', '문구']):
        visual = "bright study room, organized desk, focused learning, inspirational atmosphere"
        product_shot = "educational product in use"
    
    elif any(k in name_lower for k in ['아웃도어', 'outdoor', '캠핑', 'camp', '등산', '하이킹', '자전거']):
        visual = "beautiful nature, mountain or forest, adventure vibes, fresh air"
        product_shot = "outdoor gear in scenic nature"
    
    elif any(k in name_lower for k in ['패션', 'fashion', '옷', '의류', '신발', '악세서리', '주얼리']):
        visual = "fashion runway aesthetic, elegant model pose, stylish urban backdrop"
        product_shot = "fashionable item with elegant styling"
    
    elif any(k in name_lower for k in ['자동차', 'car', '차량', '드라이브', '오토']):
        visual = "sleek car on scenic road, sunset drive, speed and freedom"
        product_shot = "automotive product with premium car"
    
    elif any(k in name_lower for k in ['오피스', 'office', '업무', '비즈니스', '회사', '직장']):
        visual = "modern office space, professional setting, productivity vibes"
        product_shot = "office product in professional environment"
    
    elif any(k in name_lower for k in ['음악', 'music', '오디오', '스피커', '헤드폰', '사운드']):
        visual = "music studio, sound waves visualization, rhythm and beats"
        product_shot = "audio product with musical atmosphere"
    
    elif any(k in name_lower for k in ['시간', 'time', '시계', 'clock', '워치', '타이머']):
        visual = "elegant timepiece, golden hour lighting, precious moments concept"
        product_shot = "time-related product with elegant styling"
    
    else:
        # 기본:  제품명 자체를 시각화
        visual = f"elegant showcase for {name}, premium quality, aspirational lifestyle"
        product_shot = f"{name} displayed beautifully with dramatic lighting"
    
    return f"""Cinematic commercial for "{name}". {hook}. {tagline}. 

Scene: {visual}. 
Product shot: {product_shot}.

Style: High-end advertisement, shallow depth of field, cinematic color grading.
Camera: Smooth slow motion, elegant transitions. 
Mood: Aspirational, emotional, compelling. 

CRITICAL:  NO TEXT, NO WORDS, NO LETTERS. Pure visual storytelling."""[:1000]
# ============================================================

class RunwayClient:
    def __init__(self):
        self.key = Config.RUNWAY_API_KEY
        self.url = "https://api.dev.runwayml.com/v1"
        self.headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json", "X-Runway-Version": "2024-11-06"}

    def generate(self, prompt: str, out:  str) -> bool:
        if not self.key:
            log("[RUNWAY] Not configured")
            return False
        log("[RUNWAY] Starting...")
        try:
            from runwayml import RunwayML
            os.environ["RUNWAYML_API_SECRET"] = self.key
            client = RunwayML()
            for model, dur in [("veo3.1", 8), ("veo3.1_fast", 8), ("veo3", 8)]:
                log(f"[RUNWAY] SDK {model}")
                try:
                    task = client.text_to_video.create(model=model, prompt_text=prompt[:1000], ratio="720:1280", duration=dur)
                    result = task.wait_for_task_output()
                    if result: 
                        url = result.get("output", result.get("url")) if isinstance(result, dict) else result
                        if isinstance(url, list):url = url[0]
                        if url and download_video(url, out, "RUNWAY"):
                            return True
                except Exception as e: 
                    log(f"[RUNWAY] {model}: {str(e)[:80]}")
                    if "credits" in str(e).lower():
                        break
        except ImportError:
            log("[RUNWAY] SDK not installed")
        return False


class PolloClient:
    MODELS = {"pollo/pollo-v2-0":5, "pollo/pollo-v1-5":6}

    def __init__(self):
        self.key = Config.POLLO_API_KEY

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            log("[POLLO] Not configured")
            return False
        log(f"[POLLO] Trying {len(self.MODELS)} models...")
        for i, (model, length) in enumerate(self.MODELS.items(), 1):
            log(f"[POLLO] [{i}/{len(self.MODELS)}] {model}")
            try:
                r = requests.post(f"https://pollo.ai/api/platform/generation/{model}",
                    json={"input": {"prompt": prompt[:500], "length": length, "resolution": "1080p", "aspectRatio": "9:16"}},
                    headers={"x-api-key": self.key, "Content-Type": "application/json"}, timeout=60)
                log(f"[POLLO] {r.status_code}")
                if r.status_code == 200:
                    tid = r.json().get("taskId") or r.json().get("id")
                    if tid and self._wait(tid, out):
                        return True
                elif r.status_code in [402, 403]: 
                    log("[POLLO] Credits issue")
            except Exception as e:
                log(f"[POLLO] Error: {e}")
        return False

    def _wait(self, tid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(f"https://pollo.ai/api/platform/task/{tid}", headers={"x-api-key": self.key}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    status = str(data.get("status", "")).lower()
                    log(f"[POLLO] {status} ({int(time.time()-start)}s)")
                    if status in ["completed", "success", "done", "succeeded"]:
                        url = data.get("output", {}).get("video") or data.get("videoUrl") or data.get("url")
                        if url: 
                            return download_video(url, out, "POLLO")
                    if status in ["failed", "error"]:
                        return False
            except: 
                pass
            time.sleep(10)
        return False


class ReplicateClient:
    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt:  str, out: str) -> bool:
        if not self.token:
            log("[REPLICATE] Not configured")
            return False
        log("[REPLICATE] Starting...")
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token
            for model in ["minimax/video-01", "luma/ray"]:
                try:
                    log(f"[REPLICATE] {model}")
                    output = replicate.run(model, input={"prompt": prompt[:500]})
                    if output:
                        url = output if isinstance(output, str) else (output[0] if isinstance(output, list) else None)
                        if url and download_video(url, out, "REPLICATE"):
                            return True
                except Exception as e: 
                    log(f"[REPLICATE] {str(e)[:80]}")
        except ImportError:
            log("[REPLICATE] Not installed")
        return False


class LumaClient:
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt:  str, out: str) -> bool:
        if not self.key:
            log("[LUMA] Not configured")
            return False
        log("[LUMA] Starting...")
        
        # ray-2가 가장 고퀄, loop=true로 반복 효과
        models = ["ray-2", "ray-flash-2"]
        
        for model in models:
            try:
                log(f"[LUMA] Model: {model}")
                r = requests.post(
                    f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "prompt": prompt[:500],
                        "aspect_ratio": "9:16",
                        "loop": True  # 반복 효과로 더 길어보이게
                    },
                    timeout=60
                )
                log(f"[LUMA] {r.status_code}")
                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, out):
                        return True
                elif r.status_code == 402:
                    log("[LUMA] Credits issue")
                    break
                else:
                    log(f"[LUMA] {r.text[:100]}")
            except Exception as e:
                log(f"[LUMA] Error: {e}")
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
                        if url:
                            return download_video(url, out, "LUMA")
                    if state == "failed":
                        log(f"[LUMA] Failed: {data.get('failure_reason')}")
                        return False
            except:
                pass
            time.sleep(10)
        return False


class VideoGenerator:
    def __init__(self):
        self.services: List[Tuple[str, Any]] = []
        if Config.RUNWAY_API_KEY:
            self.services.append(("Runway", RunwayClient()))
            log("[INIT] Runway ✓")
        if Config.POLLO_API_KEY: 
            self.services.append(("Pollo", PolloClient()))
            log("[INIT] Pollo ✓")
        if Config.REPLICATE_API_TOKEN:
            self.services.append(("Replicate", ReplicateClient()))
            log("[INIT] Replicate ✓")
        if Config.LUMA_API_KEY:
            self.services.append(("Luma", LumaClient()))
            log("[INIT] Luma ✓")
        log(f"[INIT] {len(self.services)} services")

    def generate(self, prompt: str, out: str) -> Tuple[bool, str]:
        for name, client in self.services:
            log(f"\n{'='*30}\n[GEN] {name}\n{'='*30}")
            try:
                if client.generate(prompt, out):
                    return True, name
            except Exception as e:
                log(f"[GEN] {name}: {e}")
        return False, "None"

# ============================================================
# 🔧 수정됨: 프롬프트 로그에 출력
# ============================================================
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
        log(f"[PROMPT] {len(prompt)} chars: {prompt[:100]}...")  # <-- 수정:  프롬프트 미리보기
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
        title = f"{name} - {product.get('tagline', '')}"[:100]
        desc = f"""{product.get('emotional_hook', '')}

✨ {name}

🛒 쿠팡
{links['coupang']}

🌐 아마존
{links['amazon']}

🔍 네이버
{links['naver']}

#shorts #추천 #꿀템 #쇼핑"""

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
# ============================================================

if __name__ == "__main__":
    sys.exit(0 if main() else 1)
