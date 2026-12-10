"""SQLite-backed enterprise document revisions, review workflow, and audit history."""
from __future__ import annotations
import os
import sqlite3
import hashlib
import hmac
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


VALID_ROLES = {"admin", "editor", "author", "proofreader", "producer", "viewer"}
ROLE_PERMISSIONS = {
    "admin": {"*"},
    "editor": {"document.read", "document.update", "comment.read", "comment.create", "comment.resolve", "workflow.transition", "change.read", "change.create", "production.export"},
    "author": {"document.read", "document.update", "comment.read", "comment.create", "change.read", "change.create"},
    "proofreader": {"document.read", "comment.read", "comment.create", "comment.resolve", "change.read"},
    "producer": {"document.read", "comment.read", "change.read", "production.export"},
    "viewer": {"document.read", "comment.read", "change.read"},
}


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
            CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, salt TEXT NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS project_members(project_id TEXT NOT NULL, user_id TEXT NOT NOT NULL REFERENCES users(id), role TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(project_id,user_id));
            CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, project_id TEXT NOT NULL, title TEXT NOT NULL, xml TEXT NOT NULL, version INTEGER NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS revisions(id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), version INTEGER NOT NULL, xml TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflow(document_id TEXT PRIMARY KEY REFERENCES documents(id), state TEXT NOT NULL, reviewer TEXT, comment TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY, document_id TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS production(id TEXT PRIMARY KEY, document_id TEXT NOT NULL, format TEXT NOT NULL, artifact TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS comments(id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), actor TEXT NOT NULL, body TEXT NOT NULL, resolved INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS change_tracking(id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), before_version INTEGER NOT NULL, after_version INTEGER NOT NULL, summary TEXT NOT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL);
            """)

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def _audit(self, db, document_id, actor, action, details=""):
        db.execute("INSERT INTO audit VALUES(?,?,?,?,?,?)", (str(uuid4()), document_id, actor, action, details, self._now()))

    @staticmethod
    def _hash_password(password: str, salt: str) -> str:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000).hex()

    def create_user(self, username: str, password: str, role: str = "author"):
        username = username.strip()
        if not username or len(password) < 8:
            raise ValueError("Username is required and password must contain at least 8 characters")
        if role not in VALID_ROLES:
            raise ValueError("Invalid role")
        salt = uuid4().hex
        password_hash = self._hash_password(password, salt)
        user_id = str(uuid4())
        with self._connect() as db:
            try:
                db.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?)", (user_id, username, password_hash, salt, role, 1, self._now()))
            except sqlite3.IntegrityError as exc:
                raise ValueError("Username already exists") from exc
        return self.get_user(user_id)

    def authenticate(self, username: str, password: str):
        with self._connect() as db:
            row = db.execute("SELECT * FROM users WHERE username=? AND active=1", (username.strip(),)).fetchone()
        if row is None:
            return None
        candidate = self._hash_password(password, row["salt"])
        if not hmac.compare_digest(candidate, row["password_hash"]):
            return None
        return {key: row[key] for key in ("id", "username", "role", "active", "created_at")}

    def get_user(self, user_id: str):
        with self._connect() as db:
            row = db.execute("SELECT id,username,role,active,created_at FROM users WHERE id=?", (user_id,)).fetchone()
        return dict(row) if row else None

    def list_users(self):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT id,username,role,active,created_at FROM users ORDER BY username")]

    def set_role(self, user_id: str, role: str):
        if role not in VALID_ROLES:
            raise ValueError("Invalid role")
        with self._connect() as db:
            result = db.execute("UPDATE users SET role=? WHERE id=?", (role, user_id))
            if result.rowcount == 0:
                raise KeyError("User not found")
        return self.get_user(user_id)

    def get_role(self, username: str):
        with self._connect() as db:
            row = db.execute("SELECT role FROM users WHERE username=? AND active=1", (username.strip(),)).fetchone()
        return row["role"] if row else None

    def check_permission(self, username: str, permission: str) -> bool:
        role = self.get_role(username)
        if role is None:
            return False
        granted = ROLE_PERMISSIONS.get(role, set())
        return "*" in granted or permission in granted

    def create_document(self, project_id: str, title: str, xml: str, actor: str = "local"):
        doc_id, now = str(uuid4()), self._now()
        with self._connect() as db:
            db.execute("INSERT INTO documents VALUES(?,?,?,?,?,?)", (doc_id, project_id, title, xml, 1, now))
            db.execute("INSERT INTO revisions VALUES(?,?,?,?,?,?)", (str(uuid4()), doc_id, 1, xml, actor, now))
            db.execute("INSERT INTO workflow(document_id,state,updated_at) VALUES(?,?,?)", (doc_id, "draft", now))
            db.execute("INSERT INTO change_tracking VALUES(?,?,?,?,?,?,?)", (str(uuid4()), doc_id, 0, 1, "Document created", actor, now))
            self._audit(db, doc_id, actor, "document_created", title)
        return self.get_document(doc_id)

    def get_document(self, doc_id: str):
        with self._connect() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
            if row is None:
                return None
            result = dict(row)
            workflow = db.execute("SELECT * FROM workflow WHERE document_id=?", (doc_id,)).fetchone()
            result["workflow"] = dict(workflow) if workflow else None
            return result

    def update_document(self, doc_id: str, expected_version: int, xml: str, actor: str = "local", summary: str = "Document updated"):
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
            db.execute("INSERT INTO change_tracking VALUES(?,?,?,?,?,?,?)", (str(uuid4()), doc_id, expected_version, version, summary[:500], actor, now))
            self._audit(db, doc_id, actor, "document_updated", f"version={version}")
        return self.get_document(doc_id)

    def revisions(self, doc_id: str):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT id,document_id,version,actor,created_at FROM revisions WHERE document_id=? ORDER BY version DESC", (doc_id,))]

    def change_history(self, doc_id: str):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT id,before_version,after_version,summary,actor,created_at FROM change_tracking WHERE document_id=? ORDER BY created_at DESC", (doc_id,))]

    def add_comment(self, doc_id: str, actor: str, body: str):
        body = body.strip()
        if not body:
            raise ValueError("Comment body is required")
        if self.get_document(doc_id) is None:
            raise KeyError("Document not found")
        comment_id, now = str(uuid4()), self._now()
        with self._connect() as db:
            db.execute("INSERT INTO comments VALUES(?,?,?,?,?,?)", (comment_id, doc_id, actor, body, 0, now))
            self._audit(db, doc_id, actor, "comment_added", body[:500])
        return self.get_comment(comment_id)

    def get_comment(self, comment_id: str):
        with self._connect() as db:
            row = db.execute("SELECT * FROM comments WHERE id=?", (comment_id,)).fetchone()
        return dict(row) if row else None

    def comments(self, doc_id: str):
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM comments WHERE document_id=? ORDER BY created_at DESC", (doc_id,))]

    def resolve_comment(self, comment_id: str, actor: str):
        with self._connect() as db:
            row = db.execute("SELECT document_id FROM comments WHERE id=?", (comment_id,)).fetchone()
            if row is None:
                raise KeyError("Comment not found")
            db.execute("UPDATE comments SET resolved=1 WHERE id=?", (comment_id,))
            self._audit(db, row["document_id"], actor, "comment_resolved", comment_id)
        return self.get_comment(comment_id)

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
