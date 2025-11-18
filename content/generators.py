# Partial/important excerpts — ensure these blocks are merged into your existing content/generators.py
# 1) Expand product title keywords (add robotics/crypto terms)
PRODUCT_TITLE_KEYWORDS = (
    "phone", "iphone", "galaxy", "pixel", "samsung", "xiaomi", "oneplus",
    "tv", "headphone", "earbuds", "charger", "ssd", "nvme", "camera", "dslr",
    "mirrorless", "lens", "monitor", "webcam", "streamer", "set-top", "steam", "deck",
    # added product keywords
    "drone", "robot", "robotics", "ai", "gpu", "miner", "rig", "asic", "coin", "ledger", "hardware wallet",
    "vr", "headset", "controller", "speaker", "turntable", "camera", "dslr"
)

# 2) In build_cards: prefer item['buy_link'] discovered by crawler.extract_product_snippet
# Example logic (integrate into your existing build_cards):
"""
buy_link = it.get("buy_link") or it.get("affiliate_link") or it.get("affiliate")
if buy_link:
    final_url = buy_link
elif url and any(h in (url or "").lower() for h in PRODUCT_HINTS):
    final_url = url
else:
    if region == 'kr':
        final_url = construct_coupang_search_link(title)
    else:
        final_url = construct_amazon_search_link(title)
"""
# 3) Ensure when passing hero_image_url to wp_publish, the publisher will upload as featured_media.
# (deploy_all.py already sends hero_image_url to publishers.wordpress_rest.publish)
