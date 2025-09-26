# -*- coding: utf-8 -*-
"""
fetch_kcafes_recos.py
- 월별 국가 테마 기반 카페 추천
- 대형 체인 + 로컬 스페셜티 섞어서 추출
"""

import requests, json, time
from datetime import datetime
import random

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
    out center 100;
    """
    try:
        r = requests.post(overpass, data={"data": q}, timeout=40)
        r.raise_for_status()
        return r.json().get("elements", [])
    except Exception as e:
        print("[ERR] query_cafes:", e)
        return []

def pick_mixed_cafes(elements, city_name, max_out=10):
    """대형 체인 + 로컬 스페셜티 섞어서 추천"""
    brand_keywords = ["reserve","anthracite","blue bottle","starbucks","hollys","paik","twosome","ediya","compose","mega coffee"]
    big, local = [], []

    for el in elements:
        tags = el.get("tags") or {}
        name = tags.get("name")
        if not name: continue

        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if not (lat and lon): continue

        is_brand = any(k in name.lower() for k in brand_keywords)
        seats = int(tags.get("seats","0")) if tags.get("seats","").isdigit() else 0
        levels = int(tags.get("levels","0")) if tags.get("levels","").isdigit() else 0
        capacity = int(tags.get("capacity:persons","0")) if tags.get("capacity:persons","").isdigit() else 0
        score = seats + levels*10 + capacity

        cafe_info = {
            "city": city_name,
            "name": name,
            "lat": lat,
            "lon": lon,
            "vibe": "브랜드 대형 카페" if is_brand else "로컬 스페셜티",
            "map_url": f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}"
        }

        if is_brand or score >= 20:
            big.append(cafe_info)
        else:
            local.append(cafe_info)

    # big과 local에서 섞어서 추출
    random.shuffle(big)
    random.shuffle(local)
    combined = (big[: max_out//2]) + (local[: max_out//2])
    random.shuffle(combined)
    return combined

def main():
    country = pick_country_of_month()
    cities = fetch_cities_for_country(country, limit=5)

    recos=[]
    for c in cities:
        els = query_cafes(c["lat"], c["lon"], rad_km=5)
        picks = pick_mixed_cafes(els, c["city"], max_out=10)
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
