"""
Report Generator — builds the run summary report (§6.8 / §7 report_data).

Provides both in-memory report data and CSV export capability.
"""

import csv
import io
import logging
from typing import Any

from activity_logging.activity_logger import get_sent_stats, read_buyers, read_sent_log

logger = logging.getLogger(__name__)


def build_report() -> dict[str, Any]:
    """Build a summary report from the current data files.

    Returns the ``report_data`` structure defined in §7.
    """
    sent_log = read_sent_log()
    stats = get_sent_stats()
    buyers = read_buyers()

    successful = (
        list(sent_log[sent_log["status"] == "sent"]["email_address"])
        if not sent_log.empty
        else []
    )
    failed_rows = (
        sent_log[sent_log["status"] == "failed"]
        if not sent_log.empty
        else sent_log
    )
    failed = [
        {"email": row["email_address"], "error": "send failed"}
        for _, row in failed_rows.iterrows()
    ]

    report_data: dict[str, Any] = {
        "total": stats["total"],
        "success_count": stats["success"],
        "failed_count": stats["failed"],
        "success_rate": stats["rate"],
        "successful": successful,
        "failed": failed,
        "total_buyers": len(buyers),
    }
    return report_data


def report_to_csv(report_data: dict[str, Any]) -> str:
    """Serialize *report_data* as a CSV string for download."""
    output = io.StringIO()
    writer = csv.writer(output)

    # Summary section
    writer.writerow(["== Campaign Summary =="])
    writer.writerow(["Total Sends", report_data.get("total", 0)])
    writer.writerow(["Successful", report_data.get("success_count", 0)])
    writer.writerow(["Failed", report_data.get("failed_count", 0)])
    writer.writerow(["Success Rate (%)", report_data.get("success_rate", 0)])
    writer.writerow([])

    # Successful sends
    writer.writerow(["== Successful Sends =="])
    writer.writerow(["Email Address"])
    for email in report_data.get("successful", []):
        writer.writerow([email])
    writer.writerow([])

    # Failed sends
    writer.writerow(["== Failed Sends =="])
    writer.writerow(["Email Address", "Error"])
    for item in report_data.get("failed", []):
        writer.writerow([item.get("email", ""), item.get("error", "")])

    return output.getvalue()


def print_report(report_data: dict[str, Any]) -> None:
    """Pretty-print a report to the console (for CLI mode)."""
    print("\n" + "=" * 60)
    print("  EXPORT AUTOMATION — CAMPAIGN REPORT")
    print("=" * 60)
    print(f"  Total Buyers Discovered : {report_data.get('total_buyers', 'N/A')}")
    print(f"  Total Sends Attempted   : {report_data['total']}")
    print(f"  Successful              : {report_data['success_count']}")
    print(f"  Failed                  : {report_data['failed_count']}")
    rate = report_data.get("success_rate", 0)
    print(f"  Success Rate            : {rate}%")

    if report_data.get("successful"):
        print("\n  Successful Recipients:")
        for email in report_data["successful"]:
            print(f"    [OK] {email}")

    if report_data.get("failed"):
        print("\n  Failed Recipients:")
        for item in report_data["failed"]:
            print(f"    [FAIL] {item['email']} - {item.get('error', 'unknown')}")

    print("=" * 60 + "\n")
