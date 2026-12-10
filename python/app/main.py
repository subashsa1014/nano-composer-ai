from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.jats_engine import JatsXmlEngine, XmlEdit
from app.typesetting import PaginationEngine, TypesettingDocument
from app.pdf_engine import PdfCompositionEngine
from app.quality import QualityAssurance
from app.table_engine import CalsTableEngine
from app.math_engine import MathEngine
from app.reference_engine import FootnoteReferenceEngine
from app.ai_assistant import PublishingAssistant
from app.export_engine import create_epub, create_production_package, jats_to_html
from app.project_store import ProjectStore
from app.production_preflight import ProductionPreflight


class XmlRequest(BaseModel):
    xml: str = Field(min_length=1)
class SchemaRequest(XmlRequest):
    schema: str = Field(min_length=1)
class XPathRequest(XmlRequest):
    expression: str = Field(min_length=1)
class EditRequest(XmlRequest):
    path: str = Field(min_length=1)
    operation: str
    value: str = ""
    name: str = ""
    namespace: str | None = None
    approved: bool = False
class TypesettingRequest(BaseModel):
    title: str = "Untitled"
    body: str = ""
    page_width_mm: float = 210
    page_height_mm: float = 297
    margin_mm: float = 18
class PdfRequest(TypesettingRequest):
    output_path: str = "nano-composer-output.pdf"
class PreflightRequest(BaseModel):
    pdf_path: str
    xml: str = ""
    missing_assets: list[str] = []
class TableRequest(BaseModel):
    rows: list[list[str]]
class XmlTableRequest(BaseModel):
    xml: str
class MathMlRequest(BaseModel):
    mathml: str
class TexRequest(BaseModel):
    tex: str
class QaRequest(BaseModel):
    xml: str
    body: str = ""
    missing_assets: list[str] = []
    use_ollama: bool = False
    ollama_model: str = "llama3.2"
class ExportRequest(BaseModel):
    xml: str = Field(min_length=1)
    title: str | None = None
class CreateDocumentRequest(BaseModel):
    project_id: str = "default"
    title: str
    xml: str
    actor: str = "local"
class UpdateDocumentRequest(BaseModel):
    expected_version: int = Field(ge=1)
    xml: str
    actor: str = "local"
    summary: str = "Document updated"
class WorkflowRequest(BaseModel):
    action: str
    actor: str = "local"
    comment: str = ""
class CreateUserRequest(BaseModel):
    username: str
    password: str
    role: str = "author"
class SetRoleRequest(BaseModel):
    role: str
class CommentRequest(BaseModel):
    actor: str = "local"
    body: str

app = FastAPI(title="Nano Composer AI Publishing Engine", version="0.10.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "tauri://localhost", "http://tauri.localhost"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
store = ProjectStore()


def require_permission(actor: str, permission: str):
    if actor == "local":
        return
    if not store.check_permission(actor, permission):
        raise HTTPException(status_code=403, detail="Permission denied")

@app.post("/jats/validate")
def validate(request: XmlRequest):
    try:
        engine = JatsXmlEngine(request.xml)
        issues = engine.structural_issues()
        return {"valid": not issues, "issues": [x.to_dict() for x in issues]}
    except Exception as exc:
        return {"valid": False, "issues": [{"severity": "error", "code": "XML_PARSE", "message": str(exc), "line": None, "column": None}]}

@app.post("/jats/repair-suggestions")
def repair_suggestions(request: XmlRequest):
    try:
        issues = JatsXmlEngine(request.xml).structural_issues()
        return {"suggestions": [{"code": x.code, "description": x.message, "approved": False} for x in issues]}
    except Exception:
        return {"suggestions": [{"code": "XML_PARSE", "description": "The XML is not well formed.", "approved": False}]}

@app.post("/jats/xpath")
def xpath(request: XPathRequest):
    try:
        return {"results": JatsXmlEngine(request.xml).xpath(request.expression)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/jats/xslt")
def xslt(request: SchemaRequest):
    try:
        return {"output": JatsXmlEngine(request.xml).xslt(request.schema)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/jats/validate/dtd")
def validate_dtd(request: SchemaRequest):
    return {"issues": [x.to_dict() for x in JatsXmlEngine(request.xml).validate_dtd(request.schema)]}
@app.post("/jats/validate/xsd")
def validate_xsd(request: SchemaRequest):
    return {"issues": [x.to_dict() for x in JatsXmlEngine(request.xml).validate_xsd(request.schema)]}
@app.post("/jats/validate/relax-ng")
def validate_relax_ng(request: SchemaRequest):
    return {"issues": [x.to_dict() for x in JatsXmlEngine(request.xml).validate_relax_ng(request.schema)]}
@app.post("/jats/validate/schematron")
def validate_schematron(request: SchemaRequest):
    return {"issues": [x.to_dict() for x in JatsXmlEngine(request.xml).validate_schematron(request.schema)]}

@app.post("/jats/edit")
def edit(request: EditRequest):
    if not request.approved:
        raise HTTPException(status_code=403, detail="Source edits require explicit approval")
    try:
        updated, _ = JatsXmlEngine(request.xml).edit(XmlEdit(request.path, request.operation, request.value, request.name, request.namespace))
        return {"approved": True, "xml": updated.xml()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/typesetting/paginate")
def paginate(request: TypesettingRequest):
    result = PaginationEngine().paginate(TypesettingDocument(request.title, request.body, request.page_width_mm, request.page_height_mm, request.margin_mm))
    return {"pageCount": result.page_count, "overflow": result.overflow, "textFrames": result.text_frames}

@app.post("/tables/validate")
def validate_table(request: TableRequest):
    issues = CalsTableEngine().inspect_matrix(request.rows)
    return {"valid": not issues, "issues": issues}
@app.post("/tables/inspect-xml")
def inspect_table_xml(request: XmlTableRequest):
    issues = CalsTableEngine().inspect_xml(request.xml)
    return {"valid": not issues, "issues": issues}
@app.post("/math/validate-mathml")
def validate_mathml(request: MathMlRequest):
    issues = MathEngine().validate_mathml(request.mathml)
    return {"valid": not issues, "issues": issues}
@app.post("/math/validate-tex")
def validate_tex(request: TexRequest):
    issues = MathEngine().validate_tex(request.tex)
    return {"valid": not issues, "issues": issues}
@app.post("/math/tex-preview")
def tex_preview(request: TexRequest):
    try:
        return {"mathml": MathEngine().tex_to_mathml(request.tex)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.post("/references/inspect")
def inspect_references(request: XmlRequest):
    issues = FootnoteReferenceEngine().inspect(request.xml)
    return {"valid": not issues, "issues": issues}

@app.post("/pdf/compose")
def compose_pdf(request: PdfRequest):
    try:
        return PdfCompositionEngine().compose(request.title, request.body, request.output_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/production/preflight")
def production_preflight(request: PreflightRequest):
    preflight = ProductionPreflight()
    pdf = preflight.inspect(request.pdf_path)
    source = preflight.inspect_source(request.xml, request.missing_assets) if request.xml else {"passed": True, "findings": []}
    return {"passed": pdf["passed"] and source["passed"], "pages": pdf["pages"], "bytes": pdf.get("bytes", 0), "vector": pdf.get("vector", False), "findings": pdf["findings"] + source["findings"]}

@app.post("/qa/inspect")
def qa(request: QaRequest):
    findings = QualityAssurance().inspect(request.xml, request.body, request.missing_assets)
    findings += FootnoteReferenceEngine().inspect(request.xml) + CalsTableEngine().inspect_xml(request.xml)
    return {"findings": findings, "suggestions": PublishingAssistant().suggestions(request.xml, findings, request.use_ollama, request.ollama_model)}

@app.post("/exports/html")
def export_html(request: ExportRequest):
    try:
        return {"html": jats_to_html(request.xml, request.title)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.post("/exports/jats")
def export_jats(request: ExportRequest):
    try:
        JatsXmlEngine(request.xml)
        return {"xml": request.xml}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.post("/exports/epub")
def export_epub(request: ExportRequest):
    try:
        path = Path("artifacts") / f"{uuid4()}.epub"
        create_epub(request.xml, path, request.title)
        return FileResponse(path, filename="article.epub", media_type="application/epub+zip")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.post("/exports/package")
def export_package(request: ExportRequest):
    try:
        path = Path("artifacts") / f"{uuid4()}.zip"
        create_production_package(request.xml, path, request.title)
        return FileResponse(path, filename="production-package.zip", media_type="application/zip")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/projects/documents")
def create_document(request: CreateDocumentRequest):
    require_permission(request.actor, "document.update")
    try:
        JatsXmlEngine(request.xml)
        return store.create_document(request.project_id, request.title, request.xml, request.actor)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.get("/projects/documents/{document_id}")
def get_document(document_id: str, x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "document.read")
    document = store.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document
@app.put("/projects/documents/{document_id}")
def update_document(document_id: str, request: UpdateDocumentRequest):
    require_permission(request.actor, "document.update")
    try:
        JatsXmlEngine(request.xml)
        return store.update_document(document_id, request.expected_version, request.xml, request.actor, request.summary)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.get("/projects/documents/{document_id}/revisions")
def document_revisions(document_id: str, x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "document.read")
    if store.get_document(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"revisions": store.revisions(document_id)}
@app.post("/projects/documents/{document_id}/workflow")
def workflow(document_id: str, request: WorkflowRequest):
    require_permission(request.actor, "workflow.transition")
    try:
        return store.transition(document_id, request.action, request.actor, request.comment)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
@app.get("/projects/documents/{document_id}/audit")
def audit_history(document_id: str, x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "document.read")
    if store.get_document(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"events": store.history(document_id)}
@app.post("/enterprise/users")
def create_user(request: CreateUserRequest, x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "*")
    try:
        return store.create_user(request.username, request.password, request.role)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
@app.get("/enterprise/users")
def list_users(x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "*")
    return {"users": store.list_users()}
@app.put("/enterprise/users/{user_id}/role")
def set_user_role(user_id: str, request: SetRoleRequest, x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "*")
    try:
        return store.set_role(user_id, request.role)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.post("/projects/documents/{document_id}/comments")
def add_comment(document_id: str, request: CommentRequest):
    require_permission(request.actor, "comment.create")
    try:
        return store.add_comment(document_id, request.actor, request.body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
@app.get("/projects/documents/{document_id}/comments")
def document_comments(document_id: str, x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "comment.read")
    if store.get_document(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"comments": store.comments(document_id)}
@app.post("/projects/documents/{document_id}/comments/{comment_id}/resolve")
def resolve_comment(document_id: str, comment_id: str, actor: str = "local", x_nano_user: str | None = Header(default=None)):
    user = x_nano_user or actor
    require_permission(user, "comment.resolve")
    try:
        comment = store.resolve_comment(comment_id, user)
        if comment is None or comment["document_id"] != document_id:
            raise HTTPException(status_code=404, detail="Comment not found")
        return comment
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
@app.get("/projects/documents/{document_id}/changes")
def document_changes(document_id: str, x_nano_user: str | None = Header(default=None)):
    if x_nano_user:
        require_permission(x_nano_user, "change.read")
    return {"changes": store.change_history(document_id)}
