"""The A4 layout shared by every PDF document (reportlab): styles, the header and footer of each
page, and the building blocks (paragraph text, name/value lines, tables).

PdfService (pdf_service.py) uses them to build the documents of the association.
"""

from __future__ import annotations

import datetime as dt
from html import escape
from io import BytesIO

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from app import clock

MARGIN = 18 * mm
WIDTH = A4[0] - 2 * MARGIN  # width of the text
GRID = colors.HexColor("#b8c0cc")
HEAD = colors.HexColor("#e8edf3")

_SAMPLE = getSampleStyleSheet()
STYLES = {
    "title": ParagraphStyle("title", parent=_SAMPLE["Title"], fontSize=17, alignment=0),
    "big": ParagraphStyle("big", parent=_SAMPLE["Title"], fontSize=26, leading=30, alignment=0),
    "h2": ParagraphStyle("h2", parent=_SAMPLE["Heading2"], fontSize=12, spaceBefore=12),
    "body": ParagraphStyle("body", parent=_SAMPLE["BodyText"], fontSize=9.5, leading=12),
    "note": ParagraphStyle(
        "note", parent=_SAMPLE["BodyText"], fontSize=8.5, textColor=colors.HexColor("#5b6575")
    ),
    "cell": ParagraphStyle("cell", parent=_SAMPLE["BodyText"], fontSize=8.5, leading=10.5),
    "head": ParagraphStyle(
        "head", parent=_SAMPLE["BodyText"], fontSize=8.5, leading=10.5, fontName="Helvetica-Bold"
    ),
}


class Document:
    """An A4 document: the association's name and the title in the header of every page, the
    print date and the page number in the footer."""

    def __init__(self, title: str):
        self.title = title
        self.story: list = []
        self.printed = text(clock.now())

    def add(self, *flowables) -> None:
        self.story.extend(flowables)

    def section(self, title: str) -> None:
        self.story.append(Paragraph(text(title), STYLES["h2"]))

    def pdf(self) -> bytes:
        buffer = BytesIO()
        template = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=28 * mm,
            bottomMargin=20 * mm,
            title=self.title,
            author=settings.ASSOCIATION_NAME,
            creator=settings.ASSOCIATION_NAME,
        )
        template.build(self.story, onFirstPage=self._frame, onLaterPages=self._frame)
        return buffer.getvalue()

    def _frame(self, canvas, template) -> None:
        width, height = A4
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 13)
        canvas.drawString(MARGIN, height - 15 * mm, settings.ASSOCIATION_NAME)
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(width - MARGIN, height - 15 * mm, self.title)
        canvas.setStrokeColor(GRID)
        canvas.line(MARGIN, height - 18 * mm, width - MARGIN, height - 18 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(MARGIN, 11 * mm, f"Printed on {self.printed}")
        canvas.drawRightString(width - MARGIN, 11 * mm, f"Page {template.page}")
        canvas.restoreState()


def text(value) -> str:
    """A value as safe paragraph text: dates as day/month/year, empty as a dash, and the text
    escaped (reportlab reads a little HTML: a description must never be taken for markup)."""
    if value is None or value == "":
        return "—"
    if isinstance(value, dt.datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        value = value.strftime("%d/%m/%Y %H:%M")
    elif isinstance(value, dt.date):
        value = value.strftime("%d/%m/%Y")
    return escape(str(value), quote=False).replace("\n", "<br/>")


def cell(value, style="cell") -> Paragraph:
    return Paragraph(text(value), STYLES[style])


def facts(rows) -> Table:
    """Name / value lines."""
    table = Table(
        [[cell(name, "head"), cell(value)] for name, value in rows] or [[cell("—"), ""]],
        colWidths=[WIDTH * 0.3, WIDTH * 0.7],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, GRID),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def table(headers, rows, fractions=None):
    """A table with a header row repeated on each page; "None." when there is no row."""
    if not rows:
        return Paragraph("None.", STYLES["note"])
    fractions = fractions or [1 / len(headers)] * len(headers)
    table = Table(
        [[cell(h, "head") for h in headers]] + [[cell(v) for v in row] for row in rows],
        colWidths=[WIDTH * f for f in fractions],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEAD),
                ("GRID", (0, 0), (-1, -1), 0.25, GRID),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


SIGNATURE_HEIGHT = 28 * mm  # room to sign by hand


def signatures(roles) -> Table:
    """One signature box per role ("Donor", "Carrier"...): the role, then lines for the name and
    the date, and room to sign."""
    roles = list(roles)
    cells = [
        [cell(role, "head") for role in roles],
        [cell("Name:\nDate:\nSignature:") for _ in roles],
    ]
    box = Table(
        cells,
        colWidths=[WIDTH / len(roles)] * len(roles),
        rowHeights=[None, SIGNATURE_HEIGHT],
    )
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEAD),
                ("GRID", (0, 0), (-1, -1), 0.5, GRID),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return box
