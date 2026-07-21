"""
Email Validator — regex + rule-based validation per §6.3 and §10.1.

Rules applied (in order):
1. Basic regex syntax check (local-part@domain.tld).
2. Reject addresses ending with image file extensions.
3. Reject addresses whose domain part exceeds 50 characters.
4. Reject obviously disposable / placeholder domains.
"""

import logging
import re
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# RFC-5321-ish pattern — intentionally relaxed for real-world scraping results
_EMAIL_RE = re.compile(
    r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
)

# Image extensions that are false-positive scraper matches
_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".svg", ".webp", ".ico"}

# Obviously fake / placeholder domains
_DISPOSABLE_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "test.com",
    "test.org",
    "localhost",
    "mailinator.com",
    "tempmail.com",
    "throwaway.email",
    "guerrillamail.com",
    "yopmail.com",
    "sharklasers.com",
}

_MAX_DOMAIN_LENGTH = 50


@dataclass
class ValidationResult:
    """Outcome of validating a single email address."""
    email: str
    is_valid: bool
    reason: Optional[str] = None  # populated only when ``is_valid`` is False


def validate_email(email: str) -> ValidationResult:
    """Validate a single email address and return a ``ValidationResult``."""
    email = email.strip().lower()

    if not email:
        return ValidationResult(email=email, is_valid=False, reason="empty")

    # 1. Regex syntax check
    if not _EMAIL_RE.match(email):
        return ValidationResult(email=email, is_valid=False, reason="invalid_syntax")

    # 2. Image-extension false positive
    for ext in _IMAGE_EXTENSIONS:
        if email.endswith(ext):
            return ValidationResult(
                email=email,
                is_valid=False,
                reason=f"image_extension:{ext}",
            )

    # 3. Domain-length heuristic
    domain = email.split("@", 1)[1]
    if len(domain) > _MAX_DOMAIN_LENGTH:
        return ValidationResult(
            email=email,
            is_valid=False,
            reason="domain_too_long",
        )

    # 4. Disposable / placeholder domain
    base_domain = domain.rsplit(".", 1)[0] + "." + domain.rsplit(".", 1)[1] if "." in domain else domain
    if base_domain in _DISPOSABLE_DOMAINS or domain in _DISPOSABLE_DOMAINS:
        return ValidationResult(
            email=email,
            is_valid=False,
            reason=f"disposable_domain:{domain}",
        )

    return ValidationResult(email=email, is_valid=True)


def validate_emails(emails: list[str]) -> tuple[list[str], list[ValidationResult]]:
    """Validate a list of email addresses.

    Returns:
        ``(valid_emails, flagged_results)`` — the valid list contains only
        the addresses that passed all checks; the flagged list contains
        ``ValidationResult`` objects for every address that failed at least
        one check (for manual review, per §6.3).
    """
    valid: list[str] = []
    flagged: list[ValidationResult] = []

    for addr in emails:
        result = validate_email(addr)
        if result.is_valid:
            valid.append(result.email)
        else:
            flagged.append(result)
            logger.debug("Flagged email: %s — %s", result.email, result.reason)

    logger.info(
        "Validation complete: %d valid, %d flagged out of %d",
        len(valid), len(flagged), len(emails),
    )
    return valid, flagged


def extract_emails_from_text(text: str) -> list[str]:
    """Regex-extract all candidate email addresses from raw text/HTML."""
    pattern = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
    return list(set(pattern.findall(text)))
