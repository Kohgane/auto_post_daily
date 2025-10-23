import os
from datetime import datetime, timezone, timedelta

def pick_rotating_category(default_list=None):
    tz = timezone(timedelta(hours=9))
    now = datetime.now(tz)
    if now.weekday() >= 5:  # 5,6 = Sat/Sun
        cats = os.environ.get("WEEKEND_CATEGORIES")
    else:
        cats = os.environ.get("WEEKDAY_CATEGORIES")
    if not cats:
        cats = os.environ.get("ROTATE_CATEGORIES")
    items = [x.strip() for x in (cats.split(",") if cats else []) if x.strip()] or (default_list or ["travel","kcafe","music","movie","books","tech","crypto"])
    day_index = int(now.strftime("%j"))
    return items[day_index % len(items)]
