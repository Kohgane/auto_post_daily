# -*- coding: utf-8 -*-
import os, re
import frontmatter
import markdown

_slug_rx = re.compile(r"[^a-z0-9\-]+")

def slugify(text: str) -> str:
    t = re.sub(r"\s+", "-", (text or "").strip().lower())
    t = _slug_rx.sub("-", t)
    return re.sub(r"-{2,}", "-", t).strip("-")

def load_post(path):
    fm = frontmatter.load(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".md", ".markdown"):
        html = markdown.markdown(fm.content, extensions=["extra", "meta"])
    else:
        html = fm.content
    meta = dict(fm.metadata or {})
    title = meta.get("title") or os.path.splitext(os.path.basename(path))[0]
    slug = meta.get("slug") or slugify(title)
    post_dir = os.path.dirname(path) or "."
    category = meta.get("category") or meta.get("categories") or ""
    if isinstance(category, list):
        category = category[0] if category else ""
    return meta, html, slug, title, post_dir, category

def find_img_srcs(html: str):
    # naive but robust enough for local <img> tags
    return re.findall(r'<img[^>]+src=[\"\']([^\\"\']+)[\"\']', html, flags=re.I)

def is_remote_url(u: str) -> bool:
    return bool(re.match(r"^(?:https?:)?//|data:", u or "", flags=re.I))

def replace_local_images_with_cloudinary(html: str, post_dir: str, upload_func, folder: str | None = None) -> str:
    if not html:
        return html
    srcs = find_img_srcs(html)
    if not srcs:
        return html
    out = html
    for src in srcs:
        if is_remote_url(src):
            continue
        local_path = src
        if not os.path.isabs(local_path):
            local_path = os.path.join(post_dir, local_path)
        if not os.path.exists(local_path):
            # try relative to cwd
            if os.path.exists(src):
                local_path = src
            else:
                continue
        try:
            url = upload_func(local_path, folder=folder)
            out = out.replace(src, url)
        except Exception:
            # keep original on failure
            continue
    return out

def insert_after_paragraph(html: str, block: str, after_n: int = 2) -> str:
    try:
        parts = re.split(r"(</p>)", html, flags=re.I)
        if len(parts) < 2:
            return block + html
        close_count, idx = 0, len(parts)
        for i, token in enumerate(parts):
            if token.lower() == "</p>":
                close_count += 1
                if close_count == max(1, int(after_n)):
                    idx = i + 1
                    break
        if close_count < max(1, int(after_n)):
            return html + block
        return "".join(parts[:idx] + [block] + parts[idx:])
    except Exception:
        return html + block
