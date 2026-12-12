from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml import etree


class DocxManuscriptImporter:
    """Convert basic Word manuscript structure into editable JATS XML."""

    @staticmethod
    def _blocks(document):
        for child in document.element.body.iterchildren():
            if isinstance(child, CT_P):
                yield Paragraph(child, document)
            elif isinstance(child, CT_Tbl):
                yield Table(child, document)

    def convert(self, data: bytes) -> dict:
        try:
            document = Document(BytesIO(data))
        except Exception as exc:
            raise ValueError("The selected file is not a readable Word .docx document") from exc

        blocks = list(self._blocks(document))
        paragraphs = [block for block in blocks if isinstance(block, Paragraph) and block.text.strip()]
        if not paragraphs:
            raise ValueError("The Word document does not contain manuscript text")

        title_paragraph = next(
            (paragraph for paragraph in paragraphs if paragraph.style and paragraph.style.name == "Title"),
            None,
        )
        warnings: list[str] = []
        if title_paragraph is None and paragraphs[0].style and paragraphs[0].style.name.startswith("Heading "):
            title = "Untitled article"
            warnings.append("No Word Title style was found; the first heading was preserved as body content.")
        else:
            title_paragraph = title_paragraph or paragraphs[0]
            title = title_paragraph.text.strip()
            if title_paragraph.style and title_paragraph.style.name != "Title":
                warnings.append("No Word Title style was found; the first paragraph was used as the article title.")
        root = etree.Element("article")
        front = etree.SubElement(root, "front")
        article_meta = etree.SubElement(front, "article-meta")
        title_group = etree.SubElement(article_meta, "title-group")
        etree.SubElement(title_group, "article-title").text = title
        body = etree.SubElement(root, "body")

        sections: list[tuple[int, etree._Element]] = [(0, body)]
        for block in blocks:
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text or block is title_paragraph:
                    continue
                if any(node.tag.endswith(("}drawing", "}pict")) for node in block._p.iter()):
                    warnings.append("Embedded Word images were not imported; add them to the JATS source before production.")
                style_name = block.style.name if block.style else ""
                if style_name.startswith("Heading "):
                    try:
                        level = max(1, int(style_name.removeprefix("Heading ")))
                    except ValueError:
                        level = 1
                    while len(sections) > 1 and sections[-1][0] >= level:
                        sections.pop()
                    section = etree.SubElement(sections[-1][1], "sec")
                    etree.SubElement(section, "title").text = text
                    sections.append((level, section))
                else:
                    etree.SubElement(sections[-1][1], "p").text = text
            elif isinstance(block, Table):
                table_wrap = etree.SubElement(sections[-1][1], "table-wrap")
                table = etree.SubElement(table_wrap, "table")
                tbody = etree.SubElement(table, "tbody")
                for row in block.rows:
                    tr = etree.SubElement(tbody, "tr")
                    for cell in row.cells:
                        td = etree.SubElement(tr, "td")
                        for text in (part.strip() for part in cell.text.splitlines()):
                            if text:
                                etree.SubElement(td, "p").text = text
                if any(node.tag.endswith(("}drawing", "}pict")) for node in block._tbl.iter()):
                    warnings.append("Images inside Word tables were not imported; add them to the JATS source before production.")

        return {
            "xml": etree.tostring(root, encoding="unicode", pretty_print=True),
            "title": title,
            "warnings": list(dict.fromkeys(warnings)),
        }
