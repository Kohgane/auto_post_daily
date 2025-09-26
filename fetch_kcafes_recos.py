# fetch_kcafes_recos.py
import requests, json, time, random
from datetime import datetime

OUT = "kcafes_spots.json"
# 서울, 부산, 대구, 인천, 광주, 대전, 울산 중심 (bbox: minLon,minLat,maxLon,maxLat)
AREAS = {
    "seoul":   [126.76, 37.40, 127.18, 37.70],
    "busan":   [128.82, 35.05, 129.36, 35.33],
    "daegu":   [128.45, 35.74, 128.80, 36.00],
    "incheon": [126.40, 37.33, 126.80, 37.57],
    "gwangju": [126.80, 35.05, 127.10, 35.25],
    "daejeon": [127.30, 36.21, 127.52, 36.44],
    "ulsan":   [129.17, 35.47, 129.45, 35.67]
}

OVERPASS = "https://overpass-api.de/api/interpreter"

QUERY_TEMPLATE = """
[out:json][timeout:25];
(
  node["amenity"="cafe"]({s},{w},{n},{e});
  way["amenity"="cafe"]({s},{w},{n},{e});
  relation["amenity"="cafe"]({s},{w},{n},{e});
);
out center 100;
"""

def query_area(bbox):
    s, w, n, e = bbox[1], bbox[0], bbox[3], bbox[2]
    q = QUERY_TEMPLATE.format(s=s, w=w, n=n, e=e)
    r = requests.post(OVERPASS, data={"data": q}, timeout=40)
    r.raise_for_status()
    return r.json()

def pick_large_cafes(elements, city_name):
    """좌석(seats), 층수(levels), building:levels, 면적(tags) 등 힌트로 '대형 추정' 정렬"""
    out=[]
    for el in (elements or []):
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name: continue
        seats = int(tags.get("seats", "0")) if tags.get("seats","").isdigit() else 0
        levels = int(tags.get("levels", "0")) if tags.get("levels","").isdigit() else 0
        blevels = int(tags.get("building:levels", "0")) if tags.get("building:levels","").isdigit() else 0
        capacity = int(tags.get("capacity:persons","0")) if tags.get("capacity:persons","").isdigit() else 0

        score = seats*2 + max(levels, blevels)*20 + capacity*2
        # 브랜드 네임(스타벅스 리저브, 앤트러사이트 등)은 이름 길이/태그로 가중치 약간
        if any(k in name.lower() for k in ["reserve","anthracite","blue bottle","twosome","mega coffee","compose","paik","hollys","ediya"]):
            score += 15

        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if not (lat and lon): continue

        out.append({
            "city": city_name,
            "name": name,
            "lat": lat, "lon": lon,
            "score": score,
            "tags": {k:v for k,v in tags.items() if k in ["seats","levels","building:levels","capacity:persons","brand"]}
        })
    # 상위 후보만
    out.sort(key=lambda x: x["score"], reverse=True)
    return out[:30]

def to_cards(cafes):
    # 출력 표준화 + 간단 설명
    cards=[]
    for c in cafes:
        vibe = "천장 높고 좌석 넉넉" if (c["score"]>30) else "좌석 넉넉/단체도 OK"
        maps = f"https://www.openstreetmap.org/?mlat={c['lat']}&mlon={c['lon']}#map=18/{c['lat']}/{c['lon']}"
        cards.append({
            "city": c["city"],
            "name": c["name"],
            "vibe": vibe,
            "map_url": maps,
            "lat": c["lat"], "lon": c["lon"]
        })
    return cards

def main():
    all_cards=[]
    for city, bbox in AREAS.items():
        try:
            data = query_area(bbox)
            els = data.get("elements") or []
            picks = pick_large_cafes(els, city)
            all_cards.extend(to_cards(picks))
            time.sleep(1.0)  # API courtesy
        except Exception:
            continue

    # 도시별 상위 5개만
    by_city={}
    for c in all_cards:
        by_city.setdefault(c["city"], []).append(c)
    for k in by_city:
        by_city[k] = by_city[k][:5]

    out = {
        "updated": datetime.utcnow().isoformat()+"Z",
        "cafes": by_city
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("[OK]", OUT)

if __name__ == "__main__":
    main()
