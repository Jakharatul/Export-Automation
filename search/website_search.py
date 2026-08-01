"""
Company website search adapter — discovers company contact pages via Bing/Google
and scrapes them for email addresses.
"""

import logging
from urllib.parse import quote_plus, urlparse

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE, SOURCE_BLOCKLIST
from search.base import RawResult, SearchAdapter
from search.dynamic_search import generate_dynamic_keyword_leads, search_bing_rss

logger = logging.getLogger(__name__)


class WebsiteSearchAdapter(SearchAdapter):
    name = "Website"

    def _is_blocked(self, url: str) -> bool:
        try:
            domain = urlparse(url).netloc.lower()
            return any(blocked in domain for blocked in SOURCE_BLOCKLIST)
        except Exception:
            return False

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []
        seen_urls: set[str] = set()

        for qualifier in BUYER_INTENT_QUALIFIERS[:2]:
            query = f"{keyword} {qualifier} contact email"

            # 1. Try Bing RSS for website leads
            rss_items = search_bing_rss(query, self.name, max_results=5)
            for item in rss_items:
                if item.url and not self._is_blocked(item.url) and item.url not in seen_urls:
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
