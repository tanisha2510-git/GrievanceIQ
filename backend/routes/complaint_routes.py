# backend/routes/complaint_routes.py
# PURPOSE: Handles complaint listing, submission, detail view, AI intelligence,
#          probable root-cause analysis, human verification, and status updates.

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from config import Config
from backend.services.analytics_service import compute_intervention_frequency_comparison
from backend.services.complaint_service import (
    analyze_and_store_complaint_intelligence,
    create_complaint,
    get_all_complaints,
    get_complaint_detail,
    record_officer_recommendation_feedback,
    run_root_cause_and_recommendations,
    update_complaint_status,
    verify_analysis_root_cause,
)
from backend.utils.validators import (
    AUTO_CATEGORY_VALUE,
    validate_complaint_form,
    validate_status,
)

complaint_bp = Blueprint("complaints", __name__, url_prefix="/complaints")


@complaint_bp.route("/", methods=["GET"])
def list_complaints():
    """Display all complaints with optional status, category, department, and search filters."""
    status_filter = request.args.get("status", "").strip()
    category_filter = request.args.get("category", "").strip()
    department_filter = request.args.get("department", "").strip()
    search_query = request.args.get("search", "").strip()

    complaints = get_all_complaints(
        status=status_filter or None,
        category=category_filter or None,
        department=department_filter or None,
        search=search_query or None,
    )

    return render_template(
        "complaint/list.html",
        complaints=complaints,
        categories=Config.COMPLAINT_CATEGORIES,
        statuses=Config.COMPLAINT_STATUSES,
        departments=Config.DEPARTMENTS,
        filters={
            "status": status_filter,
            "category": category_filter,
            "department": department_filter,
            "search": search_query,
        },
    )


@complaint_bp.route("/submit", methods=["GET", "POST"])
def submit_complaint():
    """Render the complaint submission form and handle new submissions with AI triage."""
    form_data = {
        "title": "",
        "description": "",
        "category": AUTO_CATEGORY_VALUE,
        "department": "",
        "location": "General Zone (Demo)",
        "language": "Auto-Detect",
        "submitted_by": "",
    }
    errors: dict[str, str] = {}

    if request.method == "POST":
        form_data = {
            "title": request.form.get("title", ""),
            "description": request.form.get("description", ""),
            "category": request.form.get("category", ""),
            "department": request.form.get("department", ""),
            "location": request.form.get("location", "General Zone (Demo)"),
            "language": request.form.get("language", "Auto-Detect"),
            "submitted_by": request.form.get("submitted_by", ""),
        }
        is_valid, errors, cleaned = validate_complaint_form(form_data)

        if is_valid:
            try:
                created = create_complaint(cleaned)
                source_label = (created.get("analysis") or {}).get(
                    "analysis_source", "Intelligence"
                )
                lang_note = (created.get("analysis") or {}).get("language_note", "")
                flash(
                    f"Grievance {created['complaint_code']} ({created.get('language', 'English')}) submitted! "
                    f"Category: {created['category']} ({source_label}).",
                    "success",
                )
                if lang_note:
                    flash(lang_note, "error")
                return redirect(
                    url_for("complaints.complaint_detail", complaint_id=created["id"])
                )
            except Exception:
                flash(
                    "An unexpected error occurred while saving your grievance. Please try again.",
                    "error",
                )
                return (
                    render_template(
                        "complaint/submit.html",
                        form_data=form_data,
                        errors=errors,
                        categories=Config.COMPLAINT_CATEGORIES,
                        departments=Config.DEPARTMENTS,
                        locations=Config.DEMO_LOCATIONS,
                        languages=Config.SUPPORTED_LANGUAGES,
                        auto_category=AUTO_CATEGORY_VALUE,
                    ),
                    500,
                )

        flash("Please fix the highlighted fields before submitting.", "error")
        return (
            render_template(
                "complaint/submit.html",
                form_data=form_data,
                errors=errors,
                categories=Config.COMPLAINT_CATEGORIES,
                departments=Config.DEPARTMENTS,
                locations=Config.DEMO_LOCATIONS,
                languages=Config.SUPPORTED_LANGUAGES,
                auto_category=AUTO_CATEGORY_VALUE,
            ),
            400,
        )

    return render_template(
        "complaint/submit.html",
        form_data=form_data,
        errors=errors,
        categories=Config.COMPLAINT_CATEGORIES,
        departments=Config.DEPARTMENTS,
        locations=Config.DEMO_LOCATIONS,
        languages=Config.SUPPORTED_LANGUAGES,
        auto_category=AUTO_CATEGORY_VALUE,
    )


@complaint_bp.route("/<int:complaint_id>", methods=["GET"])
def complaint_detail(complaint_id: int):
    """Display full details for a single complaint including intelligence, root causes, and interventions."""
    complaint = get_complaint_detail(complaint_id)
    if not complaint:
        abort(404)

    all_complaints = get_all_complaints()
    for item in complaint.get("interventions", []):
        item["frequency_comparison"] = compute_intervention_frequency_comparison(
            item, all_complaints=all_complaints
        )

    return render_template(
        "complaint/detail.html",
        complaint=complaint,
        statuses=Config.COMPLAINT_STATUSES,
        departments=Config.DEPARTMENTS,
    )


@complaint_bp.route("/<int:complaint_id>/analyze", methods=["POST"])
def analyze_complaint_route(complaint_id: int):
    """Run or refresh AI Categorization, Similarity, and Repeat Detection for a complaint."""
    complaint = get_complaint_detail(complaint_id)
    if not complaint:
        abort(404)

    auto_cat = request.form.get("apply_category") == "1"
    result = analyze_and_store_complaint_intelligence(
        complaint_id,
        auto_assign_category=auto_cat,
    )
    source = (result or {}).get("analysis_source", "Analysis")
    flash(
        f"Intelligence updated for {complaint['complaint_code']} using {source}.",
        "success",
    )
    return redirect(url_for("complaints.complaint_detail", complaint_id=complaint_id))


@complaint_bp.route("/<int:complaint_id>/root-cause", methods=["POST"])
def generate_root_cause_route(complaint_id: int):
    """Generate probable root-cause hypotheses and preventive recommendations for a complaint group."""
    complaint = get_complaint_detail(complaint_id)
    if not complaint:
        abort(404)

    result = run_root_cause_and_recommendations(complaint_id)
    rc_source = (result or {}).get("root_cause", {}).get("source", "Analysis")
    flash(
        f"Probable root-cause hypotheses and preventive recommendations generated for "
        f"{complaint['complaint_code']} ({rc_source}). Status set to Pending for administrator review.",
        "success",
    )
    return redirect(url_for("complaints.complaint_detail", complaint_id=complaint_id))


@complaint_bp.route("/<int:complaint_id>/verify-root-cause", methods=["POST"])
def verify_root_cause_route(complaint_id: int):
    """Allow an administrator to mark a probable root cause as Verified, Rejected, or Pending."""
    complaint = get_complaint_detail(complaint_id)
    if not complaint:
        abort(404)

    verification_status = (request.form.get("verification_status") or "").strip()
    admin_feedback = request.form.get("admin_feedback", "")
    verified_by = request.form.get("verified_by", "Administrator")
    next_url = request.form.get("next", "")

    ok, msg = verify_analysis_root_cause(
        complaint_id=complaint_id,
        verification_status=verification_status,
        admin_feedback=admin_feedback,
        verified_by=verified_by,
    )
    flash(msg, "success" if ok else "error")

    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect(url_for("complaints.complaint_detail", complaint_id=complaint_id))


@complaint_bp.route("/<int:complaint_id>/recommendation-feedback", methods=["POST"])
def recommendation_feedback_route(complaint_id: int):
    """Record officer feedback on AI-suggested preventive recommendations."""
    complaint = get_complaint_detail(complaint_id)
    if not complaint:
        abort(404)

    decision = (request.form.get("recommendation_decision") or "").strip()
    feedback = request.form.get("recommendation_feedback", "")
    next_url = request.form.get("next", "")

    ok, msg = record_officer_recommendation_feedback(
        complaint_id=complaint_id,
        recommendation_decision=decision,
        recommendation_feedback=feedback,
    )
    flash(msg, "success" if ok else "error")

    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect(url_for("complaints.complaint_detail", complaint_id=complaint_id))


@complaint_bp.route("/<int:complaint_id>/status", methods=["POST"])
def change_status(complaint_id: int):
    """Update the status of an existing complaint and track reopening signals."""
    complaint = get_complaint_detail(complaint_id)
    if not complaint:
        abort(404)

    new_status = (request.form.get("status") or "").strip()
    if not validate_status(new_status):
        flash("Invalid status selected.", "error")
        return redirect(url_for("complaints.complaint_detail", complaint_id=complaint_id))

    _, was_reopened = update_complaint_status(complaint_id, new_status)
    if was_reopened:
        flash(
            f"Status for {complaint['complaint_code']} updated to '{new_status}'. "
            f"Resolution Quality Warning: Previously resolved complaint was reopened.",
            "error",
        )
    else:
        flash(
            f"Status for {complaint['complaint_code']} updated to '{new_status}'.",
            "success",
        )
    return redirect(url_for("complaints.complaint_detail", complaint_id=complaint_id))
