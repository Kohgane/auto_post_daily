# -*- coding: utf-8 -*-
import os, datetime, base64, json
from jinja2 import Environment, FileSystemLoader
from utils.images import to_cloudinary
from utils.maps import embed_map
from bs4 import BeautifulSoup

# Google Cloud Translate (optional)
def translate_text(text, target="ko"):
    creds_b64 = os.getenv("GCP_CREDENTIALS_JSON_B64")
    if not creds_b64:
        return text
    try:
        from google.cloud import translate_v2 as translate
        creds = json.loads(base64.b64decode(creds_b64))
        client = translate.Client(credentials=creds)
        result = client.translate(text, target_language=target)
        return result["translatedText"]
    except Exception:
        return text

def make_sections_from_html(title, html, images, products=None, map_info=None):
    soup = BeautifulSoup(html, "lxml")
    sections = []
    idx = 1
    for node in soup.find_all(["h2","h3","p","blockquote","ul","ol"]):
        sid = f"sec-{idx}"
        sec = {
            "id": sid,
            "title": node.get_text(strip=True)[:40] or f"{title} - part {idx}",
            "paragraphs": [],
            "image": None,
            "products": products or [],
            "map_embed": embed_map(map_info["lat"], map_info["lon"], title) if map_info else ""
        }
        if node.name in ["h2","h3"]:
            sec["paragraphs"].append(node.get_text(strip=True))
        elif node.name == "blockquote":
            sec["paragraphs"].append("인용: " + node.get_text(strip=True))
        elif node.name in ["ul","ol"]:
            items = [li.get_text(strip=True) for li in node.find_all("li")]
            sec["paragraphs"].append("• " + " / ".join(items))
        else:
            sec["paragraphs"].append(node.get_text(strip=True))

        if images and idx-1 < len(images):
            sec["image"] = to_cloudinary(images[idx-1])
        sections.append(sec)
        idx += 1
    return sections

def render_post(context):
    env = Environment(loader=FileSystemLoader("templates"))
    tpl = env.get_template("post.html.j2")
    return tpl.render(**context)

def build_post(doc, category, adsense_client=None, adsense_slot=None, products=None, map_info=None):
    title = doc["title"]
    dek = doc.get("author") or doc.get("source_name")
    images = [to_cloudinary(u) for u in (doc.get("images") or [])]

    # 번역 추가
    text = doc["text"]
    if text and len(text) > 200 and not any("\u3131" <= ch <= "\u3163" or "\uAC00" <= ch <= "\uD7A3" for ch in text):
        text_ko = translate_text(text)
        text = text + "\n\n[번역]\n" + text_ko

    sections = make_sections_from_html(title, text, images, products, map_info)

    ctx = {
        "title": title,
        "dek": dek,
        "date": datetime.date.today().isoformat(),
        "category": category,
        "read_minutes": max(3, len(text)//800),
        "hero_url": images[0] if images else None,
        "sections": sections,
        "sources": [{"name": doc["source_name"], "url": doc["source_url"]}],
        "adsense": {"client": adsense_client or os.getenv("ADSENSE_CLIENT"),
                    "slot": adsense_slot or os.getenv("ADSENSE_SLOT")}
    }
    return {"html": render_post(ctx), "title": title, "hero_image_url": ctx["hero_url"]}
