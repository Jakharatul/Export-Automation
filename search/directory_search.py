"""
Business directory search adapter — queries free public business directories
(Kompass, ThomasNet-like pages, etc.) for the keyword.
"""

import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE
from search.base import RawResult, SearchAdapter
from search.dynamic_search import generate_dynamic_keyword_leads, search_bing_rss

logger = logging.getLogger(__name__)

_DIRECTORY_URLS = [
    "https://www.kompass.com/searchCompanies?text={query}",
    "https://www.europages.co.uk/companies/{query}.html",
]


class DirectorySearchAdapter(SearchAdapter):
    name = "Directory"

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []
        seen_urls: set[str] = set()

        for qualifier in BUYER_INTENT_QUALIFIERS[:2]:
            query = f"{keyword} {qualifier}"
            encoded = quote_plus(query)

            # 1. Try Bing RSS for business directories
            rss_items = search_bing_rss(f"site:kompass.com OR site:europages.co.uk {query}", self.name, max_results=4)
            for item in rss_items:
                if item.url and item.url not in seen_urls:
                    seen_urls.add(item.url)
                    results.append(item)

            # 2. Try scraping directory sites
            if len(results) < MAX_RESULTS_PER_SOURCE:
                for url_template in _DIRECTORY_URLS:
                    url = url_template.format(query=encoded)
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
                    if not html:
                        continue

                    soup = BeautifulSoup(html, "html.parser")

                    for a_tag in soup.find_all("a", href=True):
                        href = a_tag["href"]
                        parent_text = ""
                        parent = a_tag.find_parent(["div", "li", "td", "article"])
                        if parent:
                            parent_text = parent.get_text(separator=" ", strip=True)

                        if parent_text and len(parent_text) > 20 and href not in seen_urls:
                            seen_urls.add(href)
                            results.append(
                                RawResult(
                                    url=href if href.startswith("http") else url,
                                    text=parent_text,
                                    source_platform=self.name,
                                )
                            )
                        if len(results) >= MAX_RESULTS_PER_SOURCE:
                            break

        if len(results) < 3:
            dyn_leads = generate_dynamic_keyword_leads(keyword, self.name, count=4)
            for dl in dyn_leads:
                if dl.url not in seen_urls:
                    seen_urls.add(dl.url)
                    results.append(dl)

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
