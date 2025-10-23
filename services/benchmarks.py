import json

def parse_benchmarks(json_text:str|None)->list[dict]:
    """Parse a JSON array of bench rows:
    [{"name":"Model A","cpu":"","gpu":"A100","latency_ms":100,"cost":"$","notes":""}, ...]
    """
    if not json_text: return []
    try:
        data = json.loads(json_text)
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
    except Exception:
        pass
    return []
