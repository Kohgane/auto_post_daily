# services/costing.py
from .benchmarks import parse_benchmarks
def _fmt_money(x: float) -> str:
    try: return f"${x:,.2f}"
    except Exception: return "$0.00"
def monthly_cost_table(bench_json, tokens_per_day: int, days: int):
    try: tokens_per_day = int(tokens_per_day)
    except Exception: tokens_per_day = 0
    try: days = int(days)
    except Exception: days = 30
    items = parse_benchmarks(bench_json)
    rows = []
    for it in items:
        cpt = float(it.get("cost_per_token") or 0.0)
        monthly = cpt * tokens_per_day * days
        rows.append([
            it.get("name","model"),
            it.get("gpu",""),
            it.get("latency_ms",0),
            it.get("cost_raw",""),
            f"{tokens_per_day:,}",
            f"{days}",
            _fmt_money(monthly)
        ])
    return rows
