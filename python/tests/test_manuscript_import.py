from io import BytesIO

from docx import Document

from app.manuscript_import import DocxManuscriptImporter


def _docx_bytes() -> bytes:
    document = Document()
    document.add_paragraph("Research article", style="Title")
    document.add_paragraph("Introduction", style="Heading 1")
    document.add_paragraph("A manuscript paragraph.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Variable"
    table.cell(0, 1).text = "Value"
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def test_docx_import_preserves_title_headings_paragraphs_and_tables():
    result = DocxManuscriptImporter().convert(_docx_bytes())

    assert "<article-title>Research article</article-title>" in result["xml"]
    assert "<sec>" in result["xml"]
    assert "<title>Introduction</title>" in result["xml"]
    assert "<p>A manuscript paragraph.</p>" in result["xml"]
    assert "<table-wrap>" in result["xml"]
    assert result["warnings"] == []


def test_docx_import_rejects_non_word_data():
    try:
        DocxManuscriptImporter().convert(b"not a docx")
    except ValueError as exc:
        assert "not a readable Word" in str(exc)
    else:
        raise AssertionError("Invalid Word data must be rejected")


def test_heading_first_document_keeps_heading_as_content():
    document = Document()
    document.add_paragraph("Introduction", style="Heading 1")
    document.add_paragraph("Body text.")
    output = BytesIO()
    document.save(output)

    result = DocxManuscriptImporter().convert(output.getvalue())

    assert result["title"] == "Untitled article"
    assert "<title>Introduction</title>" in result["xml"]
    assert any("first heading was preserved" in warning for warning in result["warnings"])
