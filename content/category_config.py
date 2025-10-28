# -*- coding: utf-8 -*-

BASE_SOURCES = {
  "photo": [
    "https://petapixel.com/feed/",
    "https://www.dpreview.com/feed/",
    "https://fstoppers.com/feed",
    "https://www.thephoblographer.com/feed/",
  ],
  "travel": [
    "https://www.nomadicmatt.com/feed/",
    "https://thepointsguy.com/feed/",
    "https://www.lonelyplanet.com/news/rss.xml",
  ],
  "kbeauty": [
    "https://theklog.co/feed/", "https://sokoglam.com/blogs/news.atom",
  ],
  "fashion": [
    "https://www.highsnobiety.com/rss", "https://www.gq.com/feed/style/latest/rss",
  ],
  "tech": [
    "https://techcrunch.com/feed/", "https://www.theverge.com/rss/index.xml",
  ],
  "crypto": [
    "https://messari.io/rss", "https://www.coindesk.com/arc/outboundfeeds/rss/",
  ],
  "books": [
    "https://www.goodreads.com/blog.atom",
  ],
  "music": [
    "https://pitchfork.com/feed/", "https://www.rollingstone.com/music/music-news/feed/",
  ],
}

QUERY_BANK = {
  "photo": ["composition", "lens choice", "street", "portrait", "color", "workflow", "프리셋", "색감", "구도", "거리감"],
  "travel": ["packing list", "budget", "cheap route", "hidden", "local", "환승", "맛집", "카페"],
  "kbeauty": ["toner", "essence", "ampoule", "cleanser", "리뷰", "보습", "트러블"],
  "fashion": ["capsule", "lookbook", "materials", "denim", "니트", "코트"],
  "tech": ["guide", "how to", "architecture", "benchmark", "hands-on"],
  "crypto": ["on-chain", "defi", "wallet", "security", "staking", "layer2"],
  "books": ["reading list", "summary", "takeaways"],
  "music": ["review", "list", "guide", "playlist"],
}