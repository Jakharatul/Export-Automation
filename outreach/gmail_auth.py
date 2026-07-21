"""
Gmail SMTP authentication handler (§6.5 / §9).

Uses an App Password (never the primary account password) to authenticate
with Gmail's SMTP servers. Supports both STARTTLS (port 587) and SSL (465).
"""

import logging
import smtplib

from config import (
    GMAIL_APP_PASSWORD,
    GMAIL_EMAIL,
    SMTP_HOST,
    SMTP_PORT_SSL,
    SMTP_PORT_STARTTLS,
)

logger = logging.getLogger(__name__)


def get_smtp_connection(
    email: str | None = None,
    password: str | None = None,
) -> smtplib.SMTP:
    """Create and authenticate an SMTP connection to Gmail.

    Parameters
    ----------
    email : str, optional
        Override ``GMAIL_EMAIL`` from config.
    password : str, optional
        Override ``GMAIL_APP_PASSWORD`` from config.

    Returns
    -------
    smtplib.SMTP
        An authenticated, ready-to-send SMTP session.
    """
    sender_email = email or GMAIL_EMAIL
    sender_pass = password or GMAIL_APP_PASSWORD

    if not sender_email or not sender_pass:
        raise ValueError(
            "Gmail credentials not configured. "
            "Set GMAIL_EMAIL and GMAIL_APP_PASSWORD in .env"
        )

    try:
        # Prefer STARTTLS (port 587)
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT_STARTTLS, timeout=30)
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(sender_email, sender_pass)
        logger.info("SMTP connection established (STARTTLS:%d)", SMTP_PORT_STARTTLS)
        return server
    except Exception as exc:
        logger.warning("STARTTLS failed (%s), falling back to SSL:%d", exc, SMTP_PORT_SSL)
        try:
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT_SSL, timeout=30)
            server.login(sender_email, sender_pass)
            logger.info("SMTP connection established (SSL:%d)", SMTP_PORT_SSL)
            return server  # type: ignore[return-value]
        except Exception as exc2:
            logger.error("Both SMTP methods failed: %s", exc2)
            raise
