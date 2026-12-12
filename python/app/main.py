from __future__ import annotations

import base64
import binascii
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.ai_assistant import PublishingAssistant
from app.export_engine import create_epub, create_production_package, jats_to_html
from app.jats_engine import JatsXmlEngine, SourcePreservingEditor, XmlEdit
from app.manuscript_import import DocxManuscriptImporter
from app.math_engine import MathEngine
from app.pdf_engine import PdfCompositionEngine
from app.qc_corrections import PdfCorrectionEngine
from app.quality import QualityAssurance
from app.reference_engine import FootnoteReferenceEngine
from app.table_engine import CalsTableEngine
from app.typesetting import ParagraphStyleSpec, PaginationEngine, TypesettingDocument
from app.project_store import ProjectStore
from app.production_preflight import ProductionPreflight
from app.saas_routes import router as saas_router


app = FastAPI(title="Nano Composer AI", version="0.6.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(saas_router)
project_store = ProjectStore()


class TypesettingRequest(BaseModel):
    title: str = ""
    body: str = ""
    page_width_mm: float = 210
    page_height_mm: float = 297
    margin_mm: float = 18
    columns: int = 1
    gutter_mm: float = 5
    header: str = ""
    footer: str = ""


class XmlRequest(BaseModel):
    xml: str


class PdfComposeRequest(BaseModel):
    title: str
    body: str
    output_path: str = "nano-composer-output.pdf"


class ExportRequest(BaseModel):
    xml: str
    title: str | None = None


class QcCompareRequest(BaseModel):
    original_text: str = ""
    corrected_text: str = ""
    original_pdf: str = ""
    corrected_pdf: str = ""
    original_pdf_name: str = ""
    corrected_pdf_name: str = ""


class QcApplyRequest(BaseModel):
    xml: str
    corrections: list[dict]
    approved_ids: list[str] | None = None


class ManuscriptImportRequest(BaseModel):
    filename: str
    data_base64: str


@app.post("/manuscript/import")
def import_manuscript(request: ManuscriptImportRequest):
    if not request.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=422, detail="Only Microsoft Word .docx files are supported")
    if len(request.data_base64) > 4 * ((20 * 1024 * 1024 + 2) // 3):
        raise HTTPException(status_code=413, detail="Word manuscripts must be smaller than 20 MiB")
    try:
        data = base64.b64decode(request.data_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="The uploaded Word file is not valid base64 data") from exc
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Word manuscripts must be smaller than 20 MiB")
    try:
        return DocxManuscriptImporter().convert(data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/typesetting/paginate")
def paginate(request: TypesettingRequest):
    style = ParagraphStyleSpec(font_family="Times-Roman", font_size_pt=10, leading_pt=12, alignment="justify")
    result = PaginationEngine().paginate(TypesettingDocument(
        request.title, request.body, request.page_width_mm, request.page_height_mm,
        request.margin_mm, request.columns, request.gutter_mm, request.header, request.footer, style,
    ))
    return {"pageCount": result.page_count, "overflow": result.overflow, "textFrames": result.text_frames}


@app.post("/jats/validate")
def validate_jats(request: XmlRequest):
    try:
        issues = JatsXmlEngine(request.xml).structural_issues()
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"valid": not any(item.severity == "error" for item in issues), "issues": [item.to_dict() for item in issues]}


@app.post("/jats/xpath")
def xpath(request: dict):
    try:
        return {"results": JatsXmlEngine(request["xml"]).xpath(request["expression"])}
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/jats/repair-suggestions")
def repair_suggestions(request: XmlRequest):
    return {"suggestions": [{"code": "MANUAL_REVIEW", "description": "Review source XML manually", "approved": False}]}


@app.post("/jats/edit")
def edit_xml(request: dict):
    if not request.get("approved"):
        raise HTTPException(status_code=403, detail="Source edits require explicit approval")
    try:
        edit = XmlEdit(
            path=request["path"], operation=request["operation"],
            value=request.get("value", ""), name=request.get("name", ""),
            namespace=request.get("namespace"),
        )
        xml = SourcePreservingEditor(request["xml"]).apply(edit, True)
        return {"xml": xml}
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/qa/inspect")
def qa_inspect(request: dict):
    try:
        structural = [item.to_dict() for item in JatsXmlEngine(request["xml"]).structural_issues()]
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid XML: {exc}") from exc
    findings = structural + QualityAssurance().inspect(
        request["xml"], request.get("body", ""), request.get("missing_assets", [])
    )
    suggestions = PublishingAssistant().suggestions(
        request["xml"], findings, request.get("use_ollama", False), request.get("model", "llama3.2")
    )
    return {"findings": findings, "suggestions": suggestions}


@app.post("/pdf/compose")
def compose_pdf(request: PdfComposeRequest):
    try:
        return PdfCompositionEngine().compose(request.title, request.body, request.output_path)
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/pdf/compose-jats")
def compose_jats_pdf(request: XmlRequest):
    try:
        content = PdfCompositionEngine().compose_jats(request.xml)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="manuscript.pdf"'},
    )


@app.post("/exports/html")
def export_html(request: ExportRequest):
    return {"html": jats_to_html(request.xml, request.title)}


@app.post("/exports/epub")
def export_epub(request: ExportRequest):
    path = Path("nano-composer-output.epub")
    create_epub(request.xml, path, request.title)
    return {"path": str(path)}


@app.post("/exports/production-package")
def export_package(request: ExportRequest):
    path = Path("nano-composer-production.zip")
    create_production_package(request.xml, path, request.title)
    return {"path": str(path)}


@app.post("/tables/inspect-xml")
def inspect_table(request: dict):
    issues = CalsTableEngine().inspect_xml(request["xml"])
    return {"valid": not any(issue["severity"] == "error" for issue in issues), "issues": issues}


@app.post("/tables/validate")
def validate_table(request: dict):
    rows = request.get("rows", [])
    valid = bool(rows) and all(len(row) == len(rows[0]) for row in rows)
    return {"valid": valid, "issues": [] if valid else [{"code": "TABLE_INVALID", "message": "Table rows must be non-empty and consistently sized"}]}


@app.post("/math/validate-mathml")
def mathml(request: dict):
    issues = MathEngine().validate_mathml(request["mathml"])
    return {"valid": not issues, "issues": issues}


@app.post("/math/validate-tex")
def tex(request: dict):
    issues = MathEngine().validate_tex(request["tex"])
    return {"valid": not issues, "issues": issues}


@app.post("/references/inspect")
def references(request: dict):
    issues = FootnoteReferenceEngine().inspect(request["xml"])
    return {"issues": issues}


@app.post("/production/preflight")
def production_preflight(request: dict):
    return ProductionPreflight().inspect(request.get("pdf_path", ""), request.get("expected_page_size"))


@app.post("/projects/documents")
def create_project_document(request: dict):
    try:
        document = project_store.create_document(
            request["project_id"], request["title"], request["xml"], "local"
        )
        return document
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/qc/corrections/compare")
@app.post("/qc/compare")
@app.post("/pdf/corrections/compare")
def compare_qc(request: QcCompareRequest):
    engine = PdfCorrectionEngine()
    if request.original_pdf or request.corrected_pdf:
        try:
            original_pages = engine.extract_pdf_text(request.original_pdf) if request.original_pdf else [request.original_text]
            corrected_pages = engine.extract_pdf_text(request.corrected_pdf) if request.corrected_pdf else [request.corrected_text]
        except RuntimeError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        corrections = engine.compare_pages(original_pages, corrected_pages)
    else:
        if not request.original_text or not request.corrected_text:
            raise HTTPException(status_code=422, detail="original_text and corrected_text are required")
        corrections = engine.compare(request.original_text, request.corrected_text)
    return {"corrections": corrections, "count": len(corrections), "requiresApproval": True}


@app.post("/qc/corrections/apply")
@app.post("/qc/apply")
@app.post("/pdf/corrections/apply")
def apply_qc(request: QcApplyRequest):
    approved_ids = request.approved_ids
    if approved_ids is None:
        approved_ids = [item["id"] for item in request.corrections if item.get("approved")]
    if not approved_ids:
        raise HTTPException(status_code=403, detail="At least one correction must be explicitly approved")
    try:
        xml, applied = PdfCorrectionEngine.apply_to_xml(request.xml, request.corrections, approved_ids)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"xml": xml, "applied": applied, "approvedIds": approved_ids}
