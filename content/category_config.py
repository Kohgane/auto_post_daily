# -*- coding: utf-8 -*-

BASE_SOURCES = {
  "photo": [
    "https://petapixel.com/feed/",
    "https://www.dpreview.com/feed/",
    "https://fstoppers.com/feed",
    "https://www.thephoblographer.com/feed/",
    "https://www.slrlounge.com/feed/",
  ],
  "travel": [
    "https://www.nomadicmatt.com/feed/",
    "https://thepointsguy.com/feed/",
    "https://www.lonelyplanet.com/news/rss.xml",
  ],
  "kbeauty": [
    "https://theklog.co/feed/",
    "https://sokoglam.com/blogs/news.atom",
    "https://incidecoder.com/blog.rss",
    "https://www.beautypedia.com/feed/",
  ],
  "fashion": [
    "https://www.highsnobiety.com/rss",
    "https://www.gq.com/feed/style/latest/rss",
    "https://www.heddels.com/feed/",
    "https://www.permanentstyle.com/feed",
  ],
  "tech": [
    "https://techcrunch.com/feed/",
    "https://www.theverge.com/rss/index.xml",
    "https://arstechnica.com/feed/",
  ],
  "crypto": [
    "https://messari.io/rss",
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://defillama.com/news/rss",
  ],
  "books": [
    "https://www.goodreads.com/blog.atom",
  ],
  "music": [
    "https://pitchfork.com/feed/",
    "https://www.rollingstone.com/music/music-news/feed/",
  ],
}

QUERY_BANK = {
  "photo": ["composition", "lens", "street", "portrait", "color", "workflow", "리뷰", "프리셋", "구도", "거리감"],
  "travel": ["packing list", "budget", "hidden", "local", "환승", "맛집", "카페"],
  "kbeauty": ["review", "ingredients", "toner", "ampoule", "acids", "보습", "성분", "트러블", "리뷰"],
  "fashion": ["capsule", "denim", "lookbook", "materials", "outfit", "니트", "코트", "패턴"],
  "tech": ["guide", "how to", "benchmark", "hands-on", "architecture"],
  "crypto": ["on-chain", "defi", "staking", "wallet", "layer2", "security"],
  "books": ["reading list", "summary", "takeaways", "서평"],
  "music": ["review", "list", "guide", "playlist", "신보"],
}