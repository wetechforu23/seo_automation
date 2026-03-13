"""
Helpers for meaningful filenames and PDF fail reports.
"""
from datetime import datetime
from pathlib import Path
import re

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from verifier_core import VerificationOutcome


def slugify(value: str) -> str:
    value = re.sub(r"[^\w\s-]", " ", value)
    value = re.sub(r"\s+", "_", value.strip().lower())
    return value[:80] or "post"


def build_meaningful_filename(customer_name: str, original_name: str, outcome: VerificationOutcome) -> str:
    extension = Path(original_name).suffix.lower() or ".jpg"
    topic = None
    if outcome.matched_services:
        topic = outcome.matched_services[0]
    elif outcome.matched_keywords:
        topic = outcome.matched_keywords[0]
    elif outcome.customer and outcome.customer.business_type:
        topic = outcome.customer.business_type
    else:
        topic = Path(original_name).stem
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{slugify(customer_name)}_{slugify(topic)}_{outcome.overall_status.lower()}_{timestamp}{extension}"


def build_fail_report_pdf(
    destination_path: Path,
    *,
    customer_name: str,
    original_post_name: str,
    renamed_post_name: str,
    outcome: VerificationOutcome,
) -> Path:
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(destination_path), pagesize=letter)
    width, height = letter
    y = height - 50

    lines = [
        "Social Post QC Failure Report",
        f"Generated: {datetime.now().isoformat()}",
        f"Customer: {customer_name}",
        f"Original post name: {original_post_name}",
        f"Renamed post name: {renamed_post_name}",
        f"Result: {outcome.overall_status}",
        f"Confidence score: {outcome.confidence_score}%",
        "",
        "Exact mismatches:",
    ]
    lines.extend(outcome.notes or ["No detailed mismatch notes recorded."])
    lines.append("")
    lines.append("Suggestions:")
    lines.extend(outcome.suggestions or ["Review customer details and update the creative."])

    for line in lines:
        if y < 50:
            pdf.showPage()
            y = height - 50
        pdf.drawString(40, y, line[:110])
        y -= 18

    pdf.save()
    return destination_path
