# backend/models/user.py
# PURPOSE: Database operations for the 'users' table.

from backend.models.db import get_connection


def create_user(
    name: str,
    email: str,
    password_hash: str,
    role: str = "user",
    department: str = "General Administration",
    db_path: str | None = None,
) -> int:
    """Insert a new user and return its generated ID."""
    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, role, department)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, email, password_hash, role, department),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_user_by_email(email: str, db_path: str | None = None) -> dict | None:
    """Fetch a single user record by email address."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_all_users(db_path: str | None = None) -> list[dict]:
    """Return all users without exposing password hashes."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT id, name, email, role, department, created_at FROM users ORDER BY id ASC"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
