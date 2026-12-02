# backend/models/db.py
# PURPOSE: SQLite connection helper and schema initialization/migration utilities.

import os
import sqlite3
from contextlib import contextmanager
from flask import current_app, g, has_app_context

from config import BASE_DIR, Config

SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")


def get_db_path(db_path: str | None = None) -> str:
    """Return the active SQLite database path from argument, Flask config, or Config."""
    if db_path:
        return db_path
    try:
        return current_app.config["DATABASE_PATH"]
    except RuntimeError:
        return Config.DATABASE_PATH


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with row dictionary access, foreign keys, and safe pragmas."""
    resolved_path = get_db_path(db_path)
    parent_dir = os.path.dirname(resolved_path)
    if parent_dir and not os.path.isdir(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)

    conn = sqlite3.connect(resolved_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    return conn


def get_db() -> sqlite3.Connection:
    """Return a per-request database connection stored on Flask's g object."""
    if "db" not in g:
        g.db = get_connection()
    return g.db


def close_db(exception=None) -> None:
    """Close the per-request database connection at the end of a request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def db_session(db_path: str | None = None, conn: sqlite3.Connection | None = None):
    """
    Yield an active SQLite connection.
    - If `conn` is provided, reuse it without closing.
    - If inside a Flask request and using the app's configured DB, reuse `get_db()` (`g.db`).
    - Otherwise (CLI scripts or isolated test `db_path`), open and close a connection.
    """
    if conn is not None:
        yield conn
        return

    if has_app_context():
        app_db_path = current_app.config.get("DATABASE_PATH")
        if db_path is None or db_path == app_db_path:
            yield get_db()
            return

    local_conn = get_connection(db_path)
    try:
        yield local_conn
    finally:
        local_conn.close()


def _ensure_table_columns(
    conn: sqlite3.Connection, table_name: str, migrations: dict[str, str]
) -> None:
    """Safely add missing columns to an existing SQLite table."""
    existing_cols = {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    for col_name, col_def in migrations.items():
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def};")


def _ensure_schema_migrations(conn: sqlite3.Connection) -> None:
    """Ensure all alignment columns exist on pre-existing SQLite databases."""
    _ensure_table_columns(
        conn,
        "complaints",
        {
            "location": "TEXT NOT NULL DEFAULT 'General Zone (Demo)'",
            "language": "TEXT NOT NULL DEFAULT 'English'",
            "reopened_count": "INTEGER NOT NULL DEFAULT 0",
            "post_resolution_repeat": "INTEGER NOT NULL DEFAULT 0",
        },
    )
    _ensure_table_columns(
        conn,
        "ai_analyses",
        {
            "classification_reason": "TEXT DEFAULT ''",
            "similarity_details": "TEXT DEFAULT '[]'",
            "repeat_pattern_summary": "TEXT DEFAULT ''",
            "analysis_source": "TEXT DEFAULT 'AI (Gemini)'",
            "root_cause_hypotheses": "TEXT DEFAULT '[]'",
            "root_cause_confidence": "TEXT DEFAULT ''",
            "root_cause_source": "TEXT DEFAULT ''",
            "recommendations_json": "TEXT DEFAULT '[]'",
            "verification_status": "TEXT NOT NULL DEFAULT 'Pending'",
            "admin_feedback": "TEXT DEFAULT ''",
            "verified_by": "TEXT DEFAULT ''",
            "verified_at": "TEXT DEFAULT ''",
            "recommendation_decision": "TEXT NOT NULL DEFAULT 'Pending'",
            "recommendation_feedback": "TEXT DEFAULT ''",
            "language_note": "TEXT DEFAULT ''",
        },
    )
    _ensure_table_columns(
        conn,
        "preventive_interventions",
        {
            "category": "TEXT DEFAULT ''",
            "prevention_mechanism": "TEXT DEFAULT ''",
            "source": "TEXT DEFAULT 'Admin-Created'",
            "intervention_date": "TEXT DEFAULT ''",
            "completed_at": "TEXT DEFAULT ''",
            "notes": "TEXT DEFAULT ''",
        },
    )
    conn.execute(
        "UPDATE preventive_interventions SET intervention_date = substr(created_at, 1, 10) "
        "WHERE intervention_date IS NULL OR intervention_date = '';"
    )


def init_db(db_path: str | None = None) -> None:
    """Create all tables defined in database/schema.sql and run safe migrations."""
    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(f"Database schema file not found: {SCHEMA_PATH}")

    with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
        schema_sql = schema_file.read()

    conn = get_connection(db_path)
    try:
        conn.executescript(schema_sql)
        _ensure_schema_migrations(conn)
        conn.commit()
    finally:
        conn.close()
