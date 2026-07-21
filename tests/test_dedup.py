"""Tests for duplicate-prevention logic in activity_logging."""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class TestDedup:
    """Tests for the dedup / filter_unsent logic."""

    def setup_method(self):
        """Create a temporary data directory for each test."""
        self._tmpdir = tempfile.mkdtemp()
        self._patches = [
            patch("config.DATA_DIR", Path(self._tmpdir)),
            patch("config.BUYERS_CSV", Path(self._tmpdir) / "buyers.csv"),
            patch("config.SENT_LOG_CSV", Path(self._tmpdir) / "sent_log.csv"),
            patch("config.BUSINESS_EMAILS_CSV", Path(self._tmpdir) / "business_emails.csv"),
            patch("config.INDIVIDUAL_EMAILS_CSV", Path(self._tmpdir) / "individual_emails.csv"),
            patch("config.SETTINGS_JSON", Path(self._tmpdir) / "settings.json"),
        ]
        for p in self._patches:
            p.start()

        # Re-import after patching so the module picks up patched paths
        import importlib
        import activity_logging.activity_logger as al
        importlib.reload(al)
        self.al = al
        self.al.init_data_files()

    def teardown_method(self):
        for p in self._patches:
            p.stop()
        import shutil
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def test_append_buyers_deduplicates(self):
        """append_buyers should skip emails already in buyers.csv."""
        records = [
            {"email_address": "a@b.com", "buyer_name": "A", "company_name": "", "website": "", "country": "", "source_platform": "Google"},
            {"email_address": "c@d.com", "buyer_name": "C", "company_name": "", "website": "", "country": "", "source_platform": "Google"},
        ]
        count1 = self.al.append_buyers(records)
        assert count1 == 2

        # Append again — should add zero new records
        count2 = self.al.append_buyers(records)
        assert count2 == 0

        # Total in file should be 2
        df = self.al.read_buyers()
        assert len(df) == 2

    def test_filter_unsent_excludes_sent(self):
        """filter_unsent should exclude emails present in sent_log.csv."""
        self.al.log_send("alice@test.com", "sent")
        self.al.log_send("bob@test.com", "failed")

        remaining = self.al.filter_unsent([
            "alice@test.com",
            "bob@test.com",
            "charlie@test.com",
        ])
        # alice and bob are in the log (regardless of status), charlie is not
        assert remaining == ["charlie@test.com"]

    def test_filter_unsent_empty_log(self):
        """With no send history, all emails should pass."""
        result = self.al.filter_unsent(["x@y.com", "a@b.com"])
        assert len(result) == 2

    def test_case_insensitive_dedup(self):
        """Email dedup should be case-insensitive."""
        records = [
            {"email_address": "Alice@Company.COM", "buyer_name": "", "company_name": "", "website": "", "country": "", "source_platform": ""},
        ]
        self.al.append_buyers(records)

        records2 = [
            {"email_address": "alice@company.com", "buyer_name": "", "company_name": "", "website": "", "country": "", "source_platform": ""},
        ]
        count = self.al.append_buyers(records2)
        assert count == 0

    def test_idempotent_pipeline_run(self):
        """Simulates two pipeline runs — second run should not re-send."""
        # Run 1: discover + send
        self.al.append_buyers([
            {"email_address": "buyer@shop.com", "buyer_name": "Buyer", "company_name": "Shop", "website": "", "country": "", "source_platform": "Google"},
        ])
        self.al.log_send("buyer@shop.com", "sent")

        # Run 2: same buyer discovered again
        self.al.append_buyers([
            {"email_address": "buyer@shop.com", "buyer_name": "Buyer", "company_name": "Shop", "website": "", "country": "", "source_platform": "Google"},
        ])
        unsent = self.al.filter_unsent(["buyer@shop.com"])
        assert unsent == []  # already sent — should not re-send
