# backend/routes/analytics_routes.py
# PURPOSE: Handles the Chart.js Analytics Dashboard and JSON chart data API.

from flask import Blueprint, jsonify, render_template

from backend.services.analytics_service import get_analytics_chart_data
from backend.services.repeat_detector import get_repeat_overview

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/analytics")
def analytics_dashboard():
    """Render the Analytics Dashboard page powered by Chart.js."""
    chart_data = get_analytics_chart_data()
    return render_template("dashboard/analytics.html", chart_data=chart_data)


@analytics_bp.route("/analytics/api/data")
def analytics_api_data():
    """Return structured chart datasets as JSON for Chart.js."""
    return jsonify(get_analytics_chart_data()), 200


@analytics_bp.route("/analytics/api/repeats")
def analytics_api_repeats():
    """Return repeat complaint summary data as JSON."""
    overview = get_repeat_overview()
    return (
        jsonify(
            {
                "total_complaints": overview["total_complaints"],
                "repeat_count": overview["repeat_count"],
                "repeat_rate": overview["repeat_rate"],
                "cluster_count": len(overview["clusters"]),
                "department_patterns": overview["department_patterns"],
            }
        ),
        200,
    )
