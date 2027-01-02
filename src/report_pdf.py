"""Export the filing report without sending evidence to an external service."""
from html import escape
from io import BytesIO
import re

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate


def report_pdf(report):
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=A4, title="Company research report",
                            leftMargin=42, rightMargin=42, topMargin=44, bottomMargin=44)
    body = ParagraphStyle("body", fontSize=10, leading=14, spaceAfter=5, textColor="#142b49")
    section = ParagraphStyle("section", parent=body, fontName="Helvetica-Bold", fontSize=13,
                             leading=17, spaceBefore=9, keepWithNext=True, textColor="#194eb8")
    title = ParagraphStyle("title", parent=section, fontSize=19, leading=23)
    story = []
    for line in report.splitlines():
        if not line.strip():
            continue
        style = title if line.startswith("# ") else section if line.startswith("##") else body
        text = escape(line.lstrip("# ").replace("⚠", "Note:").replace("\ufe0f", "").replace("−", "-"))
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        text = re.sub(r"\[([^\]]+)\]\((https://www\.sec\.gov/[^\s)]+)\)",
                      r'<a color="#194eb8" href="\2"><u>\1</u></a>', text)
        story.append(Paragraph(text, style))

    def footer(canvas, document):
        canvas.setFillColor("#526680")
        canvas.setFont("Helvetica", 9)
        canvas.drawString(48, 26, "Finance Research Agent")
        canvas.drawRightString(A4[0] - 48, 26, f"Page {document.page}")

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
