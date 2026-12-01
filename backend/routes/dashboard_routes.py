# backend/routes/dashboard_routes.py
# PURPOSE: Handles the homepage dashboard, repeat monitor, preventive interventions
#          tracker, and summary statistics API.

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from config import Config
from backend.services.analytics_service import (
    create_tracked_intervention,
    get_dashboard_summary,
    get_interventions_overview,
    update_tracked_intervention_status,
)
from backend.services.complaint_service import get_recent_complaints
from backend.services.repeat_detector import get_repeat_overview
from backend.utils.validators import (
    validate_intervention_form,
    validate_intervention_status,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def home():
    """Render the homepage with a clean, professional grievance dashboard layout."""
    summary = get_dashboard_summary()
    recent_complaints = summary.get("recent_complaints") or get_recent_complaints(limit=6)
    return render_template(
        "index.html",
        summary=summary,
        recent_complaints=recent_complaints,
    )


@dashboard_bp.route("/dashboard")
def dashboard_alias():
    """Alias route for /dashboard."""
    return home()


@dashboard_bp.route("/dashboard/repeats")
def repeat_monitor():
    """Render the Repeat Complaint Monitor showing grouped clusters and recurring patterns."""
    overview = get_repeat_overview()
    return render_template("dashboard/repeat_monitor.html", overview=overview)


@dashboard_bp.route("/dashboard/interventions", methods=["GET"])
def interventions_hub():
    """Render the Root-Cause Verification & Preventive Interventions Tracker."""
    status_filter = request.args.get("status", "").strip()
    overview = get_interventions_overview(status_filter=status_filter or None)
    return render_template(
        "dashboard/interventions.html",
        overview=overview,
        departments=Config.DEPARTMENTS,
        status_filter=status_filter,
        form_data={
            "complaint_id": "",
            "action_title": "",
            "department": "",
            "priority": "High",
            "status": "Planned",
            "intervention_date": "",
            "recommendation": "",
            "prevention_mechanism": "",
        },
        errors={},
    )


@dashboard_bp.route("/dashboard/interventions/create", methods=["POST"])
def create_intervention_route():
    """Create a tracked preventive intervention from a complaint or the interventions hub."""
    form_data = {
        "complaint_id": request.form.get("complaint_id", ""),
        "action_title": request.form.get("action_title", ""),
        "recommendation": request.form.get("recommendation", ""),
        "prevention_mechanism": request.form.get("prevention_mechanism", ""),
        "department": request.form.get("department", ""),
        "priority": request.form.get("priority", "Medium"),
        "status": request.form.get("status", "Planned"),
        "intervention_date": request.form.get("intervention_date", ""),
    }
    source = (request.form.get("source") or "Admin-Created").strip()
    raw_analysis_id = request.form.get("analysis_id", "").strip()
    analysis_id = int(raw_analysis_id) if raw_analysis_id.isdigit() else None
    next_url = request.form.get("next", "")

    is_valid, errors, cleaned = validate_intervention_form(form_data)
    if not is_valid:
        if next_url and next_url.startswith("/"):
            first_error = next(iter(errors.values()))
            flash(f"Could not create intervention: {first_error}", "error")
            return redirect(next_url)

        overview = get_interventions_overview()
        flash("Please fix the highlighted intervention fields.", "error")
        return (
            render_template(
                "dashboard/interventions.html",
                overview=overview,
                departments=Config.DEPARTMENTS,
                status_filter="",
                form_data=form_data,
                errors=errors,
            ),
            400,
        )

    created = create_tracked_intervention(
        cleaned,
        analysis_id=analysis_id,
        source=source,
    )
    if not created:
        flash("Linked complaint was not found.", "error")
        return redirect(next_url or url_for("dashboard.interventions_hub"))

    flash(f"Preventive intervention '{created['action_title']}' created.", "success")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect(url_for("dashboard.interventions_hub"))


@dashboard_bp.route("/dashboard/interventions/<int:intervention_id>/status", methods=["POST"])
def update_intervention_status_route(intervention_id: int):
    """Update status (Planned, In Progress, Completed) and notes for an intervention."""
    new_status = (request.form.get("status") or "").strip()
    notes = request.form.get("notes")
    next_url = request.form.get("next", "")

    if not validate_intervention_status(new_status):
        flash("Invalid intervention status selected.", "error")
        return redirect(next_url or url_for("dashboard.interventions_hub"))

    updated = update_tracked_intervention_status(
        intervention_id=intervention_id,
        status=new_status,
        notes=notes,
    )
    if not updated:
        flash("Intervention record not found.", "error")
    else:
        flash(f"Intervention status updated to '{new_status}'.", "success")

    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect(url_for("dashboard.interventions_hub"))


@dashboard_bp.route("/dashboard/api/stats")
def dashboard_stats_api():
    """Return dashboard summary metrics as JSON."""
    summary = get_dashboard_summary()
    return jsonify(summary), 200
