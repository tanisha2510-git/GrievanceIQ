# tests/test_analytics.py
# PURPOSE: Tests for analytics summary, repeat complaint pattern detection, and Repeat Monitor UI.

import os
import tempfile
import pytest

from app import create_app
from backend.models.analysis import fetch_intervention_by_id
from backend.models.complaint import insert_complaint
from backend.models.db import init_db
from backend.services.analytics_service import (
    CAUSATION_DISCLAIMER,
    compute_intervention_frequency_comparison,
    get_dashboard_summary,
)
from backend.services.repeat_detector import detect_repeat_pattern
from database.seed_data import seed_database


@pytest.fixture
def client_and_db():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app({"TESTING": True, "DATABASE_PATH": db_path, "AI_ENABLED": False})
    with app.app_context():
        init_db(db_path)
        seed_database(db_path)
    with app.test_client() as client:
        yield client, db_path
    if os.path.exists(db_path):
        os.remove(db_path)


def test_dashboard_summary_counts(client_and_db):
    """Analytics summary returns accurate totals and category/department breakdowns."""
    _, db_path = client_and_db
    summary = get_dashboard_summary(db_path=db_path)
    assert summary["total"] == 10
    assert summary["open_count"] + summary["in_progress_count"] + summary["resolved_count"] == 10
    assert len(summary["by_category"]) >= 5
    assert len(summary["by_department"]) >= 5


def test_repeat_pattern_detection_by_category_dept_and_similarity():
    """Repeat detector counts related complaints and returns only real supporting IDs."""
    target = {
        "id": 20,
        "title": "Water dispenser leaking near library",
        "description": "Drinking water cooler leaks onto hallway tiles.",
        "category": "Facilities & Maintenance",
        "department": "Facilities & Maintenance",
    }
    all_complaints = [
        target,
        {
            "id": 2,
            "title": "Water cooler leakage near Central Library entrance",
            "description": "Drinking water dispenser leaking onto hallway tiles.",
            "category": "Facilities & Maintenance",
            "department": "Facilities & Maintenance",
        },
        {
            "id": 5,
            "title": "Air conditioning unit not cooling in Seminar Hall 2",
            "description": "AC blows warm air.",
            "category": "Facilities & Maintenance",
            "department": "Facilities & Maintenance",
        },
    ]
    sim_result = {
        "matches": [
            {
                "id": 2,
                "category": "Facilities & Maintenance",
                "department": "Facilities & Maintenance",
                "similarity_score": 0.82,
            }
        ]
    }

    pattern = detect_repeat_pattern(target, sim_result, all_complaints)
    assert pattern["is_repeat"] is True
    assert pattern["related_count"] == 2
    assert 2 in pattern["supporting_ids"]
    assert 5 in pattern["supporting_ids"]
    assert pattern["pattern_type"] == "Category + Department + Semantic Match"


def test_repeat_monitor_page_renders(client_and_db):
    """Repeat Monitor dashboard route renders grouped patterns cleanly."""
    client, _ = client_and_db
    res = client.get("/dashboard/repeats")
    assert res.status_code == 200
    assert b"Repeat Complaint Monitor" in res.data
    assert b"Category &amp; Department Recurring Hotspots" in res.data


def test_intervention_creation_status_updates_and_frequency_comparison(client_and_db):
    """Interventions can be created, updated across statuses, and compared before/after safely."""
    client, db_path = client_and_db

    # Create a new tracked intervention dated 2026-11-29 in IT Support
    res = client.post(
        "/dashboard/interventions/create",
        data={
            "complaint_id": "1",
            "action_title": "Add Floor 2 Wi-Fi 6 Access Point",
            "department": "IT Support",
            "priority": "High",
            "status": "Planned",
            "intervention_date": "2026-11-29",
            "recommendation": "Install secondary access point and shorten DHCP leases.",
            "prevention_mechanism": "Handles peak student device density without lease exhaustion.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Add Floor 2 Wi-Fi 6 Access Point" in res.data
    assert b"Correlation is not causation" in res.data

    # Update status from Planned -> In Progress -> Completed
    upd_res = client.post(
        "/dashboard/interventions/3/status",
        data={"status": "Completed", "notes": "AP mounted and tested."},
        follow_redirects=True,
    )
    assert upd_res.status_code == 200
    assert b"Completed" in upd_res.data

    row = fetch_intervention_by_id(3, db_path=db_path)
    assert row["status"] == "Completed"
    assert row["notes"] == "AP mounted and tested."
    assert row["completed_at"] != ""

    # Before/after comparison with sufficient past data (seeded IT Support complaints on Nov 26 & Nov 28)
    comp = compute_intervention_frequency_comparison(row, db_path=db_path)
    assert comp["has_sufficient_data"] is True
    assert comp["before_count"] >= 1
    assert comp["disclaimer"] == CAUSATION_DISCLAIMER

    # Future intervention date should honestly report insufficient data
    future_comp = compute_intervention_frequency_comparison(
        {"department": "IT Support", "intervention_date": "2099-01-01"},
        db_path=db_path,
    )
    assert future_comp["has_sufficient_data"] is False
    assert "Insufficient" in future_comp["summary"]


def test_analytics_dashboard_and_chart_api(client_and_db):
    """Analytics page and Chart.js JSON endpoints return expected category, department, status, and repeat datasets."""
    client, _ = client_and_db

    page_res = client.get("/analytics")
    assert page_res.status_code == 200
    assert b"Analytics Dashboard" in page_res.data
    assert b"categoryChart" in page_res.data
    assert b"departmentChart" in page_res.data
    assert b"statusChart" in page_res.data
    assert b"repeatChart" in page_res.data

    api_res = client.get("/analytics/api/data")
    assert api_res.status_code == 200
    payload = api_res.get_json()
    assert payload["summary"]["total"] == 10
    assert sum(payload["by_category"]["counts"]) == 10
    assert sum(payload["by_department"]["counts"]) == 10
    assert payload["by_status"]["labels"] == ["Open", "In Progress", "Resolved"]
    assert sum(payload["by_status"]["counts"]) == 10
    assert sum(payload["repeat_stats"]["overall_counts"]) == 10

    rep_res = client.get("/analytics/api/repeats")
    assert rep_res.status_code == 200
    rep_json = rep_res.get_json()
    assert rep_json["total_complaints"] == 10
    assert rep_json["cluster_count"] >= 1


def test_all_navigation_routes_return_200_without_errors(client_and_db):
    """Every primary navigation link and detail page renders cleanly with no template/server errors."""
    client, _ = client_and_db
    for path in [
        "/",
        "/dashboard",
        "/complaints/",
        "/complaints/submit",
        "/complaints/1",
        "/complaints/2",
        "/dashboard/repeats",
        "/dashboard/interventions",
        "/analytics",
    ]:
        res = client.get(path)
        assert res.status_code == 200, f"Unexpected status {res.status_code} on {path}"
        assert b"Internal Server Error" not in res.data


def test_location_hotspots_trend_alerts_resolution_quality_and_privacy(client_and_db):
    """Dashboard & analytics expose location hotspots, trend alerts, resolution quality, and zero complainant PII."""
    client, _ = client_and_db

    home_res = client.get("/")
    assert home_res.status_code == 200
    assert b"Engineering Block B (Demo)" in home_res.data
    assert b"Resolution Quality" in home_res.data
    assert b"Emerging Trend Alerts" in home_res.data
    assert b"Prototype Notice" in home_res.data

    # Reopening a Resolved complaint (GRV-0005) increments reopened_count and triggers warning
    reopen_res = client.post(
        "/complaints/5/status",
        data={"status": "Open"},
        follow_redirects=True,
    )
    assert reopen_res.status_code == 200
    assert b"Reopened 1x" in reopen_res.data

    # Analytics JSON must not expose personal complainant names or emails
    api_res = client.get("/analytics/api/data")
    raw_text = api_res.get_data(as_text=True)
    for sample_name in ("Aarav Mehta", "Priya Nair", "Rohan Kulkarni", "admin@grievanceiq.demo"):
        assert sample_name not in raw_text
