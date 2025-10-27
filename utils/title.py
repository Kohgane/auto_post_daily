# auto_post_daily/utils/title.py
import random, datetime

TONES = {
    "travel": [
        "Field Notes", "Playbook", "What Matters Now", "Local-Pro Tips",
        "Weekender", "Itinerary Cheats", "Packing & Picks"
    ],
    "tech": [
        "Deep Dive", "Playbook", "Performance Notes", "Ship It", "Pitfalls & Fixes"
    ],
    "crypto": [
        "On-Chain Signals", "What Matters Now", "Playbook", "Risk & Setup"
    ],
    "photo": [
        "Framing Notes", "Light & Distance", "Gear vs. Eye", "Field Practice"
    ],
    "fashion": [
        "Capsule Playbook", "Fit & Fabric", "Seasonal Notes"
    ],
    "kbeauty": [
        "Routine & Actives", "Skin Notes", "Layering Playbook"
    ],
    "books": [
        "Apply It Today", "Reader’s Notes", "Chapter to Action"
    ],
    "music": [
        "Texture & Rhythm", "Listening Notes"
    ],
    "movie": [
        "Frame & Rhythm", "Viewing Notes"
    ],
}

def random_title(category: str) -> str:
    c = (category or "Guide").lower()
    pool = TONES.get(c) or ["What Matters Now", "Playbook", "Deep Dive"]
    tone = random.choice(pool)
    today = datetime.date.today()
    # 톤·주제 랜덤 조합 (난잡하지 않게 2~3개 요소만)
    base = {
        "travel": f"Travel — {tone}",
        "tech": f"Tech — {tone}",
        "crypto": f"Crypto — {tone}",
        "photo": f"Photo — {tone}",
        "fashion": f"Fashion — {tone}",
        "kbeauty": f"K-Beauty — {tone}",
        "books": f"Books — {tone}",
        "music": f"Music — {tone}",
        "movie": f"Movie — {tone}",
    }.get(c, f"{c.capitalize()} — {tone}")
    # 날짜 꼬리표는 너무 길면 제외
    return base