# -*- coding: utf-8 -*-

BASE_SOURCES = {
  "photo": [
    "https://petapixel.com/feed/",
    "https://www.dpreview.com/feed/",
    "https://fstoppers.com/feed",
    "https://www.thephoblographer.com/feed/",
    "https://www.slrlounge.com/feed/",
    # KR/JP 실전 위주
    "https://www.slrclub.com/rss/bbs_main.xml",
    "https://dcimg1.dcinside.com/board/main_gallery_rss.php",   # DC 사진 갤 (일반 기사/후기 혼재)
  ],
  "fashion": [
    "https://www.highsnobiety.com/rss",
    "https://www.gq.com/feed/style/latest/rss",
    "https://www.heddels.com/feed/",
    "https://www.permanentstyle.com/feed",
    # KR
    "https://musinsaapp.page.link/rss",           # 무신사 매거진 RSS 대체(가끔 변동)
    "https://magazine.musinsa.com/feed",          # 매거진 RSS
    "https://brunch.co.kr/rss/keyword/%ED%8C%A8%EC%85%98",  # 브런치(패션 태그)
  ],
  "kbeauty": [
    "https://theklog.co/feed/",
    "https://sokoglam.com/blogs/news.atom",
    "https://incidecoder.com/blog.rss",
    "https://www.beautypedia.com/feed/",
    # KR
    "https://beautynews.kr/rss",                   # 뷰티뉴스 (국내)
    "https://brunch.co.kr/rss/keyword/%EB%B7%B0%ED%8B%B0",   # 브런치(뷰티 태그)
  ],
  "travel": [
    "https://www.nomadicmatt.com/feed/",
    "https://thepointsguy.com/feed/",
    "https://www.lonelyplanet.com/news/rss.xml",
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
  "books": ["https://www.goodreads.com/blog.atom"],
  "music": [
    "https://pitchfork.com/feed/",
    "https://www.rollingstone.com/music/music-news/feed/",
  ],
  "healthcare": [
    "https://www.healthcareitnews.com/rss.xml",
    "https://www.modernhealthcare.com/rss",
    "https://www.mobihealthnews.com/rss.xml",
    "https://www.aha.org/news/rss",
  ],
  "health": [
    "https://www.healthline.com/rss",
    "https://www.medicalnewstoday.com/rss/news.xml",
  ],
}

QUERY_BANK = {
  "photo":   ["composition","lens","street","portrait","workflow","프리셋","구도","거리감","리뷰"],
  "fashion": ["capsule","denim","materials","lookbook","outfit","니트","가죽","코트","리뷰"],
  "kbeauty": ["review","ingredients","toner","ampoule","acid","성분","보습","트러블","리뷰"],
  "travel":  ["packing list","budget","hidden","local","맛집","카페","환승"],
  "tech":    ["guide","how to","benchmark","hands-on","architecture"],
  "crypto":  ["on-chain","defi","staking","wallet","layer2","security"],
  "books":   ["reading list","summary","takeaways","서평"],
  "music":   ["review","list","guide","playlist","신보"],
  "healthcare": ["digital health","telemedicine","AI diagnosis","wearable devices","preventive care","AHA trends","환자 중심","예방의학"],
  "health": ["wellness","fitness","nutrition","mental health","workout","건강관리","운동","영양"],
}