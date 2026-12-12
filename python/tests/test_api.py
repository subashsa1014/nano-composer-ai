import base64
from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader
from app.main import app

client = TestClient(app)


def test_validate_endpoint():
    response = client.post("/jats/validate", json={"xml": "<article><front/></article>"})
    assert response.status_code == 200
    assert "issues" in response.json()


def test_repair_suggestions_are_unapproved():
    response = client.post("/jats/repair-suggestions", json={"xml": "<article/>"})
    assert response.status_code == 200
    assert all(not item["approved"] for item in response.json()["suggestions"])


def test_unapproved_edit_is_rejected():
    response = client.post("/jats/edit", json={
        "xml": "<article/>",
        "path": "/article",
        "operation": "set_text",
        "approved": False,
    })
    assert response.status_code == 403


def test_xpath_endpoint():
    response = client.post("/jats/xpath", json={
        "xml": "<article><body><p/></body></article>",
        "expression": "//p",
    })
    assert response.status_code == 200
    assert response.json()["results"][0]["tag"] == "p"


def test_qc_corrections_require_explicit_approval():
    compare = client.post("/qc/corrections/compare", json={
        "original_text": "The quick brown fox.",
        "corrected_text": "The fast brown fox.",
    })
    assert compare.status_code == 200
    correction = compare.json()["corrections"][0]
    assert correction["approved"] is False

    apply_response = client.post("/qc/corrections/apply", json={
        "xml": "<article><body><p>The quick brown fox.</p></body></article>",
        "corrections": [correction],
    })
    assert apply_response.status_code == 403


def test_qc_correction_applies_to_jats_xml():
    correction = {
        "id": "qc-1",
        "kind": "replace",
        "before": "quick",
        "after": "fast",
        "approved": True,
    }
    response = client.post("/qc/corrections/apply", json={
        "xml": "<article><body><p>The quick brown fox.</p></body></article>",
        "corrections": [correction],
        "approved_ids": ["qc-1"],
    })
    assert response.status_code == 200
    assert "fast" in response.json()["xml"]


def test_docx_import_runs_through_jats_qc_and_pdf_composition():
    document = Document()
    document.add_paragraph("Research article", style="Title")
    document.add_paragraph("Introduction", style="Heading 1")
    document.add_paragraph("A paragraph for the manuscript & its readers.")
    output = BytesIO()
    document.save(output)

    imported = client.post("/manuscript/import", json={
        "filename": "research.docx",
        "data_base64": base64.b64encode(output.getvalue()).decode("ascii"),
    })
    assert imported.status_code == 200
    xml = imported.json()["xml"]

    qc = client.post("/qa/inspect", json={"xml": xml, "body": "Research article Introduction A paragraph"})
    assert qc.status_code == 200
    assert "MISSING_DOI" in {finding["code"] for finding in qc.json()["findings"]}

    pdf = client.post("/pdf/compose-jats", json={"xml": xml})
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")
    composed_text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(pdf.content)).pages)
    assert "Introduction" in composed_text
    assert "A paragraph for the manuscript & its readers." in composed_text


def test_quality_assurance_rejects_malformed_xml():
    response = client.post("/qa/inspect", json={"xml": "<article>"})
    assert response.status_code == 422
