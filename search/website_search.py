"""
Company website search adapter — discovers company contact pages via Google
and scrapes them for email addresses.

Uses ``site:`` exclusion to target smaller company domains rather than
large platforms. Best-effort per §13.
"""

import logging
from urllib.parse import quote_plus, urlparse

from bs4 import BeautifulSoup

from config import (
    BUYER_INTENT_QUALIFIERS,
    MAX_RESULTS_PER_SOURCE,
    SOURCE_BLOCKLIST,
)
from search.base import RawResult, SearchAdapter

logger = logging.getLogger(__name__)


class WebsiteSearchAdapter(SearchAdapter):
    name = "Website"

    def _is_blocked(self, url: str) -> bool:
        """Return True if *url* is on the source blocklist."""
        try:
            domain = urlparse(url).netloc.lower()
            return any(blocked in domain for blocked in SOURCE_BLOCKLIST)
        except Exception:
            return False

    def search(self, keyword: str) -> list[RawResult]:
        results: list[RawResult] = []

        for qualifier in BUYER_INTENT_QUALIFIERS[:2]:
            query = f"{keyword} {qualifier} contact email"
            url = f"https://www.google.com/search?q={quote_plus(query)}&num=15"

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
                if not link_tag:
                    continue
                href = link_tag["href"]

                if self._is_blocked(href):
                    continue

                # Try to fetch the actual company page for contact info
                page_html = self._safe_get(
                    href,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/120.0.0.0 Safari/537.36"
                        )
                    },
                )
                if page_html:
                    page_soup = BeautifulSoup(page_html, "html.parser")
                    page_text = page_soup.get_text(separator=" ", strip=True)
                    # Truncate to keep memory reasonable
                    page_text = page_text[:5000]
                else:
                    # Fall back to the snippet
                    page_text = div.get_text(separator=" ", strip=True)

                results.append(
                    RawResult(
                        url=href,
                        text=page_text,
                        source_platform=self.name,
                    )
                )
                if len(results) >= MAX_RESULTS_PER_SOURCE:
                    break
            if len(results) >= MAX_RESULTS_PER_SOURCE:
                break

        logger.info("[%s] Returned %d raw result(s)", self.name, len(results))
        return results
