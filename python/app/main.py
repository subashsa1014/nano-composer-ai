from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.jats_engine import JatsXmlEngine, XmlEdit
from app.typesetting import PaginationEngine, TableSpec, TypesettingDocument
from app.pdf_engine import PdfCompositionEngine
from app.quality import QualityAssurance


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


class TableRequest(BaseModel):
    rows: list[list[str]]
    repeat_header: bool = False


class QaRequest(BaseModel):
    xml: str
    body: str = ""
    missing_assets: list[str] = []


app = FastAPI(title="Nano Composer AI Publishing Engine", version="0.4.0")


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
        engine = JatsXmlEngine(request.xml)
        updated, _ = engine.edit(XmlEdit(request.path, request.operation, request.value, request.name, request.namespace))
        return {"approved": True, "xml": updated.xml()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/typesetting/paginate")
def paginate(request: TypesettingRequest):
    document = TypesettingDocument(request.title, request.body, request.page_width_mm, request.page_height_mm, request.margin_mm)
    result = PaginationEngine().paginate(document)
    return {"pageCount": result.page_count, "overflow": result.overflow, "textFrames": result.text_frames}


@app.post("/tables/validate")
def validate_table(request: TableRequest):
    return {"valid": not TableSpec(request.rows, request.repeat_header).validate(), "issues": TableSpec(request.rows, request.repeat_header).validate()}


@app.post("/pdf/compose")
def compose_pdf(request: PdfRequest):
    try:
        return PdfCompositionEngine().compose(request.title, request.body, request.output_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/qa/inspect")
def qa(request: QaRequest):
    return {"findings": QualityAssurance().inspect(request.xml, request.body, request.missing_assets)}
