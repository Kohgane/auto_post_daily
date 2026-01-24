#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Daily Shorts Pipeline - 요일별 로테이션"""

import os, sys, time, hmac, hashlib, requests, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))


class Config:
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
    PIKA_API_KEY = os.getenv("PIKA_API_KEY")
    KLING_ACCESS_KEY = os.getenv("KLING_ACCESS_KEY")
    KLING_SECRET_KEY = os.getenv("KLING_SECRET_KEY")
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    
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
        logs = [l for l in _log_buffer if any(k in l for k in 
            ["[RUNWAY]","[LUMA]","[PIKA]","[KLING]","[REPLICATE]",
             "[SUCCESS]","[FAILED]","[DONE]","[ROTATION]","error","Error"])][-15:]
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
        except:  pass
        return f"https://www.coupang.com/np/search?q={encoded}"

    @staticmethod
    def generate_amazon_link(keyword: str) -> str:
        encoded = urllib.parse.quote(keyword)
        if Config.AMAZON_PA_PARTNER_TAG:
            return f"https://www.amazon.com/s?k={encoded}&tag={Config.AMAZON_PA_PARTNER_TAG}"
        return f"https://www.amazon.com/s?k={encoded}"

    @staticmethod
    def generate_naver_link(keyword: str) -> str:
        return f"https://search.shopping.naver.com/search/all? query={urllib.parse.quote(keyword)}"

    @classmethod
    def generate_all(cls, name: str) -> Dict[str, str]:
        return {
            "coupang": cls.generate_coupang_link(name),
            "amazon": cls.generate_amazon_link(name),
            "naver": cls.generate_naver_link(name)
        }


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

# build_prompt 함수 수정

def build_prompt(product: Dict[str, Any]) -> str:
    """블로그 주제 연동 프롬프트"""
    name = product.get('product_name', 'premium product')
    tagline = product.get('tagline', '')
    hook = product.get('emotional_hook', '')
    blog_topic = product.get('blog_topic', '')  # 🆕 블로그 주제
    
    # 블로그 주제로 visual 결정
    if blog_topic:
        try:
            from shared.daily_topic import get_shorts_info
            shorts_info = get_shorts_info(blog_topic)
            visual = shorts_info["visual"]
        except:
            visual = "elegant product showcase, premium quality"
    else:
        # 기존 키워드 매칭 로직 유지
        full_text = f"{name} {tagline} {hook}".lower()
    
    # 카테고리 매칭 (더 많은 키워드)
    if any(k in full_text for k in ['슬립', 'sleep', '수면', '베개', '이불', '침대', '잠']):
        visual = "cozy bedroom, moonlight, peaceful sleeping, calming blue"
        
    elif any(k in full_text for k in ['선풍기', 'fan', '에어컨', '쿨러', '시원', '바람', '냉방']):
        visual = "cool breeze, refreshing wind, summer relief, clean white design"
        
    elif any(k in full_text for k in ['백', 'bag', '가방', '트래블', '여행', '캐리어']):
        visual = "adventure travel, beautiful landscape, sunset, stylish bag"
        
    elif any(k in full_text for k in ['뷰티', 'beauty', '스킨', '화장', '크림', '세럼']):
        visual = "spa aesthetic, water droplets, dewy skin, soft pink"
        
    elif any(k in full_text for k in ['테크', 'tech', '스마트', '전자', '워치', '이어폰']):
        visual = "futuristic, holographic, sleek metallic, blue LED"
        
    elif any(k in full_text for k in ['푸드', 'food', '음식', '커피', '건강', '영양']):
        visual = "warm kitchen, steam, fresh ingredients, appetizing"
        
    elif any(k in full_text for k in ['펫', 'pet', '반려', '강아지', '고양이']):
        visual = "happy pets, cozy home, soft fur, warm sunlight"
        
    elif any(k in full_text for k in ['피트니스', 'fitness', '운동', '헬스', '요가']):
        visual = "dynamic gym, athletic movement, energetic"
        
    elif any(k in full_text for k in ['가족', 'family', '키즈', '아이', '육아', '베이비']):
        visual = "happy family, warm living room, children laughing, golden light"
        
    elif any(k in full_text for k in ['게임', 'game', '큐브', '퍼즐', '장난감', '토이']):
        visual = "colorful playroom, fun activity, bright cheerful"
        
    elif any(k in full_text for k in ['꿈', 'dream', '희망', '미래', '영감', '감성']):
        visual = "dreamy clouds, soft pastel colors, magical atmosphere, inspiration"
        
    elif any(k in full_text for k in ['책', 'book', '독서', '문구', '노트', '펜']):
        visual = "cozy reading nook, warm lamp light, books, peaceful study"
        
    elif any(k in full_text for k in ['음악', 'music', '스피커', '헤드폰', '오디오']):
        visual = "music studio, sound waves, rhythm, artistic atmosphere"
        
    elif any(k in full_text for k in ['홈', 'home', '인테리어', '가구', '리빙', '데코']):
        visual = "stylish modern interior, natural light, minimalist design"
        
    elif any(k in full_text for k in ['아웃도어', 'outdoor', '캠핑', '등산', '자연']):
        visual = "beautiful nature, mountains, fresh air, adventure"
        
    else:
        # 기본:  제품명 자체를 영어로 설명
        visual = "elegant product showcase, premium quality"
    
    return f"""Cinematic commercial for {name}.{hook}.{tagline}.
Scene: {visual}.
Style: High-end advertisement, shallow depth of field, cinematic color grading.
Camera: Smooth slow motion, elegant movement.
Mood: Aspirational, emotional, compelling.

CRITICAL - NO TEXT ALLOWED:
- ABSOLUTELY NO TEXT, WORDS, or LETTERS in the video
- NO LOGOS, NO BRAND NAMES, NO NUMBERS
- Pure visual storytelling only"""[:1000]

# ============================================================
# Clients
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
            for model in ["gen4_turbo", "gen3a_turbo", "gen3"]:
                try:
                    log(f"[RUNWAY] {model}")
                    task = client.text_to_video.create(
                        model=model, prompt_text=prompt[:500], 
                        ratio="720:1280", duration=5)
                    result = task.wait_for_task_output()
                    if result: 
                        url = result.get("output") or result.get("url")
                        if isinstance(url, list): url = url[0]
                        if url and download_video(url, out, "RUNWAY"):
                            return True
                except Exception as e: 
                    log(f"[RUNWAY] {str(e)[:80]}")
                    if "credits" in str(e).lower(): break
        except ImportError:
            log("[RUNWAY] SDK not installed")
        return False


class LumaClient:
    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str) -> bool:
        if not self.key:
            return False
        log("[LUMA] Starting...")
        for model in ["ray-2", "ray-flash-2"]:
            try:
                log(f"[LUMA] Model: {model}")
                r = requests.post(
                    f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}", 
                             "Content-Type": "application/json"},
                    json={"model": model, "prompt": prompt[:500], 
                          "aspect_ratio": "9:16", "loop": True}, 
                    timeout=60)
                log(f"[LUMA] {r.status_code}")
                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, out): 
                        return True
                elif r.status_code == 400:
                      log(f"[LUMA] Error: {r.text[:200]}")  # 왜 실패했는지 알 수 있게
                    break
            except Exception as e:
                log(f"[LUMA] {e}")
        return False

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 600: 
            try:
                r = requests.get(
                    f"{self.url}/generations/{gid}",
                    headers={"Authorization": f"Bearer {self.key}"}, timeout=30)
                if r.status_code == 200:
                    data = r.json()
                    state = data.get("state", "")
                    log(f"[LUMA] {state} ({int(time.time()-start)}s)")
                    if state == "completed":
                        url = data.get("assets", {}).get("video")
                        if url: return download_video(url, out, "LUMA")
                    if state == "failed": return False
            except: pass
            time.sleep(10)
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
            log(f"[PIKA] {r.status_code}")
            if r.status_code in [200, 201]:
                data = r.json()
                vid = data.get("id") or data.get("video_id")
                if vid and self._wait(vid, out): 
                    return True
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
                        if url: return download_video(url, out, "PIKA")
                    if status == "failed": return False
            except: pass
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
            log(f"[KLING] {r.status_code}")
            if r.status_code == 200:
                task_id = r.json().get("data", {}).get("task_id")
                if task_id and self._wait(task_id, token, out): 
                    return True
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
                    if status == "failed": return False
            except: pass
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


# ============================================================
# 🔧 수정됨: 요일별 로테이션 VideoGenerator
# ============================================================
class VideoGenerator:
    def __init__(self):
        self.all_services = {}
        
        if Config.RUNWAY_API_KEY:
            self.all_services["runway"] = RunwayClient()
            log("[INIT] Runway ✓")
        if Config.LUMA_API_KEY: 
            self.all_services["luma"] = LumaClient()
            log("[INIT] Luma ✓")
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

    def _get_daily_order(self) -> list:                              # <-- 🔧 추가:  요일별 로테이션
        """요일별 서비스 우선순위"""
        weekday = datetime.now().weekday()  # 0=월, 6=일
        
        primary = {
            0: "luma",      # 월요일
            1: "runway",    # 화요일
            2: "luma",      # 수요일
            3: "pika",      # 목요일
            4: "runway",    # 금요일
            5: "luma",      # 토요일
            6: "kling",     # 일요일
        }
        
        first = primary.get(weekday, "luma")
        fallback = ["luma", "runway", "pika", "kling", "replicate"]
        order = [first] + [s for s in fallback if s != first]
        
        log(f"[ROTATION] 요일({weekday}): {' → '.join(order)}")
        return order

    def generate(self, prompt: str, out: str) -> Tuple[bool, str]:
        order = self._get_daily_order()                              # <-- 🔧 수정
        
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


def main():
    log(f"{'='*40}\n[SHORTS] {datetime.now().isoformat()}\n{'='*40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")

    try:
        log("\n[1] Product...")
        try:
            from shared.daily_topic import load_shared_topic
            shared = load_shared_topic()
            
            product = {
                "product_name": shared["shorts_category"],
                "tagline": f"오늘의 추천 {shared['shorts_category']}",
                "emotional_hook": "당신의 일상을 바꿀 아이템",
                "blog_topic": shared["blog_topic"],  # 블로그 주제 저장
            }
            log(f"[TOPIC] 블로그: {shared['blog_topic']} → Shorts: {shared['shorts_category']}")
            
        except Exception as e:
            log(f"[TOPIC] 공통 주제 실패: {e}, AI 생성기 사용")
            # Fallback: 기존 AI 생성기
            try:
                from shorts.ai_storyline_generator import AIStorylineGenerator
                product = AIStorylineGenerator().generate_daily_product_topic()
            except:
                product = {"product_name": "스마트 라이프", "tagline": "더 나은 내일", "emotional_hook": "혁신적인 제품"}
        
        name = product.get('product_name', '스마트 제품')
        log(f"[STORY] {name}")

        log("\n[2] Generate...")
        prompt = build_prompt(product)
        log(f"[PROMPT] {prompt[:80]}...")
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

🛒 쿠팡:  {links['coupang']}
🌐 아마존: {links['amazon']}
🔍 네이버: {links['naver']}

#shorts #추천 #꿀템"""

        try:
            from shorts.youtube_uploader import upload_video
            vid = upload_video(file_path=out, title=title, description=desc, privacy=Config.YOUTUBE_PRIVACY)
            url = f"https://youtube.com/shorts/{vid}"
            log(f"\n[DONE] ��� {url}")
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
