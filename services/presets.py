# services/presets.py
import os, json, random, datetime, re

TECH_BENCH_PRESETS = [
    [
        {"name":"GPT-4o","cpu":"EPYC","gpu":"A100","latency_ms":80,"cost":"$0.01/tok","notes":"OpenAI API"},
        {"name":"Claude 3 Sonnet","cpu":"EPYC","gpu":"H100","latency_ms":70,"cost":"$0.008/tok","notes":"Anthropic API"},
        {"name":"Llama 3 70B API","cpu":"EPYC","gpu":"H100","latency_ms":95,"cost":"$0.003/tok","notes":"Provider API"}
    ],
    [
        {"name":"Mistral Large","cpu":"EPYC","gpu":"A100","latency_ms":90,"cost":"$0.005/tok","notes":"Mistral API"},
        {"name":"Mixtral 8x7B","cpu":"EPYC","gpu":"A100","latency_ms":85,"cost":"$0.0015/tok","notes":"router"},
        {"name":"Local 13B","cpu":"TR","gpu":"RTX 4090","latency_ms":140,"cost":"$0.0003/tok","notes":"INT8"}
    ]
]
TECH_VOLUME_PRESETS = [8_000_000, 15_000_000, 25_000_000, 40_000_000]
CRYPTO_COIN_PRESETS = ["bitcoin", "ethereum", "solana", "ripple", "dogecoin"]
CRYPTO_PROTOCOL_PRESETS = ["uniswap", "aave", "curve-dao", "lido", "makerdao"]

def _seed():
    mode = (os.environ.get("DIVERSITY_SEED_MODE") or "day").lower()
    if mode == "run":
        val = int(os.environ.get("GITHUB_RUN_NUMBER") or 0)
    else:
        today = datetime.datetime.utcnow().strftime("%Y%m%d")
        val = int(today)
    random.seed(val)
    return val

def _choose(seq, mode="rotate"):
    if not seq: return None
    _seed()
    mode = (mode or "rotate").lower()
    if mode == "fixed":
        return seq[0]
    if mode == "random":
        import random as _r
        return _r.choice(seq)
    idx_base = _seed()
    return seq[idx_base % len(seq)]

def _parse_int_range(s: str):
    m = re.match(r"^\s*([\d_]+)\s*-\s*([\d_]+)\s*$", s or "")
    if not m: return None
    lo = int(m.group(1).replace("_", ""))
    hi = int(m.group(2).replace("_", ""))
    if lo > hi: lo, hi = hi, lo
    return lo, hi

def get_benchmark_json():
    raw = os.environ.get("BENCHMARK_JSON_PRESETS")
    mode = os.environ.get("TECH_BENCH_PRESET_MODE") or "rotate"
    if raw and raw.strip():
        sets = [p for p in raw.split("|") if p.strip()]
        picked = _choose(sets, mode=mode)
        return picked
    raw_single = os.environ.get("BENCHMARK_JSON")
    if raw_single and raw_single.strip():
        return raw_single
    return json.dumps(_choose(TECH_BENCH_PRESETS, mode=mode), ensure_ascii=False)

def get_volume_tokens_per_day():
    r = os.environ.get("VOLUME_TOKENS_PER_DAY_RANGE")
    if r:
        lohi = _parse_int_range(r)
        if lohi:
            lo, hi = lohi
            import random as _r
            _seed()
            return str(_r.randint(lo, hi))
    raw_choices = os.environ.get("VOLUME_TOKENS_PER_DAY_CHOICES")
    if raw_choices:
        items = [int(x.strip().replace("_","")) for x in raw_choices.split(",") if x.strip()]
        val = _choose(items, mode="rotate")
        return str(val)
    raw = os.environ.get("VOLUME_TOKENS_PER_DAY")
    if raw and raw.strip().isdigit():
        return raw
    return str(_choose(TECH_VOLUME_PRESETS, mode="rotate"))

def get_cost_days():
    raw_choices = os.environ.get("COST_DAYS_CHOICES")
    if raw_choices:
        items = [int(x.strip()) for x in raw_choices.split(",") if x.strip().isdigit()]
        return str(_choose(items, mode="rotate"))
    raw = os.environ.get("COST_DAYS")
    if raw and raw.strip().isdigit():
        return raw
    return "30"

def _split_csv(name: str, defaults: list[str]):
    raw = os.environ.get(name)
    if raw and raw.strip():
        items = [x.strip() for x in raw.split(",") if x.strip()]
        return items
    return defaults

def get_crypto_coin_id():
    mode = os.environ.get("CRYPTO_SELECT_MODE") or "rotate"
    choices = _split_csv("CRYPTO_COIN_IDS", CRYPTO_COIN_PRESETS)
    return _choose(choices, mode=mode)

def get_crypto_protocol_slug():
    mode = os.environ.get("CRYPTO_SELECT_MODE") or "rotate"
    choices = _split_csv("CRYPTO_PROTOCOL_SLUGS", CRYPTO_PROTOCOL_PRESETS)
    return _choose(choices, mode=mode)
