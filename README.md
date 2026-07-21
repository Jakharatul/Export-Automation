# EXPORT Automation Platform (Buyer Discovery + Automated Outreach)

A lightweight, script-driven pipeline and local Flask web app that automates buyer discovery and Gmail marketing outreach for a **Singing Bowls** export business.

---

## Features

- **Multi-Source Buyer Discovery**: Queries Google, Facebook, LinkedIn, Business Directories, and Company Contact Websites for Singing Bowls importers, wholesalers, and distributors.
- **Structured Data Extraction & Validation**: Extracts contact details into a unified schema, applying regex syntax validation, domain length checks, image extension false-positive filters, and disposable email rejection.
- **AI Email Classification**: Uses the Google Gemini API (`google-genai` SDK) to segment contacts into `business` vs `individual` target audiences.
- **Automated Gmail Outreach**: Dispatches personalized emails via Gmail SMTP with an automatically attached company presentation PDF/PPTX. Supports session reconnect, inter-send delay, and CC monitoring.
- **Cross-Run Duplicate Prevention**: Consults persistent send logs (`data/sent_log.csv`) before every send attempt to guarantee no buyer is emailed twice across multiple runs.
- **CLI & Web App**: Run as a command-line pipeline (`main.py`) or as an interactive Flask web application (`app.py`).
- **Dry-Run / Demo Mode**: Fully functional offline demo mode using bundled sample data (`sample_data/demo_buyers.csv`) requiring zero external accounts or credentials.

---

## Quick Start (Dry-Run / Demo Mode)

Run the full pipeline using bundled sample data without needing API keys or Gmail credentials:

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run CLI in dry-run mode
python main.py --dry-run --classify

# 3. Launch Flask web application
python app.py
# Open http://localhost:5000 in your browser
```

---

## Setup & Real Campaign Deployment

### 1. Environment Configuration
Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

`.env` configuration keys:
```env
# --- Gmail Credentials (SMTP) ---
GMAIL_EMAIL=your_gmail_address@gmail.com
GMAIL_APP_PASSWORD=abcd efgh ijkl mnop
MONITOR_CC_EMAIL=monitor@yourcompany.com

# --- Gemini API (AI classification) ---
GEMINI_API_KEY=your_gemini_api_key

# --- Run Configuration ---
SEARCH_KEYWORD=Singing Bowls
DAILY_SEND_LIMIT=100
SEND_DELAY_SECONDS=5
PRESENTATION_PATH=assets/company_presentation.pdf

# --- Web App ---
FLASK_SECRET_KEY=your_secret_key_here
PORT=5000
```

### 2. Gmail App Password Setup
Google requires an **App Password** for third-party SMTP sending:
1. Go to your Google Account settings (`https://myaccount.google.com/`).
2. Navigate to **Security** and enable **2-Step Verification** (if not already enabled).
3. Under **Security**, search for or select **App Passwords**.
4. Generate a new password under App name `EXPORT Automation`.
5. Copy the generated 16-character password into `GMAIL_APP_PASSWORD` in your `.env` file.

---

## Usage Instructions

### CLI Mode (`main.py`)

```bash
# Run real discovery & campaign
python main.py

# Run real discovery + AI classification + campaign
python main.py --classify

# Run dry-run demo pipeline (sample data + mock sending)
python main.py --dry-run --classify
```

### Web App Mode (`app.py`)

Launch the web app on `http://localhost:5000`:

```bash
python app.py
```

Web App Routes:
- `/`: Landing dashboard with real-time stats and pipeline overview.
- `/upload`: Upload lead CSV files or inspect current database size/counts.
- `/classify`: Deduplicate lead records and run Gemini AI classification (`business` / `individual`).
- `/send`: Compose subject/body, choose target audience segment, attach presentation, and launch campaign.
- `/report`: View sent/failed breakdown, success rate, and recipient details.
- `/settings`: Interactive form to configure Gmail credentials, templates, send delay, daily limits, and toggle Demo Mode.
- `/download-report`: Download campaign summary as a CSV file.

### Running Unit Tests

```bash
python -m pytest tests/ -v
```

---

## Repository Structure

```
export-automation/
├── main.py                          # CLI entry point
├── app.py                           # Flask web application entry point
├── config.py                        # System settings & environment configuration
├── search/                          # Multi-source discovery adapters
│   ├── base.py                      # SearchAdapter abstract base class & RawResult dataclass
│   ├── google_search.py             # Google web scraping search adapter
│   ├── facebook_search.py           # Facebook public page search adapter
│   ├── linkedin_search.py           # LinkedIn profile search adapter (Google dork proxy)
│   ├── directory_search.py          # Business directory adapter (Kompass/Europages)
│   └── website_search.py            # Company contact website search adapter
├── extraction/
│   └── data_extractor.py            # Normalizes raw scrapings into buyer records
├── validation/
│   └── email_validator.py           # Regex, image-ext, domain length & disposable domain validation
├── classification/
│   └── ai_classifier.py             # Gemini AI batch classifier (business vs. individual)
├── outreach/
│   ├── gmail_auth.py                # Gmail SMTP authentication & STARTTLS/SSL fallback
│   ├── gmail_sender.py              # Email composition, personalization, reconnect & dispatch
│   └── attachment_handler.py        # Presentation attachment handler (PDF/PPTX/DOCX)
├── activity_logging/                # Persistent data I/O layer
│   └── activity_logger.py           # Centralized reader/writer for CSV & JSON stores
├── reports/
│   └── report_generator.py          # Summary report generation & CSV exporter
├── templates/                       # Jinja2 HTML templates for Flask UI
│   ├── base.html
│   ├── index.html
│   ├── upload.html
│   ├── classify.html
│   ├── send.html
│   ├── report.html
│   └── settings.html
├── static/
│   └── style.css                    # Premium dark theme design system
├── assets/
│   └── company_presentation.pdf     # Company presentation attachment asset
├── data/                            # Persistent local CSV/JSON databases (git-ignored)
│   ├── buyers.csv
│   ├── business_emails.csv
│   ├── individual_emails.csv
│   ├── sent_log.csv
│   └── settings.json
├── sample_data/
│   └── demo_buyers.csv              # Fixture data for offline dry-run testing
└── tests/                           # Pytest unit tests
    ├── test_email_validator.py
    ├── test_data_extractor.py
    └── test_dedup.py
```

---

## Assumptions & Design Choices

1. **Package Name Collision (`activity_logging/`)**: The module for file logging was named `activity_logging` instead of `logging` to prevent shadowing Python's standard library `logging` module.
2. **Flat-File CSV Persistence**: Uses CSV files (`buyers.csv`, `sent_log.csv`, `business_emails.csv`, `individual_emails.csv`) and a single `settings.json` document for storage as requested for low operational overhead.
3. **Decoupled Classification**: AI classification into `business` vs `individual` is exposed as an optional, on-demand step (via `/classify` or `--classify` CLI flag) rather than blocking the default pipeline.
4. **Presentation File MIME Handling**: `attachment_handler.py` accepts any presentation format (.pdf, .pptx, .ppt, .docx) located at `PRESENTATION_PATH`, detecting MIME types dynamically.
5. **Dry-Run Default Fallbacks**: In dry-run mode or when `GEMINI_API_KEY` is missing, `ai_classifier.py` uses a local rule-based heuristic classifier so classification can be smoke-tested offline.
6. **Commercial Compliance Notice**: This MVP does not include automated unsubscribe management, opt-out handling, or GDPR/CAN-SPAM consent workflows. It should be used strictly in compliance with applicable local laws for B2B commercial outreach.
