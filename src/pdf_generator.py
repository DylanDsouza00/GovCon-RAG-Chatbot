from io import BytesIO
from typing import Dict, List, Any
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def _sanitize_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        value = ", ".join(str(v) for v in value if v is not None)
    return escape(str(value)).replace("\n", "<br/>")


def _append_section(
    elements: List[Any],
    title: str,
    items: List[str],
    heading_style: ParagraphStyle,
    bullet_style: ParagraphStyle,
) -> None:
    elements.append(Paragraph(title, heading_style))
    if not items:
        elements.append(Paragraph("• Not specified.", bullet_style))
    else:
        for item in items:
            text = _sanitize_text(item)
            if text:
                elements.append(Paragraph(f"• {text}", bullet_style))
    elements.append(Spacer(1, 12))


def generate_summary_pdf(summary: Dict[str, Any], user: Dict[str, Any], responses: List[Dict[str, str]]) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        title="GovCon Assessment Summary",
        leftMargin=0.9 * inch,
        rightMargin=0.9 * inch,
        topMargin=0.9 * inch,
        bottomMargin=0.9 * inch,
    )

    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    subtitle_style = styles["Heading2"]
    body_style = styles["BodyText"]
    bullet_style = ParagraphStyle(name="Bullet", parent=body_style, leftIndent=12, spaceAfter=4)
    plan_heading_style = ParagraphStyle(
        name="PlanHeading",
        parent=body_style,
        leftIndent=0,
        fontName="Helvetica-Bold",
        spaceBefore=6,
        spaceAfter=2,
    )

    elements: List[Any] = []

    full_name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])).strip()
    header_name = full_name or user.get("email") or "GovCon Client"
    generated_at = datetime.utcnow().strftime("%B %d, %Y | %H:%M UTC")

    elements.append(Paragraph("GovCon Assessment Summary", title_style))
    elements.append(Paragraph(f"Prepared for: {_sanitize_text(header_name)}", body_style))
    elements.append(Paragraph(f"Generated: {_sanitize_text(generated_at)}", body_style))
    if user.get("email"):
        elements.append(Paragraph(f"Contact: {_sanitize_text(user['email'])}", body_style))
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Current State Overview", subtitle_style))
    overview_text = summary.get("overview") or "No overview could be generated."
    elements.append(Paragraph(_sanitize_text(overview_text), body_style))
    elements.append(Spacer(1, 12))

    _append_section(elements, "Strengths", summary.get("strengths") or [], subtitle_style, bullet_style)
    _append_section(elements, "Weaknesses", summary.get("weaknesses") or [], subtitle_style, bullet_style)
    _append_section(
        elements,
        "Recommended Next Steps",
        summary.get("recommendations") or [],
        subtitle_style,
        bullet_style,
    )

    plan = summary.get("plan_of_action") or {}
    elements.append(Paragraph("Plan of Action", subtitle_style))
    for label, key in [
        ("Immediate", "immediate"),
        ("30 Days", "30_days"),
        ("60 Days", "60_days"),
        ("90 Days", "90_days"),
    ]:
        timeframe_items = plan.get(key) if isinstance(plan, dict) else None
        if not isinstance(timeframe_items, list):
            timeframe_items = []
        _append_section(elements, f"{label} Actions", timeframe_items, plan_heading_style, bullet_style)

    if responses:
        elements.append(Paragraph("Assessment Responses", subtitle_style))
        for entry in responses:
            question = _sanitize_text(entry.get("question", ""))
            answer = _sanitize_text(entry.get("answer", ""))
            elements.append(Paragraph(f"<b>{question}</b>", body_style))
            elements.append(Paragraph(answer or "No response provided.", bullet_style))
            elements.append(Spacer(1, 8))

    doc.build(elements)
    buffer.seek(0)
    return buffer
