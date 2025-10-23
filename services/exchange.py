import os
def usdkrw_rate()->float:
    try:
        return float(os.environ.get("EXCHANGE_USDKRW","1400"))
    except Exception:
        return 1400.0
def to_usd(krw:int|float)->float:
    r = usdkrw_rate()
    return round(float(krw)/r, 2)
