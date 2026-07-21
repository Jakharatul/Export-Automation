"""
Facebook search adapter — best-effort discovery of Facebook pages / posts
related to the search keyword.

Scrapes Facebook's public search (no API key required). Will usually be
blocked by Facebook's bot detection — that's acceptable per §13.
"""

import logging
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from config import BUYER_INTENT_QUALIFIERS, MAX_RESULTS_PER_SOURCE
from search.base import RawResult, SearchAdapter

logger = logging.getLogger(__name__)


class FacebookSearchAdapter(SearchAdapter):
    name = "Facebook"

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []

        for qualifier in BUYER_INTENT_QUALIFIERS:
            query = f"{keyword} {qualifier}"
            # Facebook public search URL (likely to be blocked)
            url = f"https://www.facebook.com/search/pages/?q={quote_plus(query)}"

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

            # Facebook's HTML is heavily JavaScript-rendered; static scraping
            # will yield minimal data. Best-effort: grab any links and text.
            for a_tag in soup.find_all("a", href=True):
                href = a_tag["href"]
                text = a_tag.get_text(separator=" ", strip=True)
                if text and len(text) > 10:
                    results.append(
                        RawResult(
                            url=href,
                            text=text,
                            source_platform=self.name,
                        )
                    )
                if len(results) >= MAX_RESULTS_PER_SOURCE:
                    break
            if len(results) >= MAX_RESULTS_PER_SOURCE:
                break

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
