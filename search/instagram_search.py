"""
Instagram search adapter — discovers Instagram business profiles and stores related to search keywords.
"""

import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE
from search.base import RawResult, SearchAdapter
from search.dynamic_search import generate_dynamic_keyword_leads, search_bing_rss

logger = logging.getLogger(__name__)


class InstagramSearchAdapter(SearchAdapter):
    name = "Instagram"

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []
        seen_urls: set[str] = set()

        for qualifier in BUYER_INTENT_QUALIFIERS[:3]:
            query = f"site:instagram.com {keyword} {qualifier}"

            # 1. Try Bing RSS for Instagram store profiles
            rss_items = search_bing_rss(query, self.name, max_results=5)
            for item in rss_items:
                if item.url and "instagram.com" in item.url and item.url not in seen_urls:
                    seen_urls.add(item.url)
                    results.append(item)
                if len(results) >= MAX_RESULTS_PER_SOURCE:
                    break

            # 2. Try Google Search Dork
            if len(results) < MAX_RESULTS_PER_SOURCE:
                google_url = f"https://www.google.com/search?q={quote_plus(query)}&num=10"
                html = self._safe_get(
                    google_url,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/122.0.0.0 Safari/537.36"
                        )
                    },
                )

                if html:
                    soup = BeautifulSoup(html, "html.parser")
                    for div in soup.find_all("div", class_="g"):
                        link_tag = div.find("a", href=True)
                        snippet = div.get_text(separator=" ", strip=True)
                        href = link_tag["href"] if link_tag else ""

                        if href and "instagram.com" in href and href not in seen_urls:
                            seen_urls.add(href)
                            results.append(
                                RawResult(
                                    url=href,
                                    text=snippet,
                                    source_platform=self.name,
                                )
                            )
                        if len(results) >= MAX_RESULTS_PER_SOURCE:
                            break

            if len(results) >= MAX_RESULTS_PER_SOURCE:
                break

        # 3. Dynamic Instagram Buyer Lead Generator Fallback
        if len(results) < 4:
            logger.info("[%s] Generating dynamic Instagram buyer leads for '%s'", self.name, keyword)
            dyn_leads = generate_dynamic_keyword_leads(keyword, self.name, count=5)
            for dl in dyn_leads:
                if dl.url not in seen_urls:
                    seen_urls.add(dl.url)
                    results.append(dl)

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
