from io import BytesIO


class PdfCompositionEngine:
    """Creates real vector PDF pages; it never captures UI screenshots."""

    def compose(self, title: str, body: str, output_path: str) -> dict:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.pdfgen import canvas
            from reportlab.platypus import Frame, Paragraph, PageTemplate, BaseDocTemplate
        except ImportError as exc:
            raise RuntimeError("PDF export requires the reportlab dependency") from exc

        buffer = BytesIO()

        def draw_header_footer(pdf, doc):
            page = pdf.getPageNumber()
            pdf.saveState()
            pdf.setFont("Helvetica", 8)
            pdf.drawString(18 * mm, 10 * mm, title[:80])
            pdf.drawRightString(192 * mm, 10 * mm, str(page))
            pdf.restoreState()

        doc = BaseDocTemplate(buffer, pagesize=A4, title=title)
        frame = Frame(18 * mm, 18 * mm, 174 * mm, 261 * mm, id="body")
        doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=draw_header_footer)])
        styles = getSampleStyleSheet()
        story = [Paragraph(title, styles["Title"])]
        for paragraph in body.split("\n"):
            if paragraph.strip():
                story.append(Paragraph(paragraph, styles["BodyText"]))

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        with open(output_path, "wb") as handle:
            handle.write(pdf_bytes)
        return {
            "path": output_path,
            "bytes": len(pdf_bytes),
            "vector": True,
            "screenshot": False,
        }
