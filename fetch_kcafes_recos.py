# -*- coding: utf-8 -*-
"""
fetch_kcafes_recos.py
- 월별 국가 테마 기반 카페 추천
- Wikidata로 도시 리스트 추출 -> OSM Overpass로 카페 데이터 가져옴
- 대형/브랜드 카페 우선 선별
- GitHub Actions에서 매일 실행 -> kcafes_spots.json 자동 갱신
"""

import requests, json, time, random
from datetime import datetime

OUT = "kcafes_spots.json"

COUNTRIES = [
    "Japan","France","United States","South Korea","Italy",
    "Germany","United Kingdom","Australia","Canada","Thailand"
]

def pick_country_of_month():
    now = datetime.utcnow()
    idx = (now.year * 12 + now.month) % len(COUNTRIES)
    return COUNTRIES[idx]

def fetch_cities_for_country(country, limit=5):
    """Wikidata SPARQL로 국가 주요 도시 뽑기"""
    url = "https://query.wikidata.org/sparql"
    query = """
    SELECT ?city ?cityLabel ?lat ?lon WHERE {
      ?city wdt:P31/wdt:P279* wd:Q515; wdt:P17 ?c.
      ?c rdfs:label "%s"@en.
      ?city wdt:P625 ?coord.
      BIND(geof:latitude(?coord) as ?lat)
      BIND(geof:longitude(?coord) as ?lon)
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
    } LIMIT %d
    """ % (country, limit)

    try:
        r = requests.get(url, params={"query": query, "format": "json"}, headers={"User-Agent":"cafebot/1.0"}, timeout=30)
        r.raise_for_status()
        js = r.json()
        out=[]
        for b in js["results"]["bindings"]:
            out.append({
                "city": b["cityLabel"]["value"],
                "lat": float(b["lat"]["value"]),
                "lon": float(b["lon"]["value"])
            })
        return out
    except Exception as e:
        print("[ERR] fetch_cities_for_country:", e)
        return []

def query_cafes(lat, lon, rad_km=5):
    """Overpass API로 특정 좌표 반경 카페 가져오기"""
    overpass = "https://overpass-api.de/api/interpreter"
    q = f"""
    [out:json][timeout:25];
    (
      node["amenity"="cafe"](around:{rad_km*1000},{lat},{lon});
      way["amenity"="cafe"](around:{rad_km*1000},{lat},{lon});
      relation["amenity"="cafe"](around:{rad_km*1000},{lat},{lon});
    );
    out center 50;
    """
    try:
        r = requests.post(overpass, data={"data": q}, timeout=40)
        r.raise_for_status()
        return r.json().get("elements", [])
    except Exception as e:
        print("[ERR] query_cafes:", e)
        return []

def pick_large_cafes(elements, city_name):
    """대형/브랜드 카페 선별"""
    out=[]
    for el in elements:
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name: continue
        # 단순 점수 매기기
        seats = int(tags.get("seats","0")) if tags.get("seats","").isdigit() else 0
        levels = int(tags.get("levels","0")) if tags.get("levels","").isdigit() else 0
        score = seats*2 + levels*10
        if any(k in name.lower() for k in ["reserve","anthracite","blue bottle","starbucks","hollys","paik","twosome"]):
            score += 20

        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if not (lat and lon): continue

        out.append({
            "city": city_name,
            "name": name,
            "lat": lat,
            "lon": lon,
            "vibe": "좌석 넉넉 / 스페셜티 느낌" if score>20 else "일반 카페",
            "map_url": f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}"
        })
    out.sort(key=lambda x: x["name"])  # 간단 정렬
    return out[:10]

def main():
    country = pick_country_of_month()
    cities = fetch_cities_for_country(country, limit=5)

    recos=[]
    for c in cities:
        els = query_cafes(c["lat"], c["lon"], rad_km=5)
        picks = pick_large_cafes(els, c["city"])
        recos.extend(picks)
        time.sleep(1)

    out = {
        "updated": datetime.utcnow().isoformat()+"Z",
        "country": country,
        "cafes": recos
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("[OK]", OUT, "with", len(recos), "cafes for", country)

if __name__ == "__main__":
    main()
