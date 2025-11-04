# builder/post_builder.py
import os, datetime
from jinja2 import Environment, FileSystemLoader
from utils.images import to_cloudinary
from utils.maps import embed_map

def make_sections_from_text(title, text, images, products=None, map_info=None):
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    # 간단 분할: 4~6문단씩 끊기
    chunk = 5
    sections = []
    for i in range(0, len(paras), chunk):
        sid = f"sec-{i//chunk+1}"
        s = {
            "id": sid,
            "title": f"{title} - part {i//chunk+1}",
            "paragraphs": paras[i:i+chunk],
            "image": to_cloudinary(images[i//chunk]) if images and i//chunk < len(images) else None,
            "products": products if products else [],
            "map_embed": embed_map(map_info["lat"], map_info["lon"], title) if map_info else ""
        }
        sections.append(s)
    return sections

def render_post(context):
    env = Environment(loader=FileSystemLoader("templates"))
    tpl = env.get_template("post.html.j2")
    return tpl.render(**context)

def build_post(doc, category, adsense_client, adsense_slot, products=None, map_info=None):
    title = doc["title"]
    dek = doc.get("author") or doc.get("source_name")
    images = [to_cloudinary(u) for u in (doc.get("images") or [])]
    sections = make_sections_from_text(title, doc["text"], images, products, map_info)
    ctx = {
        "title": title,
        "dek": dek,
        "date": datetime.date.today().isoformat(),
        "category": category,
        "read_minutes": max(3, len(doc["text"])//800),
        "hero_url": images[0] if images else None,
        "sections": sections,
        "sources": [{"name": doc["source_name"], "url": doc["source_url"]}],
        "adsense": {"client": adsense_client, "slot": adsense_slot}
    }
    return render_post(ctx)
