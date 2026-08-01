"""
Central configuration for the EXPORT Automation Platform.
Reads from environment variables (via .env) with sensible defaults.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the project root
load_dotenv(Path(__file__).resolve().parent / ".env")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"

# Check if environment is read-only or Vercel serverless
if os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
    import tempfile
    DATA_DIR = Path(tempfile.gettempdir()) / "export_automation_data"
else:
    DATA_DIR = BASE_DIR / "data"

try:
    DATA_DIR.mkdir(exist_ok=True, parents=True)
except Exception:
    import tempfile
    DATA_DIR = Path(tempfile.gettempdir()) / "export_automation_data"
    DATA_DIR.mkdir(exist_ok=True, parents=True)

# ---------------------------------------------------------------------------
# Gmail / SMTP
# ---------------------------------------------------------------------------
GMAIL_EMAIL = os.getenv("GMAIL_EMAIL", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
MONITOR_CC_EMAIL = os.getenv("MONITOR_CC_EMAIL", "")

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT_STARTTLS = 587
SMTP_PORT_SSL = 465

# ---------------------------------------------------------------------------
# Gemini API
# ---------------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# ---------------------------------------------------------------------------
# Search / Discovery
# ---------------------------------------------------------------------------
SEARCH_KEYWORD = os.getenv("SEARCH_KEYWORD", "Singing Bowls")

# Intent qualifiers appended to the keyword when querying sources
BUYER_INTENT_QUALIFIERS = [
    "buyer",
    "wholesale",
    "importer",
    "distributor",
    "retailer",
    "meditation store",
    "sound healing shop",
    "yoga studio supplier",
    "handicraft buyer",
]

# Sources to query (match adapter names in search/)
ENABLED_SOURCES = [
    "google",
    "facebook",
    "linkedin",
    "instagram",
    "directory",
    "website",
]

# Maximum results per source adapter (soft cap — adapters may return fewer)
MAX_RESULTS_PER_SOURCE = 20

# ---------------------------------------------------------------------------
# Outreach
# ---------------------------------------------------------------------------
DAILY_SEND_LIMIT = int(os.getenv("DAILY_SEND_LIMIT", "100"))
SEND_DELAY_SECONDS = int(os.getenv("SEND_DELAY_SECONDS", "5"))
PRESENTATION_PATH = os.getenv(
    "PRESENTATION_PATH",
    str(ASSETS_DIR / "company_presentation.pdf"),
)

# Default email template
DEFAULT_SUBJECT = "Premium Singing Bowls — Export Partnership Opportunity"
DEFAULT_BODY = (
    "Dear {buyer_name},\n\n"
    "We are a leading exporter of handcrafted Singing Bowls, and we believe "
    "there is a strong opportunity for collaboration with {company_name}.\n\n"
    "Please find our company presentation attached for your review. "
    "We would love to discuss how we can support your product range.\n\n"
    "Looking forward to hearing from you.\n\n"
    "Best regards,\n"
    "Export Sales Team"
)

# ---------------------------------------------------------------------------
# Flask / Web App
# ---------------------------------------------------------------------------
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "change-me-in-production")
PORT = int(os.getenv("PORT", "5000"))

# ---------------------------------------------------------------------------
# File paths (CSV / JSON stores)
# ---------------------------------------------------------------------------
BUYERS_CSV = DATA_DIR / "buyers.csv"
BUSINESS_EMAILS_CSV = DATA_DIR / "business_emails.csv"
INDIVIDUAL_EMAILS_CSV = DATA_DIR / "individual_emails.csv"
SENT_LOG_CSV = DATA_DIR / "sent_log.csv"
SETTINGS_JSON = DATA_DIR / "settings.json"

# ---------------------------------------------------------------------------
# Demo / dry-run
# ---------------------------------------------------------------------------
DEMO_BUYERS_CSV = SAMPLE_DATA_DIR / "demo_buyers.csv"

# ---------------------------------------------------------------------------
# Blocklist — domains/URLs to skip during scraping
# ---------------------------------------------------------------------------
SOURCE_BLOCKLIST = [
    "google.com",
    "googleapis.com",
    "youtube.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
]
