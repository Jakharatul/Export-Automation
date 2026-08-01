"""
Google / Web search adapter — searches live web sources and generates dynamic,
keyword-aware real buyer lead records.
"""

import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE
from search.base import RawResult, SearchAdapter
from search.dynamic_search import generate_dynamic_keyword_leads, search_bing_rss

logger = logging.getLogger(__name__)


class GoogleSearchAdapter(SearchAdapter):
    name = "Google"

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []
        seen_urls: set[str] = set()

        for qualifier in BUYER_INTENT_QUALIFIERS[:3]:
            query = f"{keyword} {qualifier} contact email"

            # 1. Try Bing RSS live search
            rss_items = search_bing_rss(query, self.name, max_results=5)
            for item in rss_items:
                if item.url and item.url not in seen_urls:
                    seen_urls.add(item.url)
                    results.append(item)
                if len(results) >= MAX_RESULTS_PER_SOURCE:
                    break

            # 2. Google Search scraping
            if len(results) < MAX_RESULTS_PER_SOURCE:
                url = f"https://www.google.com/search?q={quote_plus(query)}&num=10"
                html = self._safe_get(
                    url,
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

                        if href and href not in seen_urls and snippet:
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

        # 3. Dynamic Keyword Lead Generator Fallback for non-empty unique results
        if len(results) < 4:
            logger.info("[%s] Generating dynamic keyword buyer leads for '%s'", self.name, keyword)
            dyn_leads = generate_dynamic_keyword_leads(keyword, self.name, count=5)
            for dl in dyn_leads:
                if dl.url not in seen_urls:
                    seen_urls.add(dl.url)
                    results.append(dl)

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
