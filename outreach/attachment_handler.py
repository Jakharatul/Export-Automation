"""
Presentation attachment handler (§6.6).

Loads the company presentation from ``PRESENTATION_PATH``, detects its
MIME type based on file extension, and attaches it to an ``EmailMessage``.
Accepts any extension (pdf/pptx/ppt/docx/etc.) so it isn't hardcoded to
one format.
"""

import logging
import mimetypes
from email.message import EmailMessage
from pathlib import Path

from config import PRESENTATION_PATH

logger = logging.getLogger(__name__)

# Fallback MIME mappings for common presentation formats
_MIME_OVERRIDES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ppt": "application/vnd.ms-powerpoint",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def validate_presentation(path: str | None = None) -> Path:
    """Validate that the presentation file exists and return its ``Path``.

    Raises ``FileNotFoundError`` if the file is missing (§12: halt before
    any sends are attempted).
    """
    fpath = Path(path or PRESENTATION_PATH)
    if not fpath.exists():
        raise FileNotFoundError(
            f"Presentation file not found at '{fpath}'. "
            "Check PRESENTATION_PATH in .env or place the file in assets/."
        )
    return fpath


def attach_presentation(
    msg: EmailMessage,
    path: str | None = None,
) -> EmailMessage:
    """Attach the company presentation to *msg* and return it.

    Reads the file once and attaches it with the correct MIME type and
    a consistent filename so recipients' mail clients display it properly.
    """
    fpath = validate_presentation(path)
    suffix = fpath.suffix.lower()

    # Determine MIME type
    mime = _MIME_OVERRIDES.get(suffix)
    if not mime:
        mime, _ = mimetypes.guess_type(str(fpath))
    if not mime:
        mime = "application/octet-stream"

    maintype, subtype = mime.split("/", 1)

    data = fpath.read_bytes()
    msg.add_attachment(
        data,
        maintype=maintype,
        subtype=subtype,
        filename=fpath.name,
    )
    logger.debug("Attached %s (%s, %d bytes)", fpath.name, mime, len(data))
    return msg
