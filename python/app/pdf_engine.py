from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape as escape_xml

from lxml import etree


class PdfCompositionEngine:
    """Creates real vector PDF pages; it never captures UI screenshots."""

    @staticmethod
    def _build_pdf(title: str, story_content: list[tuple[str, str]]) -> bytes:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph
        except ImportError as exc:
            raise RuntimeError("PDF export requires the reportlab dependency") from exc

        buffer = BytesIO()

        def draw_header_footer(pdf, doc):
            pdf.saveState()
            pdf.setFont("Helvetica", 8)
            pdf.drawString(18 * mm, 10 * mm, title[:80])
            pdf.drawRightString(192 * mm, 10 * mm, str(pdf.getPageNumber()))
            pdf.restoreState()

        doc = BaseDocTemplate(buffer, pagesize=A4, title=title)
        frame = Frame(18 * mm, 18 * mm, 174 * mm, 261 * mm, id="body")
        doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=draw_header_footer)])
        styles = getSampleStyleSheet()
        story = [Paragraph(escape_xml(title), styles["Title"])]
        for kind, text in story_content:
            if text.strip():
                style = styles.get(kind, styles["BodyText"])
                story.append(Paragraph(escape_xml(text.strip()), style))
        doc.build(story)
        return buffer.getvalue()

    def compose(self, title: str, body: str, output_path: str) -> dict:
        content = self._build_pdf(title, [("BodyText", paragraph) for paragraph in body.split("\n")])
        with open(output_path, "wb") as handle:
            handle.write(content)
        return {
            "path": output_path,
            "bytes": len(content),
            "vector": True,
            "screenshot": False,
        }

    def compose_jats(self, xml: str) -> bytes:
        try:
            root = etree.fromstring(
                xml.encode("utf-8"),
                etree.XMLParser(resolve_entities=False, no_network=True),
            )
        except etree.XMLSyntaxError as exc:
            raise ValueError(f"Invalid JATS XML: {exc}") from exc

        title_nodes = root.xpath("//*[local-name()='article-title']")
        title = " ".join(" ".join(title_nodes[0].itertext()).split()) if title_nodes else "Untitled article"
        story: list[tuple[str, str]] = []
        abstract_nodes = root.xpath("//*[local-name()='abstract']")
        for abstract in abstract_nodes:
            story.append(("Heading2", "Abstract"))
            story.extend(("BodyText", " ".join(" ".join(node.itertext()).split()))
                         for node in abstract.xpath(".//*[local-name()='p']"))

        body_nodes = root.xpath("//*[local-name()='body']")
        body = body_nodes[0] if body_nodes else root

        def add_block(node: etree._Element, level: int = 0) -> None:
            kind = etree.QName(node).localname.lower()
            text = " ".join(" ".join(node.itertext()).split())
            if kind == "sec":
                for child in node:
                    child_kind = etree.QName(child).localname.lower()
                    if child_kind == "title":
                        section_title = " ".join(" ".join(child.itertext()).split())
                        if section_title:
                            story.append((f"Heading{min(level + 2, 4)}", section_title))
                    else:
                        add_block(child, level + 1)
            elif kind == "title":
                if text:
                    story.append((f"Heading{min(level + 2, 4)}", text))
            elif kind in {"p", "label", "table-wrap", "list-item", "def", "statement"}:
                if text:
                    story.append(("BodyText", text))
            else:
                for child in node:
                    add_block(child, level)

        def add_blocks(parent: etree._Element, level: int = 0) -> None:
            for child in parent:
                add_block(child, level)

        add_blocks(body)
        return self._build_pdf(title, story)
