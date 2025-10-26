# utils/category.py
import os
from datetime import datetime

ROT_DEFAULT = "music,tech,crypto,travel,photo,fashion,kbeauty,books"

def resolve_category(cat: str) -> str:
    cat = (cat or "").strip().lower()
    if cat and cat != "auto":
        return cat
    rot = os.environ.get("CATEGORY_ROTATION", ROT_DEFAULT)
    arr = [x.strip().lower() for x in rot.split(",") if x.strip()]
    if not arr:
        arr = [x.strip() for x in ROT_DEFAULT.split(",")]
    idx = int(datetime.utcnow().strftime("%Y%m%d")) % len(arr)
    return arr[idx]
