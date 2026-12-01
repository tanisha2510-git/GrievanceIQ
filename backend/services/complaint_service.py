# backend/services/complaint_service.py
# PURPOSE: Business logic for creating, reading, updating complaints and
#          orchestrating Step 2 (Complaint Intelligence) & Step 3
#          (Probable Root-Cause Analysis, Preventive Recommendations, and Human Verification).

from flask import current_app

from ai.classifier import classify_complaint
from ai.recommendation_engine import generate_recommendations
from ai.root_cause_analyzer import analyze_root_causes
from backend.services.analytics_service import compute_intervention_frequency_comparison
from backend.models.analysis import (
    fetch_analysis_by_complaint,
    fetch_interventions_by_complaint,
    insert_ai_analysis,
    update_analysis_root_cause_fields,
    update_analysis_verification,
    update_recommendation_feedback,
)
from backend.models.complaint import (
    fetch_complaint_by_id,
    fetch_complaints,
    insert_complaint,
    update_complaint_category_db,
    update_complaint_repeat_flag_db,
    update_complaint_status_db,
)
from backend.services.repeat_detector import (
    detect_repeat_pattern,
    find_similar_complaints,
)
from backend.utils.helpers import (
    detect_language,
    format_complaint_code,
    format_date,
    truncate_text,
)
from backend.utils.validators import (
    AUTO_CATEGORY_VALUE,
    validate_recommendation_decision,
    validate_verification_status,
)


def _is_ai_enabled(override: bool | None = None) -> bool:
    """Check whether live Gemini AI calls are enabled in app config."""
    if override is not None:
        return override
    try:
        return bool(current_app.config.get("AI_ENABLED", True))
    except RuntimeError:
        return True


def _enrich_complaint(complaint: dict) -> dict:
    """Attach display helpers (formatted ID, date, short description) to a complaint dict."""
    enriched = dict(complaint)
    enriched["complaint_code"] = format_complaint_code(complaint["id"])
    enriched["formatted_date"] = format_date(complaint.get("created_at"))
    enriched["short_description"] = truncate_text(complaint.get("description"), 95)
    return enriched


def _resolve_analysis_source(class_result: dict, sim_result: dict) -> str:
    """Produce a transparent label indicating whether Gemini AI or fallback was used."""
    c_fallback = bool(class_result.get("used_fallback"))
    s_fallback = bool(sim_result.get("used_fallback"))
    if not c_fallback and not s_fallback:
        return "AI (Gemini)"
    if c_fallback and s_fallback:
        return "Fallback (TF-IDF / Keyword)"
    if not c_fallback and s_fallback:
        return "AI Classification (Gemini) + Fallback Similarity (TF-IDF)"
    return "Fallback Classification + AI Similarity (Gemini)"


def analyze_and_store_complaint_intelligence(
    complaint_id: int,
    auto_assign_category: bool = False,
    use_ai: bool | None = None,
    db_path: str | None = None,
) -> dict | None:
    """
    Run Step 2 AI Complaint Intelligence on an existing complaint and store results:
      1. AI Complaint Categorization (+ explanation)
      2. Similar Complaint Detection (semantic or TF-IDF cosine fallback)
      3. Repeat Complaint Pattern Detection (category + department + similarity)
    Preserves any existing Step 3 root-cause hypotheses & human verification fields.
    """
    complaint = fetch_complaint_by_id(complaint_id, db_path=db_path)
    if not complaint:
        return None

    ai_active = _is_ai_enabled(use_ai)

    # Feature 1: Categorization
    class_result = classify_complaint(
        complaint["title"],
        complaint["description"],
        use_ai=ai_active,
    )

    if auto_assign_category:
        assigned_category = class_result["category"]
        update_complaint_category_db(complaint_id, assigned_category, db_path=db_path)
        complaint["category"] = assigned_category

    # Feature 2: Similar Complaint Detection
    all_complaints = fetch_complaints(db_path=db_path)
    sim_result = find_similar_complaints(
        complaint,
        candidates=all_complaints,
        use_ai=ai_active,
        top_k=5,
        db_path=db_path,
    )

    # Feature 3: Repeat Complaint Pattern Detection
    repeat_result = detect_repeat_pattern(complaint, sim_result, all_complaints)
    has_resolved_match = any(
        m.get("status") == "Resolved" for m in sim_result.get("matches", [])
    )
    post_res_flag = 1 if (has_resolved_match or complaint.get("post_resolution_repeat") == 1) else 0
    update_complaint_repeat_flag_db(
        complaint_id,
        1 if repeat_result["is_repeat"] else 0,
        post_resolution_repeat=post_res_flag,
        db_path=db_path,
    )

    existing_analysis = fetch_analysis_by_complaint(complaint_id, db_path=db_path)
    similar_ids_str = ",".join(str(m["id"]) for m in sim_result["matches"])
    analysis_source = _resolve_analysis_source(class_result, sim_result)
    language_note = (
        class_result.get("language_note")
        or sim_result.get("language_note")
        or ""
    )

    insert_ai_analysis(
        complaint_id=complaint_id,
        predicted_category=class_result["category"],
        classification_reason=class_result["explanation"],
        root_cause=(existing_analysis or {}).get("root_cause", ""),
        root_cause_hypotheses=(existing_analysis or {}).get("root_cause_hypotheses", "[]"),
        root_cause_confidence=(existing_analysis or {}).get("root_cause_confidence", ""),
        root_cause_source=(existing_analysis or {}).get("root_cause_source", ""),
        recommendations_json=(existing_analysis or {}).get("recommendations_json", "[]"),
        verification_status=(existing_analysis or {}).get("verification_status", "Pending"),
        admin_feedback=(existing_analysis or {}).get("admin_feedback", ""),
        verified_by=(existing_analysis or {}).get("verified_by", ""),
        verified_at=(existing_analysis or {}).get("verified_at", ""),
        recommendation_decision=(existing_analysis or {}).get("recommendation_decision", "Pending"),
        recommendation_feedback=(existing_analysis or {}).get("recommendation_feedback", ""),
        language_note=language_note,
        summary=repeat_result["pattern_summary"],
        confidence_score=class_result["confidence"],
        similar_complaint_ids=similar_ids_str,
        similarity_details=sim_result["matches"],
        repeat_pattern_summary=repeat_result["pattern_summary"],
        analysis_source=analysis_source,
        db_path=db_path,
    )

    return {
        "classification": class_result,
        "similarity": sim_result,
        "repeat": repeat_result,
        "analysis_source": analysis_source,
    }


def run_root_cause_and_recommendations(
    complaint_id: int,
    use_ai: bool | None = None,
    db_path: str | None = None,
) -> dict | None:
    """
    Step 3 Orchestrator:
      1. Gather the target complaint plus real similar/repeated complaints from SQLite.
      2. Generate grounded probable root-cause hypotheses (never confirmed facts).
      3. Generate practical preventive recommendations with department, priority, and mechanism.
      4. Persist hypotheses & recommendations with verification_status='Pending'.
    """
    complaint = fetch_complaint_by_id(complaint_id, db_path=db_path)
    if not complaint:
        return None

    ai_active = _is_ai_enabled(use_ai)

    # Ensure a base analysis row exists so we have real similarity matches if not yet analyzed
    analysis = fetch_analysis_by_complaint(complaint_id, db_path=db_path)
    if not analysis:
        analyze_and_store_complaint_intelligence(
            complaint_id,
            auto_assign_category=False,
            use_ai=ai_active,
            db_path=db_path,
        )
        analysis = fetch_analysis_by_complaint(complaint_id, db_path=db_path)

    all_complaints = fetch_complaints(db_path=db_path)
    by_id = {c["id"]: c for c in all_complaints}

    # Build real group: target complaint + semantically similar matches + same category/dept peers
    group: list[dict] = [complaint]
    seen_ids: set[int] = {complaint["id"]}

    for match in (analysis or {}).get("parsed_similarity_details", []):
        mid = match.get("id")
        if mid in by_id and mid not in seen_ids:
            group.append(by_id[mid])
            seen_ids.add(mid)

    for peer in all_complaints:
        if (
            peer["id"] not in seen_ids
            and peer["category"] == complaint["category"]
            and peer["department"] == complaint["department"]
        ):
            group.append(peer)
            seen_ids.add(peer["id"])
        if len(group) >= 8:
            break

    rc_result = analyze_root_causes(group, use_ai=ai_active)
    rec_result = generate_recommendations(
        rc_result["hypotheses"],
        category=complaint["category"],
        department=complaint["department"],
        use_ai=ai_active,
    )

    update_analysis_root_cause_fields(
        analysis_id=analysis["id"],
        root_cause=rc_result["primary_root_cause"],
        root_cause_hypotheses=rc_result["hypotheses"],
        root_cause_confidence=rc_result["confidence_level"],
        root_cause_source=rc_result["source"],
        recommendations_json=rec_result["recommendations"],
        db_path=db_path,
    )

    return {
        "analysis_id": analysis["id"],
        "group_ids": [c["id"] for c in group],
        "root_cause": rc_result,
        "recommendations": rec_result,
        "verification_status": "Pending",
    }


def verify_analysis_root_cause(
    complaint_id: int,
    verification_status: str,
    admin_feedback: str = "",
    verified_by: str = "Administrator",
    db_path: str | None = None,
) -> tuple[bool, str]:
    """
    Record an administrator's human verification decision (Verified / Rejected / Pending)
    and optional feedback on the latest analysis for a complaint.
    """
    if not validate_verification_status(verification_status):
        return False, "Verification status must be Pending, Verified, or Rejected."

    analysis = fetch_analysis_by_complaint(complaint_id, db_path=db_path)
    if not analysis:
        return False, "No root-cause analysis record exists for this complaint yet."

    has_cause = bool(
        analysis.get("root_cause") or analysis.get("parsed_root_cause_hypotheses")
    )
    if not has_cause:
        return False, "Generate a probable root-cause hypothesis before verifying."

    updated = update_analysis_verification(
        analysis_id=analysis["id"],
        verification_status=verification_status.strip(),
        admin_feedback=admin_feedback,
        verified_by=verified_by or "Administrator",
        db_path=db_path,
    )
    if not updated:
        return False, "Unable to update verification status."
    return True, f"Root-cause hypothesis marked as '{verification_status.strip()}'."


def record_officer_recommendation_feedback(
    complaint_id: int,
    recommendation_decision: str,
    recommendation_feedback: str = "",
    db_path: str | None = None,
) -> tuple[bool, str]:
    """Record officer decision (Accepted, Rejected, Modified, Pending) on AI recommendations."""
    if not validate_recommendation_decision(recommendation_decision):
        return False, "Decision must be Pending, Accepted, Rejected, or Modified."

    analysis = fetch_analysis_by_complaint(complaint_id, db_path=db_path)
    if not analysis:
        return False, "No AI analysis record exists for this complaint yet."

    updated = update_recommendation_feedback(
        analysis_id=analysis["id"],
        recommendation_decision=recommendation_decision.strip(),
        recommendation_feedback=recommendation_feedback,
        db_path=db_path,
    )
    if not updated:
        return False, "Unable to save officer recommendation feedback."
    return True, f"Recommendation decision saved as '{recommendation_decision.strip()}'."


def get_all_complaints(
    status: str | None = None,
    category: str | None = None,
    department: str | None = None,
    search: str | None = None,
    limit: int | None = None,
) -> list[dict]:
    """Retrieve and format complaints matching optional filters."""
    rows = fetch_complaints(
        status=status or None,
        category=category or None,
        department=department or None,
        search=(search or "").strip() or None,
        limit=limit,
    )
    return [_enrich_complaint(row) for row in rows]


def get_recent_complaints(limit: int = 6) -> list[dict]:
    """Return the most recent complaints for the homepage dashboard."""
    return get_all_complaints(limit=limit)


def get_complaint_detail(complaint_id: int) -> dict | None:
    """Fetch a single complaint along with stored AI intelligence and interventions."""
    complaint = fetch_complaint_by_id(complaint_id)
    if not complaint:
        return None

    enriched = _enrich_complaint(complaint)
    analysis = fetch_analysis_by_complaint(complaint_id)
    enriched["analysis"] = analysis
    enriched["interventions"] = fetch_interventions_by_complaint(complaint_id)

    all_complaints = fetch_complaints()
    for item in enriched["interventions"]:
        item["frequency_comparison"] = compute_intervention_frequency_comparison(
            item, all_complaints=all_complaints
        )
    stored_matches = (analysis or {}).get("parsed_similarity_details", [])
    sim_proxy = {"matches": stored_matches}
    enriched["repeat_info"] = detect_repeat_pattern(enriched, sim_proxy, all_complaints)
    return enriched


def create_complaint(cleaned_data: dict, use_ai: bool | None = None) -> dict:
    """
    Save a validated complaint into SQLite and automatically run
    AI Complaint Intelligence (categorization, similarity, repeat detection).
    Preserves original complaint text in Hindi or English.
    """
    raw_category = cleaned_data["category"]
    auto_detect = raw_category == AUTO_CATEGORY_VALUE
    initial_category = "Other" if auto_detect else raw_category
    detected_lang = detect_language(
        cleaned_data["title"],
        cleaned_data["description"],
        preferred=cleaned_data.get("language"),
    )

    new_id = insert_complaint(
        title=cleaned_data["title"],
        description=cleaned_data["description"],
        category=initial_category,
        department=cleaned_data["department"],
        location=cleaned_data.get("location", "General Zone (Demo)"),
        language=detected_lang,
        submitted_by=cleaned_data.get("submitted_by", "Anonymous"),
        status="Open",
    )

    analyze_and_store_complaint_intelligence(
        new_id,
        auto_assign_category=auto_detect,
        use_ai=use_ai,
    )

    return get_complaint_detail(new_id)


def update_complaint_status(complaint_id: int, new_status: str) -> tuple[bool, bool]:
    """Update the status of an existing complaint. Returns (updated_ok, was_reopened)."""
    return update_complaint_status_db(complaint_id, new_status)
