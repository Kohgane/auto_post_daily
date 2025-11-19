import pytest
from content.generators import _build_post_internal

def test_enrichment_reaches_min_len():
    crawled = [{"title":"A"}, {"title":"B"}, {"title":"C"}]  # no text
    post = _build_post_internal(crawled, "cointelegraph.com", min_plain_chars=800, enrich=True)
    assert post["meta"]["SECTIONS_TOTAL_LEN"] >= 800
    assert len(post["summary_kr"]) > 0
