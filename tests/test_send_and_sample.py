"""
Unit tests for sample data features, sent log resetting, test emails, and campaign audience resolution.
"""

import pytest
from app import app
from activity_logging.activity_logger import (
    append_buyers,
    get_audience_counts,
    get_sent_emails,
    init_data_files,
    log_send,
    read_buyers,
    reset_sent_log,
)
from outreach.gmail_sender import _resolve_recipients, send_test_email


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_download_sample_csv(client):
    """Verify sample CSV download endpoint returns sample data."""
    res = client.get("/download-sample-csv")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    assert "email_address" in res.data.decode("utf-8")


def test_load_sample_data(client):
    """Verify loading sample buyer records populates database."""
    init_data_files()
    res = client.post("/load-sample-data", follow_redirects=True)
    assert res.status_code == 200
    buyers = read_buyers()
    assert len(buyers) > 0


def test_reset_sent_log_and_audience_counts():
    """Verify resetting sent log clears sent history and updates stats."""
    init_data_files()
    log_send("test@example.com", "sent")
    assert "test@example.com" in get_sent_emails()

    reset_sent_log()
    assert "test@example.com" not in get_sent_emails()

    counts = get_audience_counts()
    assert "all" in counts
    assert "business" in counts
    assert "individual" in counts


def test_resolve_recipients_with_allow_previously_sent():
    """Verify allow_previously_sent overrides sent log filter."""
    init_data_files()
    sample_records = [
        {"email_address": "buyer1@company.com", "buyer_name": "Buyer 1", "company_name": "Comp 1"},
    ]
    append_buyers(sample_records)
    reset_sent_log()
    log_send("buyer1@company.com", "sent")

    # Default should filter out sent email
    unsent_recs = _resolve_recipients("all", allow_previously_sent=False)
    assert not any(r["email_address"] == "buyer1@company.com" for r in unsent_recs)

    # Force re-send should include it
    forced_recs = _resolve_recipients("all", allow_previously_sent=True)
    assert any(r["email_address"] == "buyer1@company.com" for r in forced_recs)


def test_send_test_email_dry_run():
    """Verify sending a test email in dry-run mode returns success response."""
    res = send_test_email(
        recipient_email="user@example.com",
        subject="Test Subject",
        body="Test Body",
        dry_run=True,
    )
    assert res["success"] is True
    assert "Simulated test email" in res["message"]
