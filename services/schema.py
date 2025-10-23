import json, datetime
def article_ldjson(title, description, url, image_url, author_name="AutoPoster", section=None):
    data = {"@context":"https://schema.org","@type":"Article","headline": title,
      "description": (description[:300] if description else ""),
      "mainEntityOfPage": url,"image": image_url,
      "author":{"@type":"Person","name": author_name},
      "datePublished": datetime.datetime.utcnow().isoformat()+"Z",
      "articleSection": section or ""}
    return json.dumps(data, ensure_ascii=False)
def review_ldjson(title, description, url, image_url, item_name, rating_value=None):
    data = {"@context":"https://schema.org","@type":"Review","name": title,
      "reviewBody": (description[:800] if description else ""),
      "itemReviewed":{"@type":"CreativeWork","name": item_name},
      "url": url,"image": image_url}
    if rating_value is not None:
        data["reviewRating"]={"@type":"Rating","ratingValue": rating_value, "bestRating":"5","worstRating":"1"}
    return json.dumps(data, ensure_ascii=False)
