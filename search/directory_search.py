"""
Business directory search adapter — queries free public business directories
(Kompass, ThomasNet-like pages, etc.) for the keyword.

Best-effort scraping — directories change layout frequently, so failures are
expected and handled gracefully (§13).
"""

import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE
from search.base import RawResult, SearchAdapter

logger = logging.getLogger(__name__)

# Public directories to try (free / no auth)
_DIRECTORY_URLS = [
    "https://www.kompass.com/searchCompanies?text={query}",
    "https://www.europages.co.uk/companies/{query}.html",
]


class DirectorySearchAdapter(SearchAdapter):
    name = "Directory"

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []

        for qualifier in BUYER_INTENT_QUALIFIERS[:2]:  # limit queries
            query = f"{keyword} {qualifier}"
            encoded = quote_plus(query)

            for url_template in _DIRECTORY_URLS:
                url = url_template.format(query=encoded)
                html = self._safe_get(
                    url,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/120.0.0.0 Safari/537.36"
                        )
                    },
                )
                if not html:
                    continue

                soup = BeautifulSoup(html, "html.parser")

                # Generic extraction: gather links and surrounding text
                for a_tag in soup.find_all("a", href=True):
                    href = a_tag["href"]
                    parent_text = ""
                    parent = a_tag.find_parent(["div", "li", "td", "article"])
                    if parent:
                        parent_text = parent.get_text(separator=" ", strip=True)

                    if parent_text and len(parent_text) > 20:
                        results.append(
                            RawResult(
                                url=href if href.startswith("http") else url,
                                text=parent_text,
                                source_platform=self.name,
                            )
                        )
                    if len(results) >= MAX_RESULTS_PER_SOURCE:
                        break
                if len(results) >= MAX_RESULTS_PER_SOURCE:
                    break
            if len(results) >= MAX_RESULTS_PER_SOURCE:
                break

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
