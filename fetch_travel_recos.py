# fetch_travel_recos.py
import requests, json, random, time
from datetime import datetime

OUT = "travel_spots.json"
CITIES = [
    # 한국 + 인기 인근 도시 샘플 (원하면 더 추가)
    "Seoul", "Busan", "Jeju", "Incheon", "Daegu", "Gyeongju",
    "Tokyo", "Kyoto", "Osaka", "Fukuoka",
    "Taipei", "Bangkok", "Singapore", "Hong Kong"
]

def wikivoyage_intro(city):
    """Wikivoyage: 도시 소개/하이라이트 (키 불필요, 공개 API)"""
    S = requests.Session()
    url = "https://en.wikivoyage.org/w/api.php"
    params = {
        "action": "query",
        "format": "json",
        "prop": "extracts|pageimages",
        "exintro": True,
        "explaintext": True,
        "piprop": "thumbnail",
        "pithumbsize": 800,
        "titles": city
    }
    r = S.get(url, params=params, timeout=20)
    r.raise_for_status()
    data = r.json()
    pages = (data.get("query") or {}).get("pages") or {}
    for _, v in pages.items():
        if v.get("extract"):
            thumbs = v.get("thumbnail") or {}
            return {
                "city": city,
                "intro": v.get("extract","").strip(),
                "thumb": thumbs.get("source")
            }
    return None

def wikidata_best_time(city):
    """Wikidata에서 '최적 방문 시기' 힌트를 간단 추정 (없어도 패스)"""
    # 실제 프로덕션에선 SPARQL로 기후/강수량을 끌어 평균 월을 추천하는 형태로 확장 가능.
    # 여기선 간단히 계절 추천 프롬프트만 구성.
    tips = {
        "Seoul":"봄(4~5월)·가을(9~10월) 맑고 선선",
        "Busan":"봄·가을, 여름은 해수욕",
        "Jeju":"봄 유채꽃, 가을 억새",
        "Kyoto":"봄 벚꽃/가을 단풍",
        "Tokyo":"봄·가을 쾌적",
        "Osaka":"봄/가을 쇼핑+먹거리",
        "Bangkok":"11~2월 건기",
    }
    return tips.get(city, "봄·가을이 대체로 쾌적")

def transport_tip(city):
    base = {
        "Seoul":"김포/인천공항 → 공항철도/버스, 지하철 촘촘",
        "Busan":"KTX 부산역, 지하철 1·2호선 축",
        "Jeju":"렌터카/버스, 해안도로 드라이브",
        "Tokyo":"JR/메트로 촘촘, 교통카드(Suica/PASMO)",
        "Kyoto":"JR/버스, 자전거도 좋음",
        "Osaka":"JR/메트로, 간사이패스 검토",
        "Bangkok":"BTS/MRT + 그랩",
    }
    return base.get(city, "도심 이동은 대중교통+도보 추천")

def main():
    spots=[]
    pick = random.sample(CITIES, k=min(8, len(CITIES)))
    for city in pick:
        try:
            info = wikivoyage_intro(city)
            if not info: continue
            spots.append({
                "city": info["city"],
                "intro": info["intro"][:600], # 길이 제한
                "image": info.get("thumb"),
                "highlights": "핵심 동선 압축 + 시그니처 스팟 2~3곳",
                "transport": transport_tip(info["city"]),
                "season": wikidata_best_time(info["city"]),
                "source": "Wikivoyage"
            })
            time.sleep(0.3)
        except Exception:
            continue
    if spots:
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump({"updated": datetime.utcnow().isoformat()+"Z", "spots": spots}, f, ensure_ascii=False, indent=2)
        print("[OK]", OUT)
    else:
        print("[WARN] no spots")

if __name__ == "__main__":
    main()
