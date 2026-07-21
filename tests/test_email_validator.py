"""Tests for validation/email_validator.py"""

import sys
from pathlib import Path

# Ensure project root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from validation.email_validator import (
    ValidationResult,
    extract_emails_from_text,
    validate_email,
    validate_emails,
)


class TestValidateEmail:
    """Unit tests for single-email validation."""

    def test_valid_standard_email(self):
        result = validate_email("alice@company.com")
        assert result.is_valid is True

    def test_valid_email_with_dots_and_plus(self):
        result = validate_email("alice.bob+tag@company.co.uk")
        assert result.is_valid is True

    def test_empty_email(self):
        result = validate_email("")
        assert result.is_valid is False
        assert result.reason == "empty"

    def test_no_at_sign(self):
        result = validate_email("alice_at_company.com")
        assert result.is_valid is False
        assert result.reason == "invalid_syntax"

    def test_no_tld(self):
        result = validate_email("alice@company")
        assert result.is_valid is False
        assert result.reason == "invalid_syntax"

    def test_double_at(self):
        result = validate_email("alice@@company.com")
        assert result.is_valid is False
        assert result.reason == "invalid_syntax"

    def test_image_extension_png(self):
        result = validate_email("logo@company.com.png")
        assert result.is_valid is False
        assert "image_extension" in result.reason

    def test_image_extension_jpg(self):
        result = validate_email("banner@site.jpg")
        assert result.is_valid is False

    def test_domain_too_long(self):
        long_domain = "a" * 51 + ".com"
        result = validate_email(f"user@{long_domain}")
        assert result.is_valid is False
        assert result.reason == "domain_too_long"

    def test_disposable_domain_example_com(self):
        result = validate_email("test@example.com")
        assert result.is_valid is False
        assert "disposable_domain" in result.reason

    def test_disposable_domain_mailinator(self):
        result = validate_email("user@mailinator.com")
        assert result.is_valid is False

    def test_case_insensitive(self):
        result = validate_email("Alice@Company.COM")
        assert result.is_valid is True
        assert result.email == "alice@company.com"  # lowered

    def test_whitespace_trimmed(self):
        result = validate_email("  alice@company.com  ")
        assert result.is_valid is True
        assert result.email == "alice@company.com"


class TestValidateEmails:
    """Tests for batch validation."""

    def test_mixed_batch(self):
        emails = [
            "good@company.com",
            "bad@",
            "also_good@firm.co.uk",
            "fake@example.com",
        ]
        valid, flagged = validate_emails(emails)
        assert len(valid) == 2
        assert len(flagged) == 2
        assert "good@company.com" in valid
        assert "also_good@firm.co.uk" in valid

    def test_empty_list(self):
        valid, flagged = validate_emails([])
        assert valid == []
        assert flagged == []


class TestExtractEmailsFromText:
    """Tests for the regex email extractor."""

    def test_extract_from_html_snippet(self):
        text = "Contact us at sales@bowls.com or info@bowls.com for orders."
        found = extract_emails_from_text(text)
        assert "sales@bowls.com" in found
        assert "info@bowls.com" in found

    def test_no_emails(self):
        found = extract_emails_from_text("No email addresses here!")
        assert found == []

    def test_deduplicates(self):
        text = "Write to a@b.com and a@b.com again."
        found = extract_emails_from_text(text)
        assert len(found) == 1
