# backend/models/complaint.py
# PURPOSE: Database operations for the 'complaints' table.

from backend.models.db import get_connection


def insert_complaint(
    title: str,
    description: str,
    category: str,
    department: str,
    location: str = "General Zone (Demo)",
    language: str = "English",
    submitted_by: str = "Anonymous",
    status: str = "Open",
    user_id: int | None = None,
    is_repeat: int = 0,
    reopened_count: int = 0,
    post_resolution_repeat: int = 0,
    created_at: str | None = None,
    db_path: str | None = None,
) -> int:
    """Insert a new complaint row and return the new complaint ID."""
    conn = get_connection(db_path)
    try:
        if created_at:
            cursor = conn.execute(
                """
                INSERT INTO complaints (
                    title, description, category, status, department,
                    location, language, submitted_by, user_id,
                    is_repeat, reopened_count, post_resolution_repeat, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    description,
                    category,
                    status,
                    department,
                    location or "General Zone (Demo)",
                    language or "English",
                    submitted_by,
                    user_id,
                    is_repeat,
                    reopened_count,
                    post_resolution_repeat,
                    created_at,
                ),
            )
        else:
            cursor = conn.execute(
                """
                INSERT INTO complaints (
                    title, description, category, status, department,
                    location, language, submitted_by, user_id,
                    is_repeat, reopened_count, post_resolution_repeat
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    description,
                    category,
                    status,
                    department,
                    location or "General Zone (Demo)",
                    language or "English",
                    submitted_by,
                    user_id,
                    is_repeat,
                    reopened_count,
                    post_resolution_repeat,
                ),
            )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def fetch_complaints(
    status: str | None = None,
    category: str | None = None,
    department: str | None = None,
    location: str | None = None,
    search: str | None = None,
    is_repeat: int | None = None,
    limit: int | None = None,
    db_path: str | None = None,
) -> list[dict]:
    """Query complaints with optional filters and keyword search."""
    query = "SELECT * FROM complaints WHERE 1=1"
    params: list = []

    if status:
        query += " AND status = ?"
        params.append(status)

    if category:
        query += " AND category = ?"
        params.append(category)

    if department:
        query += " AND department = ?"
        params.append(department)

    if location:
        query += " AND location = ?"
        params.append(location)

    if is_repeat is not None:
        query += " AND is_repeat = ?"
        params.append(int(is_repeat))

    if search:
        query += (
            " AND (title LIKE ? OR description LIKE ? OR department LIKE ? "
            "OR location LIKE ? OR submitted_by LIKE ?)"
        )
        pattern = f"%{search}%"
        params.extend([pattern, pattern, pattern, pattern, pattern])

    query += " ORDER BY datetime(created_at) DESC, id DESC"

    if limit is not None and limit > 0:
        query += " LIMIT ?"
        params.append(limit)

    conn = get_connection(db_path)
    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def fetch_complaint_by_id(complaint_id: int, db_path: str | None = None) -> dict | None:
    """Fetch a single complaint record by ID."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM complaints WHERE id = ?",
            (complaint_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_complaint_status_db(
    complaint_id: int, status: str, db_path: str | None = None
) -> tuple[bool, bool]:
    """
    Update complaint status. If transitioning from 'Resolved' back to 'Open' or
    'In Progress', increment reopened_count and flag post_resolution_repeat=1.
    Returns (updated_ok, was_reopened).
    """
    conn = get_connection(db_path)
    try:
        existing = conn.execute(
            "SELECT status, reopened_count FROM complaints WHERE id = ?",
            (complaint_id,),
        ).fetchone()
        if not existing:
            return False, False

        was_reopened = existing["status"] == "Resolved" and status in ("Open", "In Progress")
        if was_reopened:
            cursor = conn.execute(
                """
                UPDATE complaints
                SET status = ?,
                    reopened_count = COALESCE(reopened_count, 0) + 1,
                    post_resolution_repeat = 1
                WHERE id = ?
                """,
                (status, complaint_id),
            )
        else:
            cursor = conn.execute(
                "UPDATE complaints SET status = ? WHERE id = ?",
                (status, complaint_id),
            )
        conn.commit()
        return cursor.rowcount > 0, was_reopened
    finally:
        conn.close()


def update_complaint_category_db(
    complaint_id: int, category: str, db_path: str | None = None
) -> bool:
    """Update complaint category and return True if a row was updated."""
    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            "UPDATE complaints SET category = ? WHERE id = ?",
            (category, complaint_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def update_complaint_repeat_flag_db(
    complaint_id: int,
    is_repeat: int,
    post_resolution_repeat: int | None = None,
    db_path: str | None = None,
) -> bool:
    """Update complaint repeat flag (and optionally post_resolution_repeat)."""
    conn = get_connection(db_path)
    try:
        if post_resolution_repeat is not None:
            cursor = conn.execute(
                "UPDATE complaints SET is_repeat = ?, post_resolution_repeat = ? WHERE id = ?",
                (1 if is_repeat else 0, 1 if post_resolution_repeat else 0, complaint_id),
            )
        else:
            cursor = conn.execute(
                "UPDATE complaints SET is_repeat = ? WHERE id = ?",
                (1 if is_repeat else 0, complaint_id),
            )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def count_complaints(db_path: str | None = None) -> int:
    """Return total number of complaints in the database."""
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT COUNT(*) AS total FROM complaints").fetchone()
        return int(row["total"]) if row else 0
    finally:
        conn.close()
