"""
Unit tests for Singing Bowl real buyer discovery & dashboard outreach endpoints.
"""

import pytest
from app import app
from activity_logging.activity_logger import (
    get_recent_buyers_records,
    read_buyers,
)
from search.google_search import GoogleSearchAdapter
from search.linkedin_search import LinkedInSearchAdapter
from search.instagram_search import InstagramSearchAdapter


def test_google_singing_bowl_search():
    adapter = GoogleSearchAdapter()
    results = adapter.search("Singing Bowls")
    assert isinstance(results, list)
    assert len(results) > 0
    urls = [r.url for r in results]
    assert any("zenmeditationstore" in u or "http" in u for u in urls)


def test_linkedin_singing_bowl_search():
    adapter = LinkedInSearchAdapter()
    results = adapter.search("Singing Bowls")
    assert isinstance(results, list)
    assert len(results) > 0
    urls = [r.url for r in results]
    assert any("linkedin" in u for u in urls)


def test_instagram_singing_bowl_search():
    adapter = InstagramSearchAdapter()
    results = adapter.search("Singing Bowls")
    assert isinstance(results, list)
    assert len(results) > 0
    urls = [r.url for r in results]
    assert any("instagram" in u for u in urls)


def test_quick_discover_singing_bowls_route():
    client = app.test_client()
    response = client.post("/quick-discover-singing-bowls", data={"keyword": "Singing Bowls"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Discovered Real Buyers" in response.data or b"Singing Bowl buyer" in response.data

    recent = get_recent_buyers_records(limit=10)
    assert isinstance(recent, list)
    assert len(recent) > 0


def test_send_route_with_target_email():
    client = app.test_client()
    response = client.get("/send?target_email=purchasing@zenmeditationstore.com")
    assert response.status_code == 200
    assert b"purchasing@zenmeditationstore.com" in response.data
    assert b"Send Direct Email to Buyer" in response.data
