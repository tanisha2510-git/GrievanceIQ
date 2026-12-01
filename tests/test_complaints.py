# tests/test_complaints.py
# PURPOSE: Integration tests for SQLite initialization, seeding, homepage dashboard,
#          complaint submission, validation, listing, filtering, and detail routes.

import os
import tempfile
import pytest

from app import create_app
from backend.models.db import init_db
from database.seed_data import seed_database


@pytest.fixture
def client():
    """Create a Flask test client backed by a temporary isolated SQLite database."""
    fd, temp_db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": temp_db_path,
            "WTF_CSRF_ENABLED": False,
        }
    )

    with app.app_context():
        init_db(temp_db_path)
        seed_database(temp_db_path)

    with app.test_client() as test_client:
        yield test_client

    if os.path.exists(temp_db_path):
        os.remove(temp_db_path)


def test_homepage_dashboard(client):
    """Homepage renders dashboard metrics and recent seeded complaints."""
    res = client.get("/")
    assert res.status_code == 200
    assert b"Grievance Intelligence Dashboard" in res.data
    assert b"Total Grievances" in res.data
    assert b"Slow onboarding ID card issuance for new interns" in res.data


def test_dashboard_stats_api(client):
    """Dashboard stats API returns accurate counts."""
    res = client.get("/dashboard/api/stats")
    assert res.status_code == 200
    data = res.get_json()
    assert data["total"] == 10
    assert data["open_count"] >= 1
    assert data["intervention_count"] >= 2


def test_complaint_listing_and_filters(client):
    """Complaints listing page displays seeded items and supports filtering."""
    res = client.get("/complaints/")
    assert res.status_code == 200
    assert b"All Complaints" in res.data
    assert b"GRV-0001" in res.data

    filtered = client.get("/complaints/?status=Resolved")
    assert filtered.status_code == 200
    assert b"Seminar Hall 2" in filtered.data


def test_submit_complaint_page_loads(client):
    """Complaint submission form renders cleanly."""
    res = client.get("/complaints/submit")
    assert res.status_code == 200
    assert b"Submit a New Grievance" in res.data


def test_submit_valid_complaint(client):
    """Submitting a valid complaint saves it to SQLite and redirects to detail page."""
    res = client.post(
        "/complaints/submit",
        data={
            "title": "Broken projector in Lecture Room 104",
            "category": "IT & Infrastructure",
            "department": "IT Support",
            "submitted_by": "Test Student",
            "description": "The HDMI port on the ceiling projector flickers continuously during presentations.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Broken projector in Lecture Room 104" in res.data
    assert b"GRV-0011" in res.data

    # Confirm it appears in the listing
    listing = client.get("/complaints/")
    assert b"Broken projector in Lecture Room 104" in listing.data


def test_submit_invalid_complaint_shows_validation_errors(client):
    """Submitting empty or too-short fields returns HTTP 400 with clear errors."""
    res = client.post(
        "/complaints/submit",
        data={
            "title": "Bad",
            "category": "",
            "department": "",
            "description": "Too short",
        },
    )
    assert res.status_code == 400
    assert b"Title must be at least 5 characters long." in res.data
    assert b"Please select a complaint category." in res.data
    assert b"Location or department is required." in res.data
    assert b"Please provide at least 15 characters describing the issue." in res.data


def test_complaint_detail_and_status_update(client):
    """Complaint detail page renders and allows updating status."""
    res = client.get("/complaints/1")
    assert res.status_code == 200
    assert b"GRV-0001" in res.data

    update_res = client.post(
        "/complaints/1/status",
        data={"status": "Resolved"},
        follow_redirects=True,
    )
    assert update_res.status_code == 200
    assert b"updated to &#39;Resolved&#39;" in update_res.data or b"Resolved" in update_res.data


def test_nonexistent_complaint_returns_404(client):
    """Requesting a missing complaint ID returns a friendly 404 page."""
    res = client.get("/complaints/99999")
    assert res.status_code == 404
    assert b"Page or Grievance Not Found" in res.data
