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
    get_buyers_stats,
    get_sent_stats,
    init_data_files,
    load_settings,
    read_buyers,
    save_settings,
    write_classified,
)
from classification.ai_classifier import classify_contacts
from config import FLASK_SECRET_KEY, PORT, PRESENTATION_PATH
from outreach.gmail_sender import send_campaign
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
    return render_template(
        "index.html",
        buyers=buyers_stats,
        sent=sent_stats,
        settings=settings,
    )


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
    """Compose subject/body, choose audience, launch the campaign."""
    global _latest_report
    settings = load_settings()

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()
        audience = request.form.get("audience", "all")
        dry_run = settings.get("demo_mode", False)

        if not subject:
            flash("Subject line is required.", "error")
            return redirect(url_for("send"))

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
            )
            _latest_report = report_data
            flash(
                f"Campaign complete: {report_data['success_count']} sent, "
                f"{report_data['failed_count']} failed.",
                "success",
            )
        except Exception as exc:
            flash(f"Campaign failed: {exc}", "error")

        return redirect(url_for("send"))

    return render_template("send.html", settings=settings)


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


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_data_files()
    app.run(debug=True, host="0.0.0.0", port=PORT)
