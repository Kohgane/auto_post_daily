# -*- coding: utf-8 -*-
import datetime as dt
from urllib.parse import urlparse
import feedparser, trafilatura, yaml, re

def load_sources(path="coffee_sources.yaml"):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def within_days(published, days):
    try:
        if isinstance(published, str):
            return True
        t = dt.datetime(*published[:6])
        return (dt.datetime.utcnow() - t) < dt.timedelta(days=days)
    except:
        return True

def domain_allowed(url, allow_domains):
    if not allow_domains: return True
    try:
        host = urlparse(url).netloc.lower()
        return any(host.endswith(d) for d in allow_domains)
    except:
        return True

def fetch_articles(conf):
    rss_list = conf.get("rss", [])
    allow = conf.get("allow_domains", [])
    days_back = conf.get("days_back", 7)
    max_items = conf.get("max_items", 5)
    min_len = conf.get("min_length", 800)
    arts = []
    for feed_url in rss_list:
        feed = feedparser.parse(feed_url)
        for e in feed.entries:
            link = e.get("link")
            if not link or not domain_allowed(link, allow): continue
            if not within_days(e.get("published_parsed"), days_back): continue
            downloaded = trafilatura.fetch_url(link, no_ssl=True)
            text = trafilatura.extract(downloaded) if downloaded else ""
            if not text or len(text) < min_len: continue
            arts.append({"title": e.get("title","커피 소식"),
                         "url": link,
                         "text": re.sub(r"\s+\n","\n",text.strip())})
            if len(arts) >= max_items: break
        if len(arts) >= max_items: break
    return arts
