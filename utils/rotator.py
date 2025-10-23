import os
from datetime import datetime, timezone, timedelta
def pick_rotating_category(default_list=None):
    cats=os.environ.get("ROTATE_CATEGORIES")
    if cats: items=[x.strip() for x in cats.split(",") if x.strip()]
    else: items=default_list or ["travel","kcafe","music","movie","books","tech","crypto"]
    if not items: return "travel"
    kst=timezone(timedelta(hours=9)); day=int(datetime.now(kst).strftime("%j"))
    return items[day % len(items)]
