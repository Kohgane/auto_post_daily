# services/benchmarks.py
import json, re
def _parse_cost_str(s: str) -> float:
    if s is None: return 0.0
    s = str(s).strip().lower()
    try: return float(s)
    except Exception: pass
    m = re.search(r"([0-9]*\.?[0-9]+(?:e-?\d+)?)", s)
    if not m: return 0.0
    try: return float(m.group(1))
    except Exception: return 0.0
def parse_benchmarks(bench_json) -> list[dict]:
    if bench_json is None: return []
    if isinstance(bench_json, (list, tuple)): items = list(bench_json)
    else:
        try: items = json.loads(bench_json)
        except Exception: items = []
    out = []
    for it in items:
        if not isinstance(it, dict): continue
        name = it.get("name") or it.get("model") or "model"
        gpu = it.get("gpu") or it.get("accelerator") or ""
        lat = it.get("latency_ms") or it.get("latency") or 0
        try: lat = int(lat)
        except Exception:
            try: lat = int(float(str(lat)))
            except Exception: lat = 0
        cost_raw = it.get("cost") or it.get("price") or ""
        cpt = _parse_cost_str(cost_raw)
        out.append({"name": str(name), "gpu": str(gpu), "latency_ms": lat, "cost_raw": str(cost_raw), "cost_per_token": float(cpt)})
    return out
