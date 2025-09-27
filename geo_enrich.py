# geo_enrich.py
# -*- coding: utf-8 -*-
import os, json, time, sys, urllib.parse, requests

def _safe_load_json(path: str):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        txt = open(path, "r", encoding="utf-8").read()
        lines = txt.splitlines()
        i = max(e.lineno - 3, 0)
        j = min(e.lineno + 2, len(lines))
        context = "\n".join(f"{k+1:>4}: {lines[k]}" for k in range(i, j))
        pointer = " " * (e.colno + 5) + "^"
        print(f"[JSON ERROR] {path}:{e.lineno}:{e.colno} — {e.msg}\n{context}\n{pointer}", file=sys.stderr)
        raise
        
def _load_list_of_objects(path: str) -> list[dict]:
    """JSON을 읽어 반드시 'list[dict]'로 정규화한다. 잘못된 요소는 스킵하고 경고 출력."""
    raw = _safe_load_json(path)

    # ① 최상위가 dict면 리스트로 감싸기
    if isinstance(raw, dict):
        data = [raw]
    # ② 최상위가 문자열(실수로 통으로 문자열 저장/NDJSON)인 경우 시도 파싱
    elif isinstance(raw, str):
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        objs = []
        for ln, line in enumerate(lines, 1):
            try:
                obj = json.loads(line)
                objs.append(obj)
            except Exception:
                print(f"[WARN] {path}: line {ln} is not valid JSON object → skip", file=sys.stderr)
        data = objs
    # ③ 정상 리스트
    elif isinstance(raw, list):
        data = raw
    else:
        raise TypeError(f"{path}: expected list/dict/str, got {type(raw).__name__}")

    # 요소 정규화: 문자열인 요소는 json.loads 재시도, dict만 남김
    out: list[dict] = []
    for idx, item in enumerate(data):
        if isinstance(item, dict):
            out.append(item); continue
        if isinstance(item, str):
            try:
                parsed = json.loads(item)
                if isinstance(parsed, dict):
                    out.append(parsed); continue
            except Exception:
                pass
        print(f"[WARN] {path}[{idx}]: skip non-object element ({type(item).__name__})", file=sys.stderr)

    return out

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
    # data = json.load(open(path, "r", encoding="utf-8"))
    changed = False
    data = _load_list_of_objects(path)
    for idx, item in enumerate(data):
    # 여기서부터는 item이 dict라고 보장됨
    # for item in data:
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
    # data = json.load(open(path, "r", encoding="utf-8"))
    changed = False
    data = _load_list_of_objects(path)
    for idx, item in enumerate(data):
    # 여기서부터는 item이 dict라고 보장됨
    # for item in data:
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