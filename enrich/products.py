# enrich/products.py
def summarize_product(name, site_points, my_take, your_take):
    # site_points: 크롤링한 장/단점 요약 리스트
    pros = [p for p in site_points if p.get("type") == "pro"]
    cons = [p for p in site_points if p.get("type") == "con"]
    conclusion = f"총평: {my_take}. 당신 의견: {your_take}."
    return {
        "title": name,
        "summary": "장점: " + ", ".join([p["text"] for p in pros]) + " / 단점: " + ", ".join([c["text"] for c in cons]) + " — " + conclusion
    }


def product_card(name, image, link, summary):
    return {"title": name, "image": image, "link": link, "summary": summary}
