# services/presets.py
import os, json, random

TECH_BENCH_PRESETS = [
    [
        {"name":"GPT-4o","cpu":"EPYC","gpu":"A100","latency_ms":80,"cost":"$0.01/tok","notes":"OpenAI API"},
        {"name":"Claude 3 Sonnet","cpu":"EPYC","gpu":"H100","latency_ms":70,"cost":"$0.008/tok","notes":"Anthropic API"},
        {"name":"Llama 3 70B API","cpu":"EPYC","gpu":"H100","latency_ms":95,"cost":"$0.003/tok","notes":"Provider API"},
        {"name":"Llama 3 70B Local","cpu":"TR","gpu":"RTX 4090","latency_ms":160,"cost":"$0.0005/tok","notes":"gguf INT8"}
    ],
    [
        {"name":"Mistral Large","cpu":"EPYC","gpu":"A100","latency_ms":90,"cost":"$0.005/tok","notes":"Mistral API"},
        {"name":"Mixtral 8x7B","cpu":"EPYC","gpu":"A100","latency_ms":85,"cost":"$0.0015/tok","notes":"router"},
        {"name":"Local 13B","cpu":"TR","gpu":"RTX 4090","latency_ms":140,"cost":"$0.0003/tok","notes":"INT8"}
    ]
]

TECH_VOLUME_PRESETS = [8000000, 15000000, 25000000, 40000000]

CRYPTO_COIN_PRESETS = ["bitcoin", "ethereum", "solana", "ripple", "dogecoin"]
CRYPTO_PROTOCOL_PRESETS = ["uniswap", "aave", "curve-dao", "lido", "makerdao"]

def get_benchmark_json():
    raw = os.environ.get("BENCHMARK_JSON")
    if raw and raw.strip():
        return raw
    return json.dumps(random.choice(TECH_BENCH_PRESETS), ensure_ascii=False)

def get_volume_tokens_per_day():
    raw = os.environ.get("VOLUME_TOKENS_PER_DAY")
    if raw and raw.isdigit():
        return raw
    return str(random.choice(TECH_VOLUME_PRESETS))

def get_cost_days():
    raw = os.environ.get("COST_DAYS")
    if raw and raw.isdigit():
        return raw
    return "30"

def get_crypto_coin_id():
    raw = os.environ.get("CRYPTO_COIN_ID")
    if raw and raw.strip():
        return raw
    return random.choice(CRYPTO_COIN_PRESETS)

def get_crypto_protocol_slug():
    raw = os.environ.get("CRYPTO_PROTOCOL_SLUG")
    if raw and raw.strip():
        return raw
    return random.choice(CRYPTO_PROTOCOL_PRESETS)
