"""
Activity Logger — single point of truth for all CSV / JSON file I/O.

Every other module reads and writes persistent data through this module so
file schemas, paths, and locking stay consistent in one place.
"""

import csv
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from config import (
    BASE_DIR,
    BUYERS_CSV,
    BUSINESS_EMAILS_CSV,
    DATA_DIR,
    INDIVIDUAL_EMAILS_CSV,
    SENT_LOG_CSV,
    SETTINGS_JSON,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CSV column schemas
# ---------------------------------------------------------------------------
BUYERS_COLUMNS = [
    "email_address",
    "buyer_name",
    "company_name",
    "website",
    "country",
    "source_platform",
]

SENT_LOG_COLUMNS = [
    "email_address",
    "status",
    "timestamp",
]

CLASSIFIED_COLUMNS = [
    "email_address",
]

# ---------------------------------------------------------------------------
# Default settings
# ---------------------------------------------------------------------------
DEFAULT_SETTINGS: dict[str, Any] = {
    "email": "",
    "app_password": "",
    "default_subject": "Premium Singing Bowls — Export Partnership Opportunity",
    "default_body": (
        "Dear {buyer_name},\n\n"
        "We are a leading exporter of handcrafted Singing Bowls, and we believe "
        "there is a strong opportunity for collaboration with {company_name}.\n\n"
        "Please find our company presentation attached for your review. "
        "We would love to discuss how we can support your product range.\n\n"
        "Looking forward to hearing from you.\n\n"
        "Best regards,\n"
        "Export Sales Team"
    ),
    "delay": 5,
    "auto_classify": False,
    "remove_duplicates": True,
    "daily_send_limit": 100,
    "demo_mode": False,
}


# ===================================================================
# Initialisation helpers
# ===================================================================

def _ensure_csv(path: Path, columns: list[str]) -> None:
    """Create *path* with a header row if it doesn't already exist."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        template = BASE_DIR / "data" / path.name
        is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
        if is_serverless and template.exists() and template.resolve() != path.resolve():
            import shutil
            shutil.copy(template, path)
            logger.info("Copied template data from %s to %s", template, path)
        else:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(columns)
            logger.info("Initialised %s", path)


def init_data_files() -> None:
    """Ensure every data file exists with the correct header row."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    _ensure_csv(BUYERS_CSV, BUYERS_COLUMNS)
    _ensure_csv(SENT_LOG_CSV, SENT_LOG_COLUMNS)
    _ensure_csv(BUSINESS_EMAILS_CSV, CLASSIFIED_COLUMNS)
    _ensure_csv(INDIVIDUAL_EMAILS_CSV, CLASSIFIED_COLUMNS)

    if not SETTINGS_JSON.exists():
        template_settings = BASE_DIR / "data" / "settings.json"
        is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
        if is_serverless and template_settings.exists() and template_settings.resolve() != SETTINGS_JSON.resolve():
            import shutil
            shutil.copy(template_settings, SETTINGS_JSON)
        else:
            save_settings(DEFAULT_SETTINGS)
        logger.info("Initialised %s", SETTINGS_JSON)


# ===================================================================
# Buyers CSV
# ===================================================================

def read_buyers() -> pd.DataFrame:
    """Return the full buyers dataset (may be empty)."""
    init_data_files()
    return pd.read_csv(BUYERS_CSV, dtype=str).fillna("")


def append_buyers(records: list[dict[str, str]]) -> int:
    """Append *records* to ``buyers.csv``, skipping emails already present.

    Returns the number of **new** rows actually written.
    """
    init_data_files()
    existing = read_buyers()
    existing_emails = set(existing["email_address"].str.lower())

    new_rows: list[dict[str, str]] = []
    for rec in records:
        email = rec.get("email_address", "").lower().strip()
        if email and email not in existing_emails:
            existing_emails.add(email)
            new_rows.append(
                {col: rec.get(col, "") for col in BUYERS_COLUMNS}
            )

    if new_rows:
        pd.DataFrame(new_rows, columns=BUYERS_COLUMNS).to_csv(
            BUYERS_CSV, mode="a", header=False, index=False
        )
        logger.info("Appended %d new buyer(s) to %s", len(new_rows), BUYERS_CSV)

    return len(new_rows)


# ===================================================================
# Sent‑log CSV
# ===================================================================

def read_sent_log() -> pd.DataFrame:
    """Return the full send-history log."""
    init_data_files()
    return pd.read_csv(SENT_LOG_CSV, dtype=str).fillna("")


def get_sent_emails() -> set[str]:
    """Return the set of email addresses that have been sent to (any status)."""
    log = read_sent_log()
    if log.empty:
        return set()
    return set(log["email_address"].str.lower())


def log_send(email_address: str, status: str) -> None:
    """Append a single send-attempt record."""
    init_data_files()
    ts = datetime.now(timezone.utc).isoformat()
    with open(SENT_LOG_CSV, "a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow([email_address.lower().strip(), status, ts])


def reset_sent_log() -> None:
    """Clear all send logs and reinitialise the sent log file with header."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(SENT_LOG_CSV, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(SENT_LOG_COLUMNS)
    logger.info("Reset send log at %s", SENT_LOG_CSV)



# ===================================================================
# Classification CSVs
# ===================================================================

def read_classified(label: str) -> pd.DataFrame:
    """Read the business or individual emails CSV.

    *label* must be ``"business"`` or ``"individual"``.
    """
    path = BUSINESS_EMAILS_CSV if label == "business" else INDIVIDUAL_EMAILS_CSV
    init_data_files()
    return pd.read_csv(path, dtype=str).fillna("")


def write_classified(business: list[str], individual: list[str]) -> None:
    """Overwrite the classification CSVs with the provided lists."""
    init_data_files()
    pd.DataFrame({"email_address": business}).to_csv(
        BUSINESS_EMAILS_CSV, index=False
    )
    pd.DataFrame({"email_address": individual}).to_csv(
        INDIVIDUAL_EMAILS_CSV, index=False
    )
    logger.info(
        "Classification written: %d business, %d individual",
        len(business),
        len(individual),
    )


# ===================================================================
# Settings JSON
# ===================================================================

def load_settings() -> dict[str, Any]:
    """Load settings from disk, falling back to defaults for missing keys."""
    init_data_files()
    try:
        with open(SETTINGS_JSON, "r", encoding="utf-8") as fh:
            stored = json.load(fh)
    except (json.JSONDecodeError, FileNotFoundError):
        stored = {}
    merged = {**DEFAULT_SETTINGS, **stored}
    return merged


def save_settings(settings: dict[str, Any]) -> None:
    """Persist *settings* to disk."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_JSON, "w", encoding="utf-8") as fh:
        json.dump(settings, fh, indent=2)
    logger.info("Settings saved to %s", SETTINGS_JSON)


# ===================================================================
# Convenience: duplicate check
# ===================================================================

def filter_unsent(emails: list[str]) -> list[str]:
    """Return only those emails that have NOT been sent to before."""
    sent = get_sent_emails()
    return [e for e in emails if e.lower().strip() not in sent]


# ===================================================================
# Stats helpers (for dashboard / upload page)
# ===================================================================

def get_buyers_stats() -> dict[str, Any]:
    """Return summary statistics for the buyers dataset."""
    init_data_files()
    df = read_buyers()
    stat: dict[str, Any] = {
        "count": len(df),
        "size_bytes": os.path.getsize(BUYERS_CSV) if BUYERS_CSV.exists() else 0,
        "last_modified": (
            datetime.fromtimestamp(os.path.getmtime(BUYERS_CSV)).isoformat()
            if BUYERS_CSV.exists()
            else None
        ),
    }
    return stat


def get_sent_stats() -> dict[str, Any]:
    """Return summary statistics for the send log."""
    init_data_files()
    df = read_sent_log()
    total = len(df)
    success = len(df[df["status"] == "sent"]) if total else 0
    failed = len(df[df["status"] == "failed"]) if total else 0
    return {
        "total": total,
        "success": success,
        "failed": failed,
        "rate": round(success / total * 100, 1) if total else 0.0,
    }


def get_audience_counts() -> dict[str, dict[str, int]]:
    """Return count breakdown (total, unsent, sent) for all, business, and individual audiences."""
    sent_emails = get_sent_emails()
    buyers_df = read_buyers()
    all_emails = set(buyers_df["email_address"].str.lower()) if not buyers_df.empty else set()

    biz_df = read_classified("business")
    biz_emails = set(biz_df["email_address"].str.lower()) if not biz_df.empty else set()

    ind_df = read_classified("individual")
    ind_emails = set(ind_df["email_address"].str.lower()) if not ind_df.empty else set()

    def calc_stats(emails_set: set[str]) -> dict[str, int]:
        total = len(emails_set)
        sent = len(emails_set.intersection(sent_emails))
        unsent = total - sent
        return {"total": total, "unsent": unsent, "sent": sent}

    return {
        "all": calc_stats(all_emails),
        "business": calc_stats(biz_emails),
        "individual": calc_stats(ind_emails),
    }


def get_buyers_by_platform_stats() -> dict[str, int]:
    """Return a dict mapping each source_platform to its buyer count."""
    df = read_buyers()
    if df.empty:
        return {}
    counts = df["source_platform"].value_counts().to_dict()
    # Normalise keys to title-case for display consistency
    return {str(k).strip().title() if k else "Unknown": int(v) for k, v in counts.items()}


def buyers_to_csv(platform_filter: str | None = None) -> str:
    """Return the buyers dataset as a CSV string.

    If *platform_filter* is provided (e.g. ``"LinkedIn"``), only rows with that
    ``source_platform`` are included.  Pass ``None`` or ``"all"`` for everything.
    """
    import io

    df = read_buyers()
    if platform_filter and platform_filter.lower() != "all":
        mask = df["source_platform"].str.lower() == platform_filter.lower()
        df = df[mask]

    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def get_recent_buyers_records(limit: int = 15) -> list[dict[str, Any]]:
    """Return recent buyer records formatted as dicts, including sent status."""
    df = read_buyers()
    if df.empty:
        return []
    sent_set = get_sent_emails()
    # Take the last `limit` records (most recently added)
    recent_df = df.tail(limit).iloc[::-1]
    records = recent_df.to_dict(orient="records")
    for r in records:
        email = str(r.get("email_address", "")).lower().strip()
        r["is_sent"] = email in sent_set
    return records



