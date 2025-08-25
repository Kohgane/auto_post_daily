# -*- coding: utf-8 -*-
from coffee_crawler import load_sources, fetch_articles
from content_builder import build_markdown, save_markdown

def main():
    conf = load_sources("coffee_sources.yaml")
    items = fetch_articles(conf)
    if not items:
        print("No coffee articles fetched.")
        return
    created = []
    for art in items[:2]:
        _, md = build_markdown(art, category="coffee")
        p = save_markdown(md, base_dir="posts/coffee")
        created.append(p)
        print("CREATED:", p)
    if created:
        print("Generated posts:", len(created))

if __name__ == "__main__":
    main()
