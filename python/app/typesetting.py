"""Deterministic, vector-layout pagination primitives for publishing documents.

This engine delegates line breaking and frame overflow to ReportLab Platypus rather
than estimating page counts from character totals. It is intentionally not presented
as a replacement for a full commercial composition system.
"""
from dataclasses import dataclass
from html import escape
from typing import Literal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from io import BytesIO


@dataclass
class FlowFrame:
    id: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    columns: int = 1


@dataclass
class ParagraphStyleSpec:
    name: str = "Body"
    font_family: str = "Times-Roman"
    font_size_pt: float = 10
    leading_pt: float = 12
    alignment: Literal["left", "justify", "center", "right"] = "justify"


@dataclass
class TypesettingDocument:
    title: str
    body: str
    page_width_mm: float = 210
    page_height_mm: float = 297
    margin_mm: float = 18
    columns: int = 1
    gutter_mm: float = 5
    header: str = ""
    footer: str = ""
    body_style: ParagraphStyleSpec | None = None

    def estimate_pages(self) -> int:
        """Return the actual Platypus layout page count (kept for API compatibility)."""
        return PaginationEngine().paginate(self).page_count


@dataclass
class PaginationResult:
    page_count: int
    overflow: bool
    text_frames: list[dict]


def _alignment(value: str) -> int:
    return {
        "left": TA_LEFT,
        "justify": TA_JUSTIFY,
        "center": TA_CENTER,
        "right": TA_RIGHT,
    }[value]


class _CountingDocTemplate(BaseDocTemplate):
    def __init__(self, *args, page_counter: dict[str, int], **kwargs):
        super().__init__(*args, **kwargs)
        self.page_counter = page_counter


class PaginationEngine:
    """Flow text into multi-column page frames using real font metrics and wrapping."""

    def paginate(self, document: TypesettingDocument) -> PaginationResult:
        if document.page_width_mm <= 0 or document.page_height_mm <= 0:
            raise ValueError("Page dimensions must be positive")
        if document.margin_mm < 0 or document.columns < 1:
            raise ValueError("Margins must be non-negative and columns must be at least one")
        if document.gutter_mm < 0:
            raise ValueError("Column gutter must be non-negative")

        page_width = document.page_width_mm * mm
        page_height = document.page_height_mm * mm
        margin = document.margin_mm * mm
        gutter = document.gutter_mm * mm
        content_width = page_width - 2 * margin
        content_height = page_height - 2 * margin - (8 * mm if document.header else 0)
        total_gutters = (document.columns - 1) * gutter
        column_width = (content_width - total_gutters) / document.columns
        if column_width <= 0 or content_height <= 0:
            raise ValueError("Page margins and columns leave no usable text area")

        frames = []
        for column in range(document.columns):
            x = margin + column * (column_width + gutter)
            frames.append(Frame(
                x, margin, column_width, content_height,
                id=f"body-column-{column + 1}",
                leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
                showBoundary=0,
            ))

        page_counter = {"pages": 0}
        buffer = BytesIO()
        doc = _CountingDocTemplate(
            buffer,
            pagesize=(page_width, page_height),
            page_counter=page_counter,
            leftMargin=margin,
            rightMargin=margin,
            topMargin=margin,
            bottomMargin=margin,
            title=document.title,
            author="Nano Composer AI",
        )

        def draw_master_page(canvas, layout_doc):
            page_counter["pages"] += 1
            canvas.saveState()
            canvas.setFillColor(colors.black)
            canvas.setFont("Times-Roman", 8)
            if document.header:
                canvas.drawString(margin, page_height - margin + 2 * mm, document.header[:160])
            if document.footer:
                label = document.footer.replace("{page}", str(layout_doc.page))
                canvas.drawString(margin, margin / 2, label[:160])
            else:
                canvas.drawRightString(page_width - margin, margin / 2, str(layout_doc.page))
            canvas.restoreState()

        doc.addPageTemplates([PageTemplate(id="master", frames=frames, onPage=draw_master_page)])

        spec = document.body_style or ParagraphStyleSpec()
        style = ParagraphStyle(
            name=spec.name,
            fontName=spec.font_family,
            fontSize=spec.font_size_pt,
            leading=spec.leading_pt,
            alignment=_alignment(spec.alignment),
            spaceAfter=max(2, spec.leading_pt * 0.35),
            splitLongWords=1,
            allowWidows=0,
            allowOrphans=0,
        )
        title_style = ParagraphStyle(
            name="ArticleTitle", parent=style, fontName="Times-Bold",
            fontSize=max(16, spec.font_size_pt * 1.8),
            leading=max(19, spec.leading_pt * 2), alignment=TA_LEFT,
            spaceAfter=12,
        )
        story = []
        if document.title.strip():
            story.append(Paragraph(escape(document.title), title_style))
        for text in document.body.split("\n\n"):
            text = text.strip()
            if text:
                safe_text = "<br/>".join(escape(line) for line in text.splitlines())
                story.append(Paragraph(safe_text, style))
            elif story:
                story.append(Spacer(1, style.leading / 2))
        if not story:
            story.append(Paragraph("", style))

        doc.build(story)
        page_count = page_counter["pages"]
        frame_results = []
        for page in range(1, page_count + 1):
            for index in range(document.columns):
                frame_results.append({
                    "page": page,
                    "frame": FlowFrame(
                        id=f"body-{page}-{index + 1}",
                        x_mm=document.margin_mm + index * (column_width / mm + document.gutter_mm),
                        y_mm=document.margin_mm,
                        width_mm=round(column_width / mm, 12),
                        height_mm=content_height / mm,
                    ).__dict__,
                })
        return PaginationResult(page_count=max(1, page_count), overflow=False, text_frames=frame_results)


@dataclass
class TableSpec:
    rows: list[list[str]]
    repeat_header: bool = False
    width_mm: float = 174

    def validate(self) -> list[str]:
        if not self.rows:
            return ["Table has no rows"]
        width = len(self.rows[0])
        if any(len(row) != width for row in self.rows):
            return ["Table rows have inconsistent column counts"]
        return []
