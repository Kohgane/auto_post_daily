# geo_enrich.py
# -*- coding: utf-8 -*-
import os, json, time, sys, urllib.parse, requests

HEADERS = {"User-Agent": "AutoPostGeocoder/1.0 (+https://example.com)"}

GOOGLE_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()

def geocode_google(query: str) -> tuple[float|None, float|None]:
    if not GOOGLE_KEY:
        return None, None
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    try:
        r = requests.get(url, params={"address": query, "key": GOOGLE_KEY}, headers=HEADERS, timeout=12)
        r.raise_for_status()
        js = r.json()
        if js.get("results"):
            loc = js["results"][0]["geometry"]["location"]
            return loc.get("lat"), loc.get("lng")
    except Exception:
        return None, None
    return None, None

def geocode_nominatim(query: str) -> tuple[float|None, float|None]:
    url = "https://nominatim.openstreetmap.org/search"
    try:
        r = requests.get(url, params={"q": query, "format": "json", "limit": 1}, headers=HEADERS, timeout=12)
        r.raise_for_status()
        arr = r.json()
        if arr:
            return float(arr[0]["lat"]), float(arr[0]["lon"])
    except Exception:
        return None, None
    return None, None

def enrich_travel(path: str):
    data = json.load(open(path, "r", encoding="utf-8"))
    changed = False
    for item in data:
        if item.get("lat") is not None and item.get("lon") is not None:
            continue
        q = f'{item.get("city","")} {item.get("country","")}'.strip()
        lat, lon = geocode_google(q)
        if lat is None:
            time.sleep(1.2)  # Nominatim rate limit friendly
            lat, lon = geocode_nominatim(q)
        if lat is not None:
            item["lat"], item["lon"] = lat, lon
            changed = True
            print("[travel] OK:", q, "->", lat, lon)
        else:
            print("[travel] FAIL:", q)
        time.sleep(0.25)
    if changed:
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def enrich_kcafes(path: str):
    data = json.load(open(path, "r", encoding="utf-8"))
    changed = False
    for item in data:
        if item.get("lat") is not None and item.get("lon") is not None:
            continue
        parts = [item.get("name",""), item.get("address",""), item.get("city","")]
        q = " ".join([p for p in parts if p]).strip()
        lat, lon = geocode_google(q)
        if lat is None:
            time.sleep(1.2)
            lat, lon = geocode_nominatim(q)
        if lat is not None:
            item["lat"], item["lon"] = lat, lon
            changed = True
            print("[kcafe] OK:", q, "->", lat, lon)
        else:
            print("[kcafe] FAIL:", q)
        time.sleep(0.25)
    if changed:
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def main():
    # 기본 경로는 레포 루트 기준
    travel_json = os.getenv("TRAVEL_JSON_PATH", "travel_spots.json")
    kcafe_json  = os.getenv("KCAFE_JSON_PATH",  "kcafe_spots.json")

    if os.path.exists(travel_json):
        enrich_travel(travel_json)
    if os.path.exists(kcafe_json):
        enrich_kcafes(kcafe_json)

if __name__ == "__main__":
    main()