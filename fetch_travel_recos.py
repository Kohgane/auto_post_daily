# -*- coding: utf-8 -*-
"""
fetch_travel_recos.py
- 전 세계 여행지 자동 추천
- 매달 다른 국가를 선택해서 주요 도시를 추천 JSON으로 저장
- GitHub Actions에서 매일 실행 -> travel_spots.json 자동 갱신
"""

import requests, json, random, time
from datetime import datetime

OUT = "travel_spots.json"

# 전 세계 주요 국가 풀 (원하면 계속 확장 가능)
COUNTRIES = [
    "Italy","France","Spain","Germany","United Kingdom","Turkey",
    "United States","Canada","Mexico","Brazil","Argentina",
    "Japan","South Korea","Thailand","Vietnam","Singapore",
    "Australia","New Zealand","Egypt","South Africa",
    "Morocco","Kenya","UAE","India"
]

def pick_country_of_month():
    """년+월 기반으로 이번 달 국가 선택"""
    now = datetime.utcnow()
    idx = (now.year * 12 + now.month) % len(COUNTRIES)
    return COUNTRIES[idx]

def wikivoyage_intro(city):
    """Wikivoyage에서 도시 소개/썸네일 추출"""
    url = "https://en.wikivoyage.org/w/api.php"
    params = {
        "action": "query", "format": "json",
        "prop": "extracts|pageimages",
        "exintro": True, "explaintext": True,
        "piprop": "thumbnail", "pithumbsize": 800,
        "titles": city
    }
    try:
        r = requests.get(url, params=params, timeout=20)
        data = r.json()
        pages = (data.get("query") or {}).get("pages") or {}
        for _, v in pages.items():
            if v.get("extract"):
                return {
                    "intro": v["extract"].strip(),
                    "image": (v.get("thumbnail") or {}).get("source")
                }
    except Exception:
        pass
    return {}

def fetch_cities_for_country(country):
    """Wikidata SPARQL로 국가 내 주요 도시 추출"""
    url = "https://query.wikidata.org/sparql"

    # SPARQL 쿼리를 f-string이 아니라 format으로 안전하게 주입
    query = """
    SELECT ?city ?cityLabel WHERE {
      ?city wdt:P31/wdt:P279* wd:Q515; wdt:P17 ?c.
      ?c rdfs:label "%s"@en.
      OPTIONAL { ?city wdt:P625 ?coord. }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
    } LIMIT 10
    """ % country

    try:
        r = requests.get(
            url,
            params={"query": query, "format": "json"},
            headers={"User-Agent": "travelbot/1.0"},
            timeout=30
        )
        r.raise_for_status()
        js = r.json()
        return [b["cityLabel"]["value"] for b in js["results"]["bindings"]]
    except Exception as e:
        print("[ERR] fetch_cities_for_country:", e)
        
        return []
        
def enrich_city(city):
    """도시 정보 보강"""
    base_tips = {
        "Rome": ("Colosseum, Vatican City, Trevi Fountain",
                 "Fiumicino Airport + metro",
                 "Spring/Fall ideal"),
        "Paris": ("Eiffel Tower, Louvre, Seine",
                  "Charles de Gaulle + Metro/RER",
                  "Apr-Jun, Sep-Oct best"),
    }
    intro = wikivoyage_intro(city)
    tips = base_tips.get(city, ("대표 명소 2~3개", "대중교통 편리", "봄·가을 쾌적"))
    return {
        "city": city,
        "intro": intro.get("intro", ""),
        "image": intro.get("image"),
        "highlights": tips[0],
        "transport": tips[1],
        "season": tips[2]
    }

def main():
    country = pick_country_of_month()
    cities = fetch_cities_for_country(country)
    spots = []
    for city in cities:
        try:
            spots.append(enrich_city(city))
            time.sleep(0.5)  # API courtesy
        except Exception:
            continue

    if spots:
        out = {
            "updated": datetime.utcnow().isoformat() + "Z",
            "country": country,
            "spots": spots
        }
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print("[OK]", OUT, "with", len(spots), "cities for", country)
    else:
        print("[WARN] no data for", country)

if __name__ == "__main__":
    main()
