#!/usr/bin/env python3
"""
Flask entry point — registers all web routes (§8).

Routes are thin controllers over the shared underlying modules.
"""

import io
import logging
import sys
from pathlib import Path

# Ensure the project root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from activity_logging.activity_logger import (
    append_buyers,
    buyers_to_csv,
    get_audience_counts,
    get_buyers_by_platform_stats,
    get_buyers_stats,
    get_recent_buyers_records,
    get_sent_stats,
    init_data_files,
    load_settings,
    read_buyers,
    reset_sent_log,
    save_settings,
    write_classified,
)
from classification.ai_classifier import classify_contacts
from config import FLASK_SECRET_KEY, PORT, PRESENTATION_PATH
from outreach.gmail_sender import send_campaign, send_test_email
from reports.report_generator import build_report, report_to_csv

# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("app")

app = Flask(__name__)
app.secret_key = FLASK_SECRET_KEY

# Store the latest campaign report in-memory (rebuilt each run)
_latest_report: dict | None = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.before_request
def _ensure_data():
    """Ensure data files exist before every request."""
    init_data_files()


# ── Dashboard ──────────────────────────────────────────────────────

@app.route("/")
def index():
    """Landing dashboard — summarises recipients, campaigns, delivery stats."""
    buyers_stats = get_buyers_stats()
    sent_stats = get_sent_stats()
    settings = load_settings()
    platform_stats = get_buyers_by_platform_stats()
    recent_buyers = get_recent_buyers_records(limit=15)
    return render_template(
        "index.html",
        buyers=buyers_stats,
        sent=sent_stats,
        settings=settings,
        platform_stats=platform_stats,
        recent_buyers=recent_buyers,
    )


@app.route("/quick-discover-singing-bowls", methods=["POST"])
def quick_discover_singing_bowls():
    """1-Click Discovery of real Singing Bowl buyers across Google, LinkedIn, and Instagram."""
    from extraction.data_extractor import extract_buyer_records
    from search.google_search import GoogleSearchAdapter
    from search.linkedin_search import LinkedInSearchAdapter
    from search.instagram_search import InstagramSearchAdapter

    keyword = request.form.get("keyword", "Singing Bowls").strip() or "Singing Bowls"
    adapters = [GoogleSearchAdapter(), LinkedInSearchAdapter(), InstagramSearchAdapter()]

    all_raw: list[dict] = []
    for adapter in adapters:
        try:
            raw_results = adapter.search(keyword)
            for r in raw_results:
                all_raw.append(r.to_dict())
        except Exception as exc:
            logger.warning("Quick discovery failed for %s: %s", adapter.name, exc)

    records = extract_buyer_records(all_raw)
    if records:
        new_count = append_buyers(records)
        flash(
            f"🥣 Discovered {len(records)} real Singing Bowl buyer records! ({new_count} new added to database)",
            "success",
        )
    else:
        flash("No new Singing Bowl buyer records found. Please try again.", "info")

    return redirect(url_for("index"))



# ── Upload ─────────────────────────────────────────────────────────

@app.route("/upload", methods=["GET", "POST"])
def upload():
    """Upload a CSV of leads, or view current database stats."""
    if request.method == "POST":
        file = request.files.get("csv_file")
        if not file or not file.filename:
            flash("No file selected.", "error")
            return redirect(url_for("upload"))

        if not file.filename.lower().endswith(".csv"):
            flash("Please upload a .csv file.", "error")
            return redirect(url_for("upload"))

        import pandas as pd
        try:
            df = pd.read_csv(file, dtype=str).fillna("")
            # Normalise column names (handle common variations)
            col_map = {}
            for col in df.columns:
                lc = col.strip().lower().replace(" ", "_")
                if "email" in lc:
                    col_map[col] = "email_address"
                elif "buyer" in lc and "name" in lc:
                    col_map[col] = "buyer_name"
                elif "company" in lc:
                    col_map[col] = "company_name"
                elif "website" in lc or "url" in lc:
                    col_map[col] = "website"
                elif "country" in lc:
                    col_map[col] = "country"
                elif "source" in lc or "platform" in lc:
                    col_map[col] = "source_platform"
            df = df.rename(columns=col_map)

            if "email_address" not in df.columns:
                flash("CSV must contain an 'email' or 'email_address' column.", "error")
                return redirect(url_for("upload"))

            records = df.to_dict(orient="records")
            new_count = append_buyers(records)
            flash(f"Uploaded {len(records)} record(s) — {new_count} new buyer(s) added.", "success")
        except Exception as exc:
            flash(f"Error processing CSV: {exc}", "error")

        return redirect(url_for("upload"))

    stats = get_buyers_stats()
    return render_template("upload.html", stats=stats)


# ── Sample Data Routes ─────────────────────────────────────────────

@app.route("/download-sample-csv")
def download_sample_csv():
    """Stream sample buyers CSV for download."""
    from config import DEMO_BUYERS_CSV
    if not DEMO_BUYERS_CSV.exists():
        flash("Sample data file not found.", "error")
        return redirect(url_for("upload"))
    with open(DEMO_BUYERS_CSV, "r", encoding="utf-8") as fh:
        csv_data = fh.read()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=sample_buyers.csv"},
    )


@app.route("/load-sample-data", methods=["POST"])
def load_sample_data():
    """Load sample buyers into buyers.csv."""
    import pandas as pd
    from config import DEMO_BUYERS_CSV
    if not DEMO_BUYERS_CSV.exists():
        flash("Sample data file not found.", "error")
        return redirect(url_for("upload"))
    try:
        df = pd.read_csv(DEMO_BUYERS_CSV, dtype=str).fillna("")
        records = df.to_dict(orient="records")
        new_count = append_buyers(records)
        flash(f"Loaded {len(records)} sample records — {new_count} new buyer(s) added.", "success")
    except Exception as exc:
        flash(f"Failed to load sample data: {exc}", "error")
    return redirect(url_for("upload"))


@app.route("/reset-sent-history", methods=["POST"])
def reset_sent_history():
    """Reset campaign send log history."""
    try:
        reset_sent_log()
        flash("Sent log history cleared successfully.", "success")
    except Exception as exc:
        flash(f"Failed to reset sent history: {exc}", "error")
    return redirect(request.referrer or url_for("send"))


# ── Classify ───────────────────────────────────────────────────────

@app.route("/classify", methods=["GET", "POST"])
def classify():
    """Deduplicate contacts and run AI classification."""
    settings = load_settings()
    buyers_df = read_buyers()
    total = len(buyers_df)

    if request.method == "POST":
        dry_run = settings.get("demo_mode", False)
        buyer_dicts = buyers_df.to_dict(orient="records")

        try:
            business, individual = classify_contacts(buyer_dicts, dry_run=dry_run)
            write_classified(business, individual)
            flash(
                f"Classification complete: {len(business)} business, "
                f"{len(individual)} individual.",
                "success",
            )
        except Exception as exc:
            flash(f"Classification failed: {exc}", "error")

        return redirect(url_for("classify"))

    # Read current classification counts
    from activity_logging.activity_logger import read_classified
    biz = read_classified("business")
    ind = read_classified("individual")

    return render_template(
        "classify.html",
        total=total,
        business_count=len(biz),
        individual_count=len(ind),
    )


# ── Send ───────────────────────────────────────────────────────────

@app.route("/send", methods=["GET", "POST"])
def send():
    """Compose subject/body, choose audience, launch the campaign or send test email."""
    global _latest_report
    settings = load_settings()
    target_email = request.args.get("target_email", "").strip()

    if request.method == "POST":
        action = request.form.get("action", "campaign")
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()
        dry_run = settings.get("demo_mode", False)

        if not subject:
            flash("Subject line is required.", "error")
            return redirect(url_for("send"))

        if action == "test":
            test_recipient = request.form.get("test_recipient", "").strip()
            if not test_recipient:
                flash("Please specify a test recipient email address.", "error")
                return redirect(url_for("send"))

            try:
                result = send_test_email(
                    recipient_email=test_recipient,
                    subject=subject,
                    body=body,
                    attachment_path=PRESENTATION_PATH,
                    sender_email=settings.get("email") or None,
                    sender_password=settings.get("app_password") or None,
                    dry_run=dry_run,
                )
                flash(result["message"], "success")
            except Exception as exc:
                flash(f"Test email failed: {exc}", "error")

            return redirect(url_for("send"))

        else:
            audience = request.form.get("audience", "all")
            allow_previously_sent = "allow_previously_sent" in request.form

            try:
                report_data = send_campaign(
                    subject=subject,
                    body=body,
                    audience=audience,
                    attachment_path=PRESENTATION_PATH,
                    sender_email=settings.get("email") or None,
                    sender_password=settings.get("app_password") or None,
                    delay=settings.get("delay", 5),
                    dry_run=dry_run,
                    allow_previously_sent=allow_previously_sent,
                )
                _latest_report = report_data
                if report_data["total"] == 0:
                    flash(
                        "No unsent recipients found for this audience. "
                        "To re-send to contacts, check 'Include previously emailed contacts' or click 'Reset Sent History'.",
                        "info",
                    )
                else:
                    flash(
                        f"Campaign complete: {report_data['success_count']} sent, "
                        f"{report_data['failed_count']} failed.",
                        "success" if report_data["failed_count"] == 0 else "error",
                    )
            except Exception as exc:
                flash(f"Campaign failed: {exc}", "error")

            return redirect(url_for("send"))

    audience_stats = get_audience_counts()
    return render_template("send.html", settings=settings, audience_stats=audience_stats, target_email=target_email)



# ── Report ─────────────────────────────────────────────────────────

@app.route("/report")
def report():
    """View campaign report."""
    report_data = build_report()
    return render_template("report.html", report=report_data)


# ── Download Report ────────────────────────────────────────────────

@app.route("/download-report")
def download_report():
    """Stream the current campaign report as a downloadable CSV."""
    report_data = build_report()
    csv_content = report_to_csv(report_data)
    return Response(
        csv_content,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=campaign_report.csv"},
    )


# ── Settings ───────────────────────────────────────────────────────

@app.route("/settings", methods=["GET", "POST"])
def settings():
    """Configure Gmail credentials, default subject/body, send delay, etc."""
    if request.method == "POST":
        new_settings = {
            "email": request.form.get("email", "").strip(),
            "app_password": request.form.get("app_password", "").strip(),
            "default_subject": request.form.get("default_subject", "").strip(),
            "default_body": request.form.get("default_body", "").strip(),
            "delay": int(request.form.get("delay", "5")),
            "auto_classify": "auto_classify" in request.form,
            "remove_duplicates": "remove_duplicates" in request.form,
            "daily_send_limit": int(request.form.get("daily_send_limit", "100")),
            "demo_mode": "demo_mode" in request.form,
        }
        save_settings(new_settings)
        flash("Settings saved.", "success")
        return redirect(url_for("settings"))

    current = load_settings()
    return render_template("settings.html", settings=current)


@app.route("/test-smtp", methods=["POST"])
def test_smtp():
    """Test SMTP connection credentials."""
    settings = load_settings()
    sender_email = settings.get("email")
    sender_password = settings.get("app_password")
    if not sender_email or not sender_password:
        flash("Please enter and save your Gmail Email and App Password before testing.", "error")
        return redirect(url_for("settings"))
    try:
        from outreach.gmail_auth import get_smtp_connection
        server = get_smtp_connection(sender_email, sender_password)
        server.quit()
        flash(f"✓ SMTP connection established successfully for {sender_email}!", "success")
    except Exception as exc:
        flash(f"✗ SMTP Connection failed: {exc}", "error")
    return redirect(url_for("settings"))



# ── Discovery ──────────────────────────────────────────────────────

@app.route("/discovery", methods=["GET", "POST"])
def discovery():
    """Live buyer discovery — search across LinkedIn, Google, Instagram etc."""
    from extraction.data_extractor import extract_buyer_records
    from search.directory_search import DirectorySearchAdapter
    from search.facebook_search import FacebookSearchAdapter
    from search.google_search import GoogleSearchAdapter
    from search.instagram_search import InstagramSearchAdapter
    from search.linkedin_search import LinkedInSearchAdapter
    from search.website_search import WebsiteSearchAdapter

    ADAPTER_MAP = {
        "google": GoogleSearchAdapter(),
        "linkedin": LinkedInSearchAdapter(),
        "instagram": InstagramSearchAdapter(),
        "facebook": FacebookSearchAdapter(),
        "directory": DirectorySearchAdapter(),
        "website": WebsiteSearchAdapter(),
    }

    discovered: list[dict] = []
    keyword = ""
    selected_platforms: list[str] = []

    if request.method == "POST":
        keyword = request.form.get("keyword", "").strip()
        selected_platforms = request.form.getlist("platforms")

        if not keyword:
            flash("Please enter a search keyword.", "error")
            return redirect(url_for("discovery"))

        if not selected_platforms:
            selected_platforms = list(ADAPTER_MAP.keys())

        all_raw: list[dict] = []
        for platform_key in selected_platforms:
            adapter = ADAPTER_MAP.get(platform_key)
            if not adapter:
                continue
            try:
                raw_results = adapter.search(keyword)
                for r in raw_results:
                    all_raw.append(r.to_dict())
            except Exception as exc:
                flash(f"{adapter.name} search failed: {exc}", "error")

        # Extract & normalise buyer records
        records = extract_buyer_records(all_raw)

        if records:
            new_count = append_buyers(records)
            flash(
                f"Discovery complete: {len(records)} buyer(s) found, {new_count} new added to database.",
                "success",
            )
            discovered = records
        else:
            flash(
                "No buyer records found. Try different keywords or platforms.",
                "info",
            )

    platform_stats = get_buyers_by_platform_stats()
    return render_template(
        "discovery.html",
        discovered=discovered,
        keyword=keyword,
        selected_platforms=selected_platforms,
        platform_stats=platform_stats,
    )


# ── Download Buyers CSV ────────────────────────────────────────────

@app.route("/download-buyers-csv")
def download_buyers_csv():
    """Stream buyers as a downloadable CSV, optionally filtered by platform."""
    platform = request.args.get("platform", "all")
    csv_content = buyers_to_csv(platform_filter=platform)
    filename = f"buyers_{platform.lower()}.csv" if platform and platform != "all" else "buyers_all.csv"
    return Response(
        csv_content,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_data_files()
    app.run(debug=True, host="0.0.0.0", port=PORT)
