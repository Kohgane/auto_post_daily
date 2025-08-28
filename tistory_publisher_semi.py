# -*- coding: utf-8 -*-
import os, re
from datetime import datetime

def build_tistory_pack(title: str, html: str) -> str:
    os.makedirs("tistory_out", exist_ok=True)
    safe = re.sub(r"[^\w\u3131-\u318E\uAC00-\uD7A3]+", "_", title or "untitled")
    fname = datetime.now().strftime("%Y%m%d_%H%M_") + safe + ".html"
    path = os.path.join("tistory_out", fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path

def publish_tistory(access_token=None, blog_name=None, title: str = "", content: str = "", **kwargs):
    # Semi mode: just emit a draft HTML pack. API mode is intentionally out of scope in this core.
    path = build_tistory_pack(title, content)
    print("Tistory semi pack created:", path)
    return {"tistory": {"status": "200", "pack_path": path}}
