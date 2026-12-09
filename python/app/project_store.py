"""SQLite-backed document revisions, review workflow, and audit history."""
from __future__ import annotations
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class ProjectStore:
    def __init__(self, path: str | None = None):
        self.path = path or os.getenv("NANO_COMPOSER_DB", "nano-composer.sqlite3")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _initialize(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, project_id TEXT NOT NULL, title TEXT NOT NULL, xml TEXT NOT NULL, version INTEGER NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS revisions(id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), version INTEGER NOT NULL, xml TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(document_id,version));
            CREATE TABLE IF NOT EXISTS workflow(document_id TEXT PRIMARY KEY REFERENCES documents(id), state TEXT NOT NULL, reviewer TEXT, comment TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY, document_id TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS production(id TEXT PRIMARY KEY, document_id TEXT NOT NULL, format TEXT NOT NULL, artifact TEXT NOT NULL, created_at TEXT NOT NULL);
            """)

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def _audit(self, db, document_id, actor, action, details=""):
        db.execute("INSERT INTO audit VALUES(?,?,?,?,?,?)", (str(uuid4()), document_id, actor, action, details, self._now()))

    def create_document(self, project_id: str, title: str, xml: str, actor: str = "local"):
        doc_id, now = str(uuid4()), self._now()
        with self._connect() as db:
            db.execute("INSERT INTO documents VALUES(?,?,?,?,?,?)", (doc_id, project_id, title, xml, 1, now))
            db.execute("INSERT INTO revisions VALUES(?,?,?,?,?,?)", (str(uuid4()), doc_id, 1, xml, actor, now))
            db.execute("INSERT INTO workflow(document_id,state,updated_at) VALUES(?,?,?)", (doc_id, "draft", now))
            self._audit(db, doc_id, actor, "document_created", title)
        return self.get_document(doc_id)

    def get_document(self, doc_id: str):
        with self._connect() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            if row is None:
                return None
            result = dict(row)
            result["workflow"] = dict(db.execute("SELECT * FROM workflow WHERE document_id=?", (doc_id,)).fetchone())
            return result

    def update_document(self, doc_id: str, expected_version: int, xml: str, actor: str = "local"):
        now = self._now()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT version FROM documents WHERE id=?", (doc_id,)).fetchone()
            if row is None:
                raise KeyError("Document not found")
            if row["version"] != expected_version:
                raise ValueError(f"Version conflict: current version is {row['version']}")
            version = expected_version + 1
            db.execute("UPDATE documents SET xml=?,version=?,updated_at=? WHERE id=?", (xml, version, now, doc_id))
            db.execute("INSERT INTO revisions VALUES(?,?,?,?,?,?)", (str(uuid4()), doc_id, version, xml, actor, now))
            db.execute("UPDATE workflow SET state='draft',reviewer=NULL,comment='',updated_at=? WHERE document_id=?", (now, doc_id))
            self._audit(db, doc_id, actor, "document_updated", f"version={version}")
        return self.get_document(doc_id)

    def revisions(self, doc_id: str):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT id,document_id,version,actor,created_at FROM revisions WHERE document_id=? ORDER BY version DESC", (doc_id,))]

    def transition(self, doc_id: str, action: str, actor: str, comment: str = ""):
        transitions = {"submit": ("draft", "in_review"), "approve": ("in_review", "approved"), "request_changes": ("in_review", "changes_requested")}
        if action not in transitions:
            raise ValueError("Unsupported workflow action")
        before, after = transitions[action]
        now = self._now()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM workflow WHERE document_id=?", (doc_id,)).fetchone()
            if row is None:
                raise KeyError("Document not found")
            if row["state"] != before:
                raise ValueError(f"Cannot {action} while document is {row['state']}")
            reviewer = actor if action in {"approve", "request_changes"} else None
            db.execute("UPDATE workflow SET state=?,reviewer=?,comment=?,updated_at=? WHERE document_id=?", (after, reviewer, comment, now, doc_id))
            self._audit(db, doc_id, actor, f"workflow_{action}", comment)
        return self.get_document(doc_id)["workflow"]

    def record_production(self, doc_id: str, fmt: str, artifact: str):
        with self._connect() as db:
            db.execute("INSERT INTO production VALUES(?,?,?,?,?)", (str(uuid4()), doc_id, fmt, artifact, self._now()))
            self._audit(db, doc_id, "production", "export_created", f"{fmt}:{artifact}")

    def history(self, doc_id: str):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT actor,action,details,created_at FROM audit WHERE document_id=? ORDER BY created_at DESC", (doc_id,))]
