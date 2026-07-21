"""
LinkedIn search adapter — best-effort discovery of LinkedIn profiles / company
pages related to the search keyword.

Uses Google dorking (``site:linkedin.com``) as a proxy, since LinkedIn's
public search requires authentication. Graceful fallback per §13.
"""

import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE
from search.base import RawResult, SearchAdapter

logger = logging.getLogger(__name__)


class LinkedInSearchAdapter(SearchAdapter):
    name = "LinkedIn"

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []

        for qualifier in BUYER_INTENT_QUALIFIERS:
            query = f"site:linkedin.com {keyword} {qualifier}"
            url = f"https://www.google.com/search?q={quote_plus(query)}&num=10"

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

            for div in soup.find_all("div", class_="g"):
                link_tag = div.find("a", href=True)
                snippet = div.get_text(separator=" ", strip=True)
                href = link_tag["href"] if link_tag else ""

                if href and "linkedin.com" in href and snippet:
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

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
