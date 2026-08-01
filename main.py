#!/usr/bin/env python3
"""
CLI entry point — orchestrates:
    search → extract → validate → dedupe → send → log → report

Usage:
    python main.py                # Real mode (needs credentials)
    python main.py --dry-run      # Demo mode (no credentials needed)
    python main.py --classify     # Run AI classification after discovery
"""

import argparse
import logging
import sys
from pathlib import Path

# Ensure the project root is on sys.path so all imports resolve
sys.path.insert(0, str(Path(__file__).resolve().parent))

from activity_logging.activity_logger import (
    append_buyers,
    init_data_files,
    read_buyers,
    write_classified,
)
from classification.ai_classifier import classify_contacts
from config import (
    PRESENTATION_PATH,
    SEARCH_KEYWORD,
)
from extraction.data_extractor import extract_buyer_records
from outreach.gmail_sender import send_campaign
from reports.report_generator import build_report, print_report
from search.base import RawResult
from search.directory_search import DirectorySearchAdapter
from search.facebook_search import FacebookSearchAdapter
from search.google_search import GoogleSearchAdapter
from search.instagram_search import InstagramSearchAdapter
from search.linkedin_search import LinkedInSearchAdapter
from search.website_search import WebsiteSearchAdapter

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")

# ---------------------------------------------------------------------------
# Source adapters registry
# ---------------------------------------------------------------------------
ADAPTERS = [
    GoogleSearchAdapter(),
    FacebookSearchAdapter(),
    LinkedInSearchAdapter(),
    InstagramSearchAdapter(),
    DirectorySearchAdapter(),
    WebsiteSearchAdapter(),
]


def _load_demo_data() -> list[dict[str, str]]:
    """Load sample data for dry-run mode."""
    import pandas as pd
    from config import DEMO_BUYERS_CSV

    if not DEMO_BUYERS_CSV.exists():
        logger.error("Demo data file not found: %s", DEMO_BUYERS_CSV)
        sys.exit(1)

    df = pd.read_csv(DEMO_BUYERS_CSV, dtype=str).fillna("")
    records = df.to_dict(orient="records")
    logger.info("Loaded %d demo buyer(s) from %s", len(records), DEMO_BUYERS_CSV)
    return records


def run_discovery(keyword: str) -> list[dict[str, str]]:
    """Stage 1: search all adapters and extract normalised buyer records."""
    all_raw: list[dict] = []

    for adapter in ADAPTERS:
        logger.info("Querying %s …", adapter.name)
        try:
            raw_results = adapter.search(keyword)
            for r in raw_results:
                all_raw.append(r.to_dict())
            logger.info("  → %d raw result(s)", len(raw_results))
        except Exception as exc:
            logger.warning("  → %s adapter failed: %s", adapter.name, exc)

    logger.info("Total raw results from all sources: %d", len(all_raw))

    # Extract & normalise
    records = extract_buyer_records(all_raw)
    return records


def main() -> None:
    parser = argparse.ArgumentParser(
        description="EXPORT Automation — Buyer Discovery & Outreach Pipeline",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run the full pipeline with sample data and mocked sends (no credentials needed)",
    )
    parser.add_argument(
        "--classify",
        action="store_true",
        help="Run AI classification (business/individual) after discovery",
    )
    args = parser.parse_args()

    dry_run: bool = args.dry_run

    print("\n[+] EXPORT Automation Pipeline")
    print(f"   Mode: {'DRY-RUN (demo)' if dry_run else 'LIVE'}")
    print(f"   Keyword: {SEARCH_KEYWORD}")
    print()

    # Initialise data files
    init_data_files()

    # ── Stage 1: Discovery ──────────────────────────────────────────
    if dry_run:
        logger.info("=== Stage 1: Loading demo buyer data ===")
        records = _load_demo_data()
    else:
        logger.info("=== Stage 1: Buyer Discovery ===")
        records = run_discovery(SEARCH_KEYWORD)

    if not records:
        logger.warning("No buyer records discovered. Exiting.")
        sys.exit(0)

    # ── Stage 2: Persist discovered buyers ──────────────────────────
    logger.info("=== Stage 2: Persisting buyers ===")
    new_count = append_buyers(records)
    logger.info("New buyers added: %d (total in DB: %d)", new_count, len(read_buyers()))

    # ── Stage 3 (optional): AI Classification ───────────────────────
    if args.classify:
        logger.info("=== Stage 3: AI Classification ===")
        buyers_df = read_buyers()
        buyer_dicts = buyers_df.to_dict(orient="records")
        business, individual = classify_contacts(buyer_dicts, dry_run=dry_run)
        write_classified(business, individual)
        logger.info("Classified: %d business, %d individual", len(business), len(individual))

    # ── Stage 4: Send Campaign ──────────────────────────────────────
    logger.info("=== Stage 4: Email Campaign ===")
    report_data = send_campaign(
        audience="all",
        attachment_path=PRESENTATION_PATH,
        dry_run=dry_run,
    )

    # ── Stage 5: Report ─────────────────────────────────────────────
    logger.info("=== Stage 5: Report ===")
    full_report = build_report()
    # Merge campaign-specific data into the full report
    full_report.update({
        "total": report_data["total"],
        "success_count": report_data["success_count"],
        "failed_count": report_data["failed_count"],
        "successful": report_data["successful"],
        "failed": report_data["failed"],
    })
    print_report(full_report)

    print("[+] Pipeline complete.\n")


if __name__ == "__main__":
    main()
