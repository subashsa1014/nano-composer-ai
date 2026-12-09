from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.jats_engine import JatsXmlEngine, XmlEdit, SourcePreservingEditor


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


app = FastAPI(title="Nano Composer AI JATS Engine", version="0.3.0")


@app.post("/jats/validate")
def validate(request: XmlRequest):
    try:
        engine = JatsXmlEngine(request.xml)
        return {"valid": not engine.structural_issues(), "issues": [x.to_dict() for x in engine.structural_issues()]}
    except Exception as exc:
        return {"valid": False, "issues": [{"severity": "error", "code": "XML_PARSE", "message": str(exc), "line": None, "column": None}]}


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
    edit = XmlEdit(request.path, request.operation, request.value, request.name, request.namespace)
    try:
        engine = JatsXmlEngine(request.xml)
        updated, _ = engine.edit(edit)
        return {"approved": True, "xml": updated.xml()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/jats/repair-suggestions")
def repair_suggestions(request: XmlRequest):
    try:
        issues = JatsXmlEngine(request.xml).structural_issues()
    except Exception:
        return {"suggestions": [{"code": "XML_PARSE", "description": "The XML is not well formed.", "approved": False}]}
    return {"suggestions": [
        {"code": issue.code, "description": issue.message, "approved": False}
        for issue in issues
    ]}
