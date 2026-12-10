from __future__ import annotations

import os

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.tenant_store import TenantStore


router = APIRouter(prefix="/saas", tags=["saas"])
tenant_store = TenantStore(os.getenv("NANO_COMPOSER_DB", "nano-composer.sqlite3"))


class CreateTenantRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=100)


class AddTenantMemberRequest(BaseModel):
    user_id: str = Field(min_length=1)
    role: str = Field(min_length=1)


class CreateTenantDocumentRequest(BaseModel):
    project_id: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=500)
    xml: str = Field(min_length=1)


def require_user_id(x_user_id: str | None = Header(default=None, alias="X-User-ID")) -> str:
    if not x_user_id:
        raise HTTPException(status_code=401, detail="X-User-ID authentication header is required")
    return x_user_id.strip()


@router.post("/tenants", status_code=201)
def create_tenant(request: CreateTenantRequest, x_user_id: str | None = Header(default=None, alias="X-User-ID")):
    user_id = require_user_id(x_user_id)
    try:
        return tenant_store.create_tenant(request.name, request.slug, user_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/tenants")
def list_tenants(x_user_id: str | None = Header(default=None, alias="X-User-ID")):
    user_id = require_user_id(x_user_id)
    return {"tenants": tenant_store.list_tenants_for_user(user_id)}


@router.post("/tenants/{tenant_id}/members", status_code=201)
def add_member(tenant_id: str, request: AddTenantMemberRequest,
               x_user_id: str | None = Header(default=None, alias="X-User-ID")):
    actor_id = require_user_id(x_user_id)
    if not tenant_store.check_tenant_access(tenant_id, actor_id, "admin"):
        raise HTTPException(status_code=403, detail="Tenant administration is required")
    try:
        return tenant_store.add_member(tenant_id, request.user_id, request.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tenants/{tenant_id}/documents")
def list_documents(tenant_id: str, x_user_id: str | None = Header(default=None, alias="X-User-ID")):
    user_id = require_user_id(x_user_id)
    if not tenant_store.check_tenant_access(tenant_id, user_id):
        raise HTTPException(status_code=403, detail="Tenant membership is required")
    return {"documents": tenant_store.list_documents(tenant_id)}


@router.post("/tenants/{tenant_id}/documents", status_code=201)
def create_document(tenant_id: str, request: CreateTenantDocumentRequest,
                    x_user_id: str | None = Header(default=None, alias="X-User-ID")):
    user_id = require_user_id(x_user_id)
    if not tenant_store.check_tenant_access(tenant_id, user_id):
        raise HTTPException(status_code=403, detail="Tenant membership is required")
    try:
        return tenant_store.create_document(
            tenant_id, request.project_id, request.title, request.xml, user_id
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Tenant not found") from exc


@router.get("/tenants/{tenant_id}/documents/{document_id}")
def get_document(tenant_id: str, document_id: str,
                 x_user_id: str | None = Header(default=None, alias="X-User-ID")):
    user_id = require_user_id(x_user_id)
    if not tenant_store.check_tenant_access(tenant_id, user_id):
        raise HTTPException(status_code=403, detail="Tenant membership is required")
    document = tenant_store.get_document(tenant_id, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document
