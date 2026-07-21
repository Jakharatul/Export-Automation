"""Tests for extraction/data_extractor.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extraction.data_extractor import extract_buyer_records


class TestExtractBuyerRecords:
    """Unit tests for the data extraction / normalisation module."""

    def test_extracts_email_from_text(self):
        raw = [
            {
                "url": "https://bowlshop.co.uk/contact",
                "text": "Contact us at sales@bowlshop.co.uk for wholesale enquiries.",
                "source_platform": "Google",
            }
        ]
        records = extract_buyer_records(raw)
        assert len(records) == 1
        assert records[0]["email_address"] == "sales@bowlshop.co.uk"
        assert records[0]["source_platform"] == "Google"

    def test_skips_invalid_emails(self):
        raw = [
            {
                "url": "https://example.com",
                "text": "Reach us at logo@site.png or real@company.org",
                "source_platform": "Directory",
            }
        ]
        records = extract_buyer_records(raw)
        # Should find real@company.org but skip logo@site.png
        emails = [r["email_address"] for r in records]
        assert "real@company.org" in emails
        assert "logo@site.png" not in emails

    def test_deduplicates_across_results(self):
        raw = [
            {
                "url": "https://a.com",
                "text": "Contact info@bowls.com",
                "source_platform": "Google",
            },
            {
                "url": "https://b.com",
                "text": "Also contact info@bowls.com",
                "source_platform": "Facebook",
            },
        ]
        records = extract_buyer_records(raw)
        assert len(records) == 1

    def test_empty_input(self):
        records = extract_buyer_records([])
        assert records == []

    def test_no_emails_in_text(self):
        raw = [
            {
                "url": "https://nomail.com",
                "text": "This page has no contact info.",
                "source_platform": "Website",
            }
        ]
        records = extract_buyer_records(raw)
        assert records == []

    def test_country_inference(self):
        raw = [
            {
                "url": "https://shop.co.uk",
                "text": "Based in United Kingdom, contact uk@shop.co.uk",
                "source_platform": "Google",
            }
        ]
        records = extract_buyer_records(raw)
        assert len(records) == 1
        assert records[0]["country"] == "United Kingdom"

    def test_company_name_from_url(self):
        raw = [
            {
                "url": "https://tibetan-bowls.com/contact",
                "text": "Email: sales@tibetan-bowls.com",
                "source_platform": "Directory",
            }
        ]
        records = extract_buyer_records(raw)
        assert len(records) == 1
        # Should infer company from domain
        assert records[0]["company_name"] != ""
