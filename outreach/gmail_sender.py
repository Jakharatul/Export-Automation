"""
Gmail Sender — email composition & dispatch (§6.5, §10.3).

Composes personalised outbound messages, attaches the company presentation,
and dispatches via Gmail SMTP.  Supports automatic reconnect on session
drop and configurable inter-send delay.
"""

import logging
import time
from email.message import EmailMessage
from typing import Any

from activity_logging.activity_logger import (
    filter_unsent,
    log_send,
    read_buyers,
    read_classified,
)
from config import (
    DEFAULT_BODY,
    DEFAULT_SUBJECT,
    GMAIL_EMAIL,
    MONITOR_CC_EMAIL,
    SEND_DELAY_SECONDS,
)
from outreach.attachment_handler import attach_presentation, validate_presentation
from outreach.gmail_auth import get_smtp_connection

logger = logging.getLogger(__name__)


def _compose_message(
    recipient_email: str,
    buyer_name: str,
    company_name: str,
    subject: str,
    body: str,
    sender_email: str,
    cc_email: str,
    attachment_path: str | None = None,
) -> EmailMessage:
    """Build a personalised ``EmailMessage`` for one recipient."""
    # Personalise body with available data
    personalised_body = body.format(
        buyer_name=buyer_name or "Valued Partner",
        company_name=company_name or "your company",
    )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender_email
    msg["To"] = recipient_email
    if cc_email:
        msg["Cc"] = cc_email
    msg.set_content(personalised_body)

    # Attach presentation if available
    if attachment_path:
        attach_presentation(msg, attachment_path)

    return msg


def _resolve_recipients(audience: str, allow_previously_sent: bool = False) -> list[dict[str, str]]:
    """Build the de-duplicated recipient list based on *audience*.

    *audience* is one of: ``"business"``, ``"individual"``, ``"all"``.
    Returns a list of dicts with at least ``email_address``.
    """
    if audience in ("business", "individual"):
        df = read_classified(audience)
        emails = set(df["email_address"].str.lower())
    else:
        # "all" — union of buyers.csv
        buyers = read_buyers()
        emails = set(buyers["email_address"].str.lower())

    if allow_previously_sent:
        target_emails = list(emails)
    else:
        # Remove already-sent (dedup across runs)
        target_emails = filter_unsent(list(emails))

    # Enrich with buyer data (name/company) from buyers.csv
    buyers = read_buyers()
    buyers_map: dict[str, dict[str, str]] = {}
    for _, row in buyers.iterrows():
        buyers_map[row["email_address"].lower()] = row.to_dict()

    recipients: list[dict[str, str]] = []
    for email in target_emails:
        rec = buyers_map.get(email, {"email_address": email})
        rec["email_address"] = email
        recipients.append(rec)

    return recipients


def send_test_email(
    recipient_email: str,
    subject: str | None = None,
    body: str | None = None,
    attachment_path: str | None = None,
    sender_email: str | None = None,
    sender_password: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Send a single test email directly to *recipient_email*."""
    subject = subject or DEFAULT_SUBJECT
    body = body or DEFAULT_BODY
    sender = sender_email or GMAIL_EMAIL

    if not recipient_email or "@" not in recipient_email:
        raise ValueError("Invalid recipient email address.")

    if attachment_path:
        validate_presentation(attachment_path)

    msg = _compose_message(
        recipient_email=recipient_email,
        buyer_name="Test User",
        company_name="Test Company",
        subject=f"[TEST] {subject}",
        body=body,
        sender_email=sender,
        cc_email="",
        attachment_path=attachment_path,
    )

    if dry_run:
        logger.info("[DRY-RUN] Test email would be sent to %s", recipient_email)
        log_send(recipient_email, "sent (test)")
        return {"success": True, "message": f"[DEMO MODE] Simulated test email to {recipient_email}"}

    server = get_smtp_connection(sender, sender_password)
    try:
        server.send_message(msg)
        log_send(recipient_email, "sent (test)")
        logger.info("✓ Test email sent to %s", recipient_email)
        return {"success": True, "message": f"Test email sent successfully to {recipient_email}!"}
    finally:
        try:
            server.quit()
        except Exception:
            pass


def send_campaign(
    subject: str | None = None,
    body: str | None = None,
    audience: str = "all",
    attachment_path: str | None = None,
    sender_email: str | None = None,
    sender_password: str | None = None,
    cc_email: str | None = None,
    delay: int | None = None,
    dry_run: bool = False,
    allow_previously_sent: bool = False,
) -> dict[str, Any]:
    """Execute a full send campaign (§10.3).

    Returns ``report_data`` dict with ``total``, ``success_count``,
    ``failed_count``, ``successful``, and ``failed`` lists.
    """
    subject = subject or DEFAULT_SUBJECT
    body = body or DEFAULT_BODY
    sender = sender_email or GMAIL_EMAIL
    cc = cc_email if cc_email is not None else MONITOR_CC_EMAIL
    send_delay = delay if delay is not None else SEND_DELAY_SECONDS

    report_data: dict[str, Any] = {
        "total": 0,
        "success_count": 0,
        "failed_count": 0,
        "successful": [],
        "failed": [],
    }

    # 1. Resolve recipients
    recipients = _resolve_recipients(audience, allow_previously_sent=allow_previously_sent)
    if not recipients:
        logger.warning("No unsent recipients for audience '%s'", audience)
        return report_data


    report_data["total"] = len(recipients)

    # 2. Validate attachment (halt before any sends if missing — §12)
    if attachment_path:
        validate_presentation(attachment_path)

    # 3. Connect (or mock)
    server = None
    if not dry_run:
        try:
            server = get_smtp_connection(sender, sender_password)
        except Exception as exc:
            logger.error("SMTP connection failed: %s", exc)
            for rec in recipients:
                report_data["failed_count"] += 1
                report_data["failed"].append({
                    "email": rec["email_address"],
                    "error": f"SMTP connection failed: {exc}",
                })
            return report_data

    # 4. Send loop
    for rec in recipients:
        email_addr = rec["email_address"]
        buyer_name = rec.get("buyer_name", "")
        company_name = rec.get("company_name", "")

        try:
            msg = _compose_message(
                recipient_email=email_addr,
                buyer_name=buyer_name,
                company_name=company_name,
                subject=subject,
                body=body,
                sender_email=sender,
                cc_email=cc,
                attachment_path=attachment_path,
            )

            if dry_run:
                logger.info("[DRY-RUN] Would send to %s", email_addr)
            else:
                # Attempt send; reconnect once on session drop (§6.5)
                try:
                    server.send_message(msg)  # type: ignore[union-attr]
                except Exception:
                    logger.warning("Session dropped, reconnecting…")
                    try:
                        server = get_smtp_connection(sender, sender_password)
                        server.send_message(msg)
                    except Exception as retry_exc:
                        raise retry_exc

            # Record success
            log_send(email_addr, "sent")
            report_data["success_count"] += 1
            report_data["successful"].append(email_addr)
            logger.info("✓ Sent to %s", email_addr)

        except Exception as exc:
            log_send(email_addr, "failed")
            report_data["failed_count"] += 1
            report_data["failed"].append({"email": email_addr, "error": str(exc)})
            logger.error("✗ Failed to send to %s: %s", email_addr, exc)

        # Inter-send delay (§9.4)
        if send_delay and not dry_run:
            time.sleep(send_delay)

    # 5. Cleanup
    if server:
        try:
            server.quit()
        except Exception:
            pass

    logger.info(
        "Campaign complete: %d total, %d sent, %d failed",
        report_data["total"],
        report_data["success_count"],
        report_data["failed_count"],
    )
    return report_data
