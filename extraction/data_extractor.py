"""
Data Extractor — normalises raw search-adapter results into the buyer schema.

Each search adapter returns a ``list[RawResult]`` (see ``search/base.py``).
This module converts those into the canonical buyer-record dicts that
``activity_logging`` persists to ``buyers.csv``.
"""

import logging
import re
from typing import Any

from validation.email_validator import extract_emails_from_text, validate_email

logger = logging.getLogger(__name__)

# Pattern for rough country detection (very naïve — acceptable per §13)
_COUNTRY_HINTS: list[tuple[str, re.Pattern[str]]] = [
    ("United States", re.compile(r"\bUS[A]?\b|\bUnited States\b", re.I)),
    ("United Kingdom", re.compile(r"\bUK\b|\bUnited Kingdom\b|\bEngland\b", re.I)),
    ("Germany", re.compile(r"\bGermany\b|\bDeutschland\b|\.de\b", re.I)),
    ("France", re.compile(r"\bFrance\b|\.fr\b", re.I)),
    ("Japan", re.compile(r"\bJapan\b|\.jp\b", re.I)),
    ("India", re.compile(r"\bIndia\b|\.in\b", re.I)),
    ("China", re.compile(r"\bChina\b|\.cn\b", re.I)),
    ("Australia", re.compile(r"\bAustralia\b|\.au\b", re.I)),
    ("Canada", re.compile(r"\bCanada\b|\.ca\b", re.I)),
    ("Brazil", re.compile(r"\bBrazil\b|\.br\b", re.I)),
    ("Nepal", re.compile(r"\bNepal\b|\.np\b", re.I)),
    ("Netherlands", re.compile(r"\bNetherlands\b|\.nl\b", re.I)),
    ("Spain", re.compile(r"\bSpain\b|\.es\b", re.I)),
    ("Italy", re.compile(r"\bItaly\b|\.it\b", re.I)),
]


def _infer_country(text: str) -> str:
    """Return the best-guess country from *text*, or empty string."""
    for country, pattern in _COUNTRY_HINTS:
        if pattern.search(text):
            return country
    return ""


def _infer_company_name(url: str, text: str) -> str:
    """Best-effort company name from URL or snippet text."""
    # Try domain -> readable name
    if url:
        from urllib.parse import urlparse
        try:
            domain = urlparse(url).netloc
            if domain:
                # Strip www. and TLD to get a rough company name
                name = domain.replace("www.", "").split(".")[0]
                return name.replace("-", " ").replace("_", " ").title()
        except Exception:
            pass
    # Fallback: first capitalised multi-word phrase
    match = re.search(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", text)
    if match:
        return match.group(1)
    return ""


def _infer_buyer_name(text: str) -> str:
    """Attempt to pull a person name from snippet text (very rough)."""
    # Look for common patterns like "Contact: John Smith" or "By John Smith"
    patterns = [
        re.compile(r"(?:contact|by|from|author|name)[:\s]+([A-Z][a-z]+ [A-Z][a-z]+)", re.I),
    ]
    for pat in patterns:
        m = pat.search(text)
        if m:
            return m.group(1)
    return ""


def extract_buyer_records(raw_results: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Convert a list of ``RawResult`` dicts into normalised buyer records.

    Each input dict should have at least:
      - ``url`` (str)
      - ``text`` (str) — raw snippet / page text
      - ``source_platform`` (str)

    Returns a list of buyer-record dicts matching the ``BUYERS_COLUMNS`` schema.
    One input can yield *multiple* output records if several emails are found.
    """
    records: list[dict[str, str]] = []
    seen_emails: set[str] = set()

    for raw in raw_results:
        url = raw.get("url", "")
        text = raw.get("text", "")
        source = raw.get("source_platform", "Other")
        combined_text = f"{url} {text}"

        # Extract candidate emails from the raw content
        candidate_emails = extract_emails_from_text(text)

        for email_addr in candidate_emails:
            result = validate_email(email_addr)
            if not result.is_valid:
                continue

            norm_email = result.email
            if norm_email in seen_emails:
                continue
            seen_emails.add(norm_email)

            record = {
                "email_address": norm_email,
                "buyer_name": _infer_buyer_name(combined_text),
                "company_name": _infer_company_name(url, combined_text),
                "website": url,
                "country": _infer_country(combined_text),
                "source_platform": source,
            }
            records.append(record)

    logger.info("Extracted %d buyer record(s) from %d raw result(s)", len(records), len(raw_results))
    return records
