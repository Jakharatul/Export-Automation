"""
AI Email Classifier — Gemini-based business/individual classification (§6.4).

Segments validated contacts into 'business' or 'individual' using the
Gemini API. Invoked on-demand (via /classify or CLI flag), NOT as part
of the core auto-pipeline.
"""

import json
import logging
from typing import Any

from config import GEMINI_API_KEY

logger = logging.getLogger(__name__)

# Number of records per Gemini API call (stays under context/output limits)
BATCH_SIZE = 25


def _build_prompt(records: list[dict[str, str]]) -> str:
    """Build the classification prompt for a batch of records."""
    entries = json.dumps(records, indent=2)
    return (
        "You are a contact classification assistant. For each contact record "
        "below, determine whether the contact is a 'business' entity (company, "
        "retailer, wholesaler, distributor, organisation) or an 'individual' "
        "(personal buyer, hobbyist, independent practitioner).\n\n"
        "Use clues from the email domain, company name, website, and source "
        "platform to decide. When in doubt, classify as 'individual'.\n\n"
        "Return ONLY a JSON array of objects with exactly two keys: "
        '"email" and "label" (one of "business" or "individual"). '
        "No markdown fences, no extra text.\n\n"
        f"Contact records:\n{entries}"
    )


def _call_gemini(prompt: str) -> list[dict[str, str]]:
    """Send a classification prompt to the Gemini API and parse the response."""
    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY)

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
    )

    # Parse the structured JSON from the response
    text = response.text.strip()
    # Strip markdown fences if the model wraps them
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text[: text.rfind("```")]
    return json.loads(text)


def _mock_classify(records: list[dict[str, str]]) -> list[dict[str, str]]:
    """Trivial rule-based mock for dry-run / demo mode (no API key needed)."""
    results: list[dict[str, str]] = []
    business_domains = {
        "wholesale", "import", "export", "trading", "gmbh", "inc", "ltd",
        "corp", "llc", "co", "shop", "store", "retail",
    }
    for rec in records:
        email = rec.get("email_address", rec.get("email", ""))
        company = rec.get("company_name", "").lower()
        domain = email.split("@")[-1].lower() if "@" in email else ""

        is_business = (
            any(kw in company for kw in business_domains)
            or any(kw in domain for kw in business_domains)
            or not _looks_personal(domain)
        )
        results.append({
            "email": email,
            "label": "business" if is_business else "individual",
        })
    return results


def _looks_personal(domain: str) -> bool:
    """Heuristic: free email providers are likely personal."""
    personal_providers = {
        "gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
        "aol.com", "icloud.com", "mail.com", "protonmail.com",
    }
    return domain in personal_providers


def classify_contacts(
    records: list[dict[str, str]],
    dry_run: bool = False,
) -> tuple[list[str], list[str]]:
    """Classify *records* into business and individual lists.

    Parameters
    ----------
    records : list of dicts
        Each dict must contain at least an ``email_address`` key.
    dry_run : bool
        If ``True``, use a local mock classifier instead of the Gemini API.

    Returns
    -------
    (business_emails, individual_emails)
    """
    # Dedup by email before calling the API (§10.2 step 1)
    seen: set[str] = set()
    unique_records: list[dict[str, str]] = []
    for rec in records:
        email = rec.get("email_address", "").lower().strip()
        if email and email not in seen:
            seen.add(email)
            unique_records.append(rec)

    business: list[str] = []
    individual: list[str] = []

    if dry_run or not GEMINI_API_KEY:
        logger.info("Using mock classifier (dry_run=%s, key_present=%s)",
                     dry_run, bool(GEMINI_API_KEY))
        results = _mock_classify(unique_records)
        for item in results:
            if item["label"] == "business":
                business.append(item["email"])
            else:
                individual.append(item["email"])
        return business, individual

    # Real Gemini classification in batches (§10.2 steps 2-4)
    for i in range(0, len(unique_records), BATCH_SIZE):
        batch = unique_records[i: i + BATCH_SIZE]
        prompt = _build_prompt(batch)
        try:
            results = _call_gemini(prompt)
            for item in results:
                if item.get("label") == "business":
                    business.append(item["email"])
                else:
                    individual.append(item["email"])
        except Exception as exc:
            logger.error("Gemini classification failed for batch %d: %s", i, exc)
            # Fallback: classify entire failed batch as individual
            for rec in batch:
                individual.append(rec.get("email_address", ""))

    logger.info("Classification complete: %d business, %d individual",
                len(business), len(individual))
    return business, individual
