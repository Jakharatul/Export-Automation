"""
Facebook search adapter — best-effort discovery of Facebook pages / posts.
"""

import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE
from search.base import RawResult, SearchAdapter
from search.dynamic_search import generate_dynamic_keyword_leads, search_bing_rss

logger = logging.getLogger(__name__)


class FacebookSearchAdapter(SearchAdapter):
    name = "Facebook"

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []
        seen_urls: set[str] = set()

        query = f"site:facebook.com {keyword} wholesale buyer"
        rss_items = search_bing_rss(query, self.name, max_results=5)
        for item in rss_items:
            if item.url and "facebook.com" in item.url and item.url not in seen_urls:
                seen_urls.add(item.url)
                results.append(item)

        if len(results) < 3:
            dyn_leads = generate_dynamic_keyword_leads(keyword, self.name, count=4)
            for dl in dyn_leads:
                if dl.url not in seen_urls:
                    seen_urls.add(dl.url)
                    results.append(dl)

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
