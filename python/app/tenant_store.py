from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class TenantStore:
    """Tenant-scoped organizations, memberships, and documents."""

    VALID_ROLES = {"owner", "admin", "editor", "author", "viewer"}

    def __init__(self, path: str | None = None):
        self.path = path or os.getenv("NANO_COMPOSER_DB", "nano-composer.sqlite3")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _initialize(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS tenants(
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                slug TEXT UNIQUE NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tenant_members(
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                user_id TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY(tenant_id, user_id)
            );

            CREATE TABLE IF NOT EXISTS tenant_documents(
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                project_id TEXT NOT NULL,
                title TEXT NOT NULL,
                xml TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_tenant_documents_tenant
                ON tenant_documents(tenant_id);
            CREATE INDEX IF NOT EXISTS idx_tenant_members_user
                ON tenant_members(user_id);
            """)

    def create_tenant(self, name: str, slug: str, owner_user_id: str) -> dict:
        name = name.strip()
        slug = slug.strip().lower()
        if not name:
            raise ValueError("Tenant name is required")
        if not slug or not slug.replace("-", "").isalnum():
            raise ValueError("Tenant slug must contain letters, numbers, or hyphens")
        if not owner_user_id:
            raise ValueError("Owner user id is required")

        tenant_id = str(uuid4())
        now = self._now()
        with self._connect() as db:
            try:
                db.execute(
                    "INSERT INTO tenants(id,name,slug,status,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                    (tenant_id, name, slug, "active", now, now),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("Tenant slug already exists") from exc
            db.execute(
                "INSERT INTO tenant_members(tenant_id,user_id,role,created_at) VALUES(?,?,?,?)",
                (tenant_id, owner_user_id, "owner", now),
            )
        return self.get_tenant(tenant_id)

    def get_tenant(self, tenant_id: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM tenants WHERE id=?", (tenant_id,)).fetchone()
        return dict(row) if row else None

    def get_tenant_by_slug(self, slug: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM tenants WHERE slug=?", (slug.strip().lower(),)).fetchone()
        return dict(row) if row else None

    def list_tenants_for_user(self, user_id: str) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("""
                SELECT t.*, tm.role AS member_role
                FROM tenants t
                JOIN tenant_members tm ON tm.tenant_id = t.id
                WHERE tm.user_id = ?
                ORDER BY t.name
            """, (user_id,)).fetchall()
        return [dict(row) for row in rows]

    def add_member(self, tenant_id: str, user_id: str, role: str) -> dict:
        if role not in self.VALID_ROLES:
            raise ValueError("Invalid tenant role")
        if not self.get_tenant(tenant_id):
            raise KeyError("Tenant not found")
        now = self._now()
        with self._connect() as db:
            try:
                db.execute(
                    "INSERT INTO tenant_members(tenant_id,user_id,role,created_at) VALUES(?,?,?,?)",
                    (tenant_id, user_id, role, now),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("Tenant member already exists") from exc
            row = db.execute("""
                SELECT tenant_id,user_id,role,created_at
                FROM tenant_members WHERE tenant_id=? AND user_id=?
            """, (tenant_id, user_id)).fetchone()
        return dict(row)

    def member_role(self, tenant_id: str, user_id: str) -> str | None:
        with self._connect() as db:
            row = db.execute("SELECT role FROM tenant_members WHERE tenant_id=? AND user_id=?",
                             (tenant_id, user_id)).fetchone()
        return row["role"] if row else None

    def check_tenant_access(self, tenant_id: str, user_id: str, role: str | None = None) -> bool:
        actual = self.member_role(tenant_id, user_id)
        if actual is None:
            return False
        if role is None:
            return True
        return actual == role or actual in {"owner", "admin"}

    def create_document(self, tenant_id: str, project_id: str, title: str,
                        xml: str, created_by: str) -> dict:
        if not self.get_tenant(tenant_id):
            raise KeyError("Tenant not found")
        if not self.check_tenant_access(tenant_id, created_by):
            raise PermissionError("User does not belong to tenant")

        document_id = str(uuid4())
        now = self._now()
        with self._connect() as db:
            db.execute("""
                INSERT INTO tenant_documents
                (id,tenant_id,project_id,title,xml,version,created_by,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?)
            """, (document_id, tenant_id, project_id, title, xml, 1, created_by, now, now))
        return self.get_document(tenant_id, document_id)

    def get_document(self, tenant_id: str, document_id: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("""
                SELECT * FROM tenant_documents WHERE tenant_id=? AND id=?
            """, (tenant_id, document_id)).fetchone()
        return dict(row) if row else None

    def list_documents(self, tenant_id: str) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("""
                SELECT id,tenant_id,project_id,title,version,created_by,created_at,updated_at
                FROM tenant_documents WHERE tenant_id=? ORDER BY updated_at DESC
            """, (tenant_id,)).fetchall()
        return [dict(row) for row in rows]
