"""Stateless PostgreSQL database layer (with isolated SQLite test shim)."""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row

from app.config import get_settings

_SCHEMA_STATEMENTS_POSTGRES = [
    """
    CREATE TABLE IF NOT EXISTS organizations (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        domain TEXT NOT NULL UNIQUE,
        verification_status TEXT NOT NULL DEFAULT 'pending',
        reviewed_by TEXT,
        review_note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        org_id TEXT REFERENCES organizations(id),
        is_blacklisted BOOLEAN NOT NULL DEFAULT FALSE,
        is_disabled BOOLEAN NOT NULL DEFAULT FALSE,
        credential_version INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        csrf_token TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rate_limits (
        bucket_key TEXT PRIMARY KEY,
        attempt_count INTEGER NOT NULL,
        window_reset_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS offers (
        id TEXT PRIMARY KEY,
        offer_code TEXT NOT NULL UNIQUE,
        candidate_id TEXT REFERENCES users(id),
        candidate_email TEXT NOT NULL,
        org_id TEXT REFERENCES organizations(id),
        company_name TEXT NOT NULL,
        issued_by_hr_id TEXT REFERENCES users(id),
        source_type TEXT NOT NULL,
        role_title TEXT NOT NULL,
        ctc DOUBLE PRECISION NOT NULL,
        fixed_pay DOUBLE PRECISION NOT NULL,
        variable_pay DOUBLE PRECISION NOT NULL,
        verification_status TEXT NOT NULL,
        candidate_status TEXT NOT NULL DEFAULT 'Offered',
        blob_pathname TEXT,
        doc_mime TEXT,
        doc_sha256 TEXT,
        hmac_signature TEXT,
        deterministic_flags_json TEXT NOT NULL DEFAULT '[]',
        ai_status TEXT NOT NULL DEFAULT 'unavailable',
        ai_findings_json TEXT NOT NULL DEFAULT '{}',
        duplicate_of_offer_id TEXT,
        expires_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS consent_policies (
        candidate_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        mode TEXT NOT NULL DEFAULT 'none',
        allowed_org_ids_json TEXT NOT NULL DEFAULT '[]',
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        message TEXT NOT NULL,
        is_read BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fraud_reports (
        id TEXT PRIMARY KEY,
        reporter_id TEXT NOT NULL REFERENCES users(id),
        target_type TEXT NOT NULL,
        target_id TEXT NOT NULL,
        reason TEXT NOT NULL,
        evidence_summary TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'under_review',
        reviewed_by TEXT REFERENCES users(id),
        decision_note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        reviewed_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS blacklist_entries (
        id TEXT PRIMARY KEY,
        entity_type TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        fraud_report_id TEXT NOT NULL REFERENCES fraud_reports(id),
        reason TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active',
        created_by TEXT NOT NULL REFERENCES users(id),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS appeals (
        id TEXT PRIMARY KEY,
        blacklist_id TEXT NOT NULL REFERENCES blacklist_entries(id),
        appellant_id TEXT NOT NULL REFERENCES users(id),
        explanation TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        reviewed_by TEXT REFERENCES users(id),
        decision_note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        reviewed_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id SERIAL PRIMARY KEY,
        actor_id TEXT NOT NULL,
        action TEXT NOT NULL,
        entity_type TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        details_json TEXT NOT NULL,
        prev_hash TEXT NOT NULL,
        entry_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
]

_SCHEMA_STATEMENTS_SQLITE = [
    stmt.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    .replace("DOUBLE PRECISION", "REAL")
    for stmt in _SCHEMA_STATEMENTS_POSTGRES
]

_test_sqlite_lock = threading.Lock()
_test_sqlite_conn: sqlite3.Connection | None = None
_schema_initialized = False


class DBConnection:
    """Thin DB wrapper unifying psycopg and sqlite3 test cursor semantics."""

    def __init__(self, raw: Any, dialect: str) -> None:
        self.raw = raw
        self.dialect = dialect

    def _adapt_sql(self, sql: str) -> str:
        if self.dialect == "sqlite":
            return sql.replace("%s", "?")
        return sql

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        adapted = self._adapt_sql(sql)
        cur = self.raw.cursor()
        cur.execute(adapted, params)
        return cur

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        cur = self.execute(sql, params)
        row = cur.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        cur = self.execute(sql, params)
        rows = cur.fetchall()
        return [dict(r) for r in rows]


def reset_test_db() -> None:
    """Reset the in-memory SQLite database during isolated tests."""
    global _test_sqlite_conn, _schema_initialized
    with _test_sqlite_lock:
        if _test_sqlite_conn is not None:
            _test_sqlite_conn.close()
            _test_sqlite_conn = None
        _schema_initialized = False


def _connect_postgres(database_url: str) -> psycopg.Connection:
    last_err: Exception | None = None
    # Retry briefly to tolerate Neon cold-start wakeups cleanly.
    for attempt in range(3):
        try:
            return psycopg.connect(database_url, row_factory=dict_row, connect_timeout=10)
        except psycopg.OperationalError as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(0.5)
    raise last_err  # type: ignore[misc]


@contextmanager
def get_db() -> Iterator[DBConnection]:
    settings = get_settings()
    if settings.database_url.startswith(("postgres://", "postgresql://")):
        conn = _connect_postgres(settings.database_url)
        try:
            wrapper = DBConnection(conn, "postgres")
            yield wrapper
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    if not settings.allow_sqlite_test:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set a Neon PostgreSQL URL (or ALLOW_SQLITE_TEST=1 for tests)."
        )

    global _test_sqlite_conn
    with _test_sqlite_lock:
        if _test_sqlite_conn is None:
            _test_sqlite_conn = sqlite3.connect(":memory:", check_same_thread=False)
            _test_sqlite_conn.row_factory = sqlite3.Row
            _test_sqlite_conn.execute("PRAGMA foreign_keys = ON")
        wrapper = DBConnection(_test_sqlite_conn, "sqlite")
        try:
            yield wrapper
            _test_sqlite_conn.commit()
        except Exception:
            _test_sqlite_conn.rollback()
            raise


def ensure_schema() -> None:
    global _schema_initialized
    if _schema_initialized:
        return
    with get_db() as db:
        statements = (
            _SCHEMA_STATEMENTS_POSTGRES
            if db.dialect == "postgres"
            else _SCHEMA_STATEMENTS_SQLITE
        )
        for stmt in statements:
            db.execute(stmt)

        if db.dialect == "postgres":
            db.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS is_disabled BOOLEAN NOT NULL DEFAULT FALSE")
            db.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS credential_version INTEGER NOT NULL DEFAULT 1")
        else:
            columns = db.fetchall("PRAGMA table_info(users)")
            names = {column["name"] for column in columns}
            if "is_disabled" not in names:
                db.execute("ALTER TABLE users ADD COLUMN is_disabled BOOLEAN NOT NULL DEFAULT FALSE")
            if "credential_version" not in names:
                db.execute("ALTER TABLE users ADD COLUMN credential_version INTEGER NOT NULL DEFAULT 1")

        db.execute("CREATE INDEX IF NOT EXISTS idx_offers_org_status ON offers(org_id, verification_status)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_offers_candidate ON offers(candidate_id, verification_status)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_rate_reset ON rate_limits(window_reset_at)")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_offers_hr_active_duplicate ON offers(candidate_id, org_id, LOWER(role_title)) WHERE source_type='hr_issued' AND verification_status IN ('Verified', 'Pending Verification')")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_offers_hr_active_duplicate ON offers(candidate_id, org_id, LOWER(role_title)) WHERE source_type='hr_issued' AND verification_status IN ('Verified', 'Pending Verification')")

        required_tables = {
            "organizations", "users", "sessions", "rate_limits", "offers",
            "consent_policies", "notifications", "fraud_reports",
            "blacklist_entries", "appeals", "audit_logs",
        }
        if db.dialect == "postgres":
            rows = db.fetchall("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
            present = {row["table_name"] for row in rows}
            missing = required_tables - present
            if missing:
                raise RuntimeError("Database schema is incomplete.")
    _schema_initialized = True
