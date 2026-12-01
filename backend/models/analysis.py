# backend/models/analysis.py
# PURPOSE: Database operations for 'ai_analyses' (including root-cause hypotheses
#          and administrator verification) and 'preventive_interventions'.

import json
from datetime import datetime
from backend.models.db import get_connection


def _safe_json_list(raw_val: str | list | None) -> list:
    """Parse a JSON list safely, returning [] on invalid or empty input."""
    if isinstance(raw_val, list):
        return raw_val
    if not raw_val:
        return []
    try:
        parsed = json.loads(raw_val)
        return parsed if isinstance(parsed, list) else []
    except (TypeError, ValueError):
        return []


def _hydrate_analysis_row(row) -> dict | None:
    """Convert a sqlite3.Row from ai_analyses into a dict with parsed JSON fields."""
    if not row:
        return None
    item = dict(row)
    item["parsed_similarity_details"] = _safe_json_list(item.get("similarity_details"))
    item["parsed_root_cause_hypotheses"] = _safe_json_list(
        item.get("root_cause_hypotheses")
    )
    item["parsed_recommendations"] = _safe_json_list(item.get("recommendations_json"))
    if not item.get("verification_status"):
        item["verification_status"] = "Pending"
    return item


def insert_ai_analysis(
    complaint_id: int,
    predicted_category: str,
    root_cause: str = "",
    summary: str = "",
    confidence_score: float = 0.0,
    similar_complaint_ids: str = "",
    classification_reason: str = "",
    similarity_details: list[dict] | str = "[]",
    repeat_pattern_summary: str = "",
    analysis_source: str = "AI (Gemini)",
    root_cause_hypotheses: list[dict] | str = "[]",
    root_cause_confidence: str = "",
    root_cause_source: str = "",
    recommendations_json: list[dict] | str = "[]",
    verification_status: str = "Pending",
    admin_feedback: str = "",
    verified_by: str = "",
    verified_at: str = "",
    recommendation_decision: str = "Pending",
    recommendation_feedback: str = "",
    language_note: str = "",
    db_path: str | None = None,
) -> int:
    """Insert an AI analysis record linked to a complaint."""
    similarity_str = (
        json.dumps(similarity_details)
        if isinstance(similarity_details, (list, dict))
        else (similarity_details or "[]")
    )
    hypotheses_str = (
        json.dumps(root_cause_hypotheses)
        if isinstance(root_cause_hypotheses, (list, dict))
        else (root_cause_hypotheses or "[]")
    )
    recs_str = (
        json.dumps(recommendations_json)
        if isinstance(recommendations_json, (list, dict))
        else (recommendations_json or "[]")
    )

    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO ai_analyses (
                complaint_id,
                predicted_category,
                classification_reason,
                root_cause,
                root_cause_hypotheses,
                root_cause_confidence,
                root_cause_source,
                recommendations_json,
                verification_status,
                admin_feedback,
                verified_by,
                verified_at,
                recommendation_decision,
                recommendation_feedback,
                language_note,
                summary,
                confidence_score,
                similar_complaint_ids,
                similarity_details,
                repeat_pattern_summary,
                analysis_source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                complaint_id,
                predicted_category,
                classification_reason,
                root_cause,
                hypotheses_str,
                root_cause_confidence,
                root_cause_source,
                recs_str,
                verification_status or "Pending",
                admin_feedback,
                verified_by,
                verified_at,
                recommendation_decision or "Pending",
                recommendation_feedback,
                language_note,
                summary,
                float(confidence_score or 0.0),
                similar_complaint_ids,
                similarity_str,
                repeat_pattern_summary,
                analysis_source,
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def update_analysis_root_cause_fields(
    analysis_id: int,
    root_cause: str,
    root_cause_hypotheses: list[dict],
    root_cause_confidence: str,
    root_cause_source: str,
    recommendations_json: list[dict],
    db_path: str | None = None,
) -> bool:
    """
    Update root-cause hypotheses and AI-suggested recommendations on an analysis row.
    Resets verification_status to 'Pending' whenever new AI hypotheses are generated
    so AI output is never automatically marked as Verified.
    """
    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            """
            UPDATE ai_analyses
            SET root_cause = ?,
                root_cause_hypotheses = ?,
                root_cause_confidence = ?,
                root_cause_source = ?,
                recommendations_json = ?,
                verification_status = 'Pending',
                admin_feedback = '',
                verified_by = '',
                verified_at = ''
            WHERE id = ?
            """,
            (
                root_cause,
                json.dumps(root_cause_hypotheses),
                root_cause_confidence,
                root_cause_source,
                json.dumps(recommendations_json),
                analysis_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def update_analysis_verification(
    analysis_id: int,
    verification_status: str,
    admin_feedback: str = "",
    verified_by: str = "Administrator",
    db_path: str | None = None,
) -> bool:
    """Persist administrator verification decision and feedback for an AI analysis."""
    timestamp = (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if verification_status in ("Verified", "Rejected")
        else ""
    )
    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            """
            UPDATE ai_analyses
            SET verification_status = ?,
                admin_feedback = ?,
                verified_by = ?,
                verified_at = ?
            WHERE id = ?
            """,
            (
                verification_status,
                (admin_feedback or "").strip(),
                (verified_by or "Administrator").strip(),
                timestamp,
                analysis_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def update_recommendation_feedback(
    analysis_id: int,
    recommendation_decision: str,
    recommendation_feedback: str = "",
    db_path: str | None = None,
) -> bool:
    """Record officer decision (Accepted, Rejected, Modified, Pending) and feedback on AI recommendations."""
    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            """
            UPDATE ai_analyses
            SET recommendation_decision = ?,
                recommendation_feedback = ?
            WHERE id = ?
            """,
            (
                recommendation_decision,
                (recommendation_feedback or "").strip(),
                analysis_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def fetch_analysis_by_complaint(
    complaint_id: int, db_path: str | None = None
) -> dict | None:
    """Return the latest AI analysis for a given complaint ID."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            """
            SELECT * FROM ai_analyses
            WHERE complaint_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (complaint_id,),
        ).fetchone()
        return _hydrate_analysis_row(row)
    finally:
        conn.close()


def fetch_analysis_by_id(analysis_id: int, db_path: str | None = None) -> dict | None:
    """Fetch a single ai_analyses record by ID."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM ai_analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()
        return _hydrate_analysis_row(row)
    finally:
        conn.close()


def fetch_all_latest_analyses(db_path: str | None = None) -> dict[int, dict]:
    """Return a mapping of complaint_id -> latest ai_analyses row."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT a.*
            FROM ai_analyses a
            INNER JOIN (
                SELECT complaint_id, MAX(id) AS max_id
                FROM ai_analyses
                GROUP BY complaint_id
            ) latest ON a.id = latest.max_id
            ORDER BY a.id DESC
            """
        ).fetchall()
        analyses: dict[int, dict] = {}
        for row in rows:
            hydrated = _hydrate_analysis_row(row)
            if hydrated:
                analyses[hydrated["complaint_id"]] = hydrated
        return analyses
    finally:
        conn.close()


def insert_preventive_intervention(
    complaint_id: int,
    department: str,
    action_title: str,
    recommendation: str,
    priority: str = "Medium",
    status: str = "Planned",
    analysis_id: int | None = None,
    category: str = "",
    prevention_mechanism: str = "",
    source: str = "Admin-Created",
    intervention_date: str | None = None,
    notes: str = "",
    db_path: str | None = None,
) -> int:
    """Insert a preventive intervention linked to a complaint."""
    effective_date = (intervention_date or "").strip() or datetime.now().strftime("%Y-%m-%d")
    completed_at = (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status == "Completed" else ""
    )

    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO preventive_interventions (
                complaint_id,
                analysis_id,
                department,
                category,
                action_title,
                recommendation,
                prevention_mechanism,
                priority,
                status,
                source,
                intervention_date,
                completed_at,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                complaint_id,
                analysis_id,
                department,
                category,
                action_title,
                recommendation,
                prevention_mechanism,
                priority,
                status,
                source,
                effective_date,
                completed_at,
                notes,
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def fetch_interventions_by_complaint(
    complaint_id: int, db_path: str | None = None
) -> list[dict]:
    """Return all preventive interventions linked to a complaint."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT * FROM preventive_interventions
            WHERE complaint_id = ?
            ORDER BY id DESC
            """,
            (complaint_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def fetch_all_interventions(
    status: str | None = None, db_path: str | None = None
) -> list[dict]:
    """Return all tracked preventive interventions joined with complaint title & category."""
    query = """
        SELECT
            pi.*,
            c.title AS complaint_title,
            c.category AS complaint_category
        FROM preventive_interventions pi
        LEFT JOIN complaints c ON pi.complaint_id = c.id
        WHERE 1=1
    """
    params: list = []
    if status:
        query += " AND pi.status = ?"
        params.append(status)

    query += " ORDER BY date(pi.intervention_date) DESC, pi.id DESC"

    conn = get_connection(db_path)
    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def fetch_intervention_by_id(
    intervention_id: int, db_path: str | None = None
) -> dict | None:
    """Fetch a single preventive intervention by ID."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM preventive_interventions WHERE id = ?",
            (intervention_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_intervention_status_db(
    intervention_id: int,
    status: str,
    notes: str | None = None,
    db_path: str | None = None,
) -> bool:
    """Update status (Planned, In Progress, Completed) and optional notes for an intervention."""
    completed_at = (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status == "Completed" else ""
    )
    conn = get_connection(db_path)
    try:
        if notes is not None:
            cursor = conn.execute(
                """
                UPDATE preventive_interventions
                SET status = ?, completed_at = ?, notes = ?
                WHERE id = ?
                """,
                (status, completed_at, notes.strip(), intervention_id),
            )
        else:
            cursor = conn.execute(
                """
                UPDATE preventive_interventions
                SET status = ?, completed_at = ?
                WHERE id = ?
                """,
                (status, completed_at, intervention_id),
            )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()
