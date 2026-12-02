# tests/test_ai.py
# PURPOSE: Tests for Feature 1 (AI Categorization), Feature 2 (Similar Complaint Detection),
#          Feature 3 (Repeat Complaint Detection), and Gemini fallback handling.

import os
import tempfile
import pytest

from ai.classifier import classify_complaint
from ai.gemini_client import GeminiUnavailableError
from ai.recommendation_engine import generate_recommendations
from ai.root_cause_analyzer import analyze_root_causes
from app import create_app
from backend.models.analysis import fetch_analysis_by_complaint
from backend.models.complaint import fetch_complaints, insert_complaint
from backend.models.db import init_db
from backend.services.complaint_service import (
    analyze_and_store_complaint_intelligence,
    create_complaint,
    run_root_cause_and_recommendations,
    verify_analysis_root_cause,
)
from backend.services.repeat_detector import (
    detect_repeat_pattern,
    find_similar_complaints,
    get_repeat_overview,
)
from config import Config
from database.seed_data import seed_database


@pytest.fixture
def isolated_db():
    """Create a temporary SQLite database seeded with realistic complaints."""
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(db_path)
    seed_database(db_path)
    yield db_path
    if os.path.exists(db_path):
        os.remove(db_path)


def test_fallback_categorization_across_domains():
    """Fallback classifier assigns accurate categories and explanations for varied complaints."""
    cases = [
        (
            "Wi-Fi keeps disconnecting in lab",
            "Our router drops network connectivity and VPN sessions time out.",
            "IT & Infrastructure",
        ),
        (
            "Double tuition fee charged on bank statement",
            "My UPI payment debited twice and I need a refund for the extra invoice.",
            "Finance & Billing",
        ),
        (
            "Leaking water pipe in washroom",
            "The sink pipe is leaking and the AC cooling unit in the hallway is broken.",
            "Facilities & Maintenance",
        ),
        (
            "Shuttle bus delayed every morning",
            "Campus transport route 4 pickup arrives 30 minutes late.",
            "Transport & Logistics",
        ),
    ]

    for title, desc, expected_category in cases:
        res = classify_complaint(title, desc, use_ai=False)
        assert res["category"] in Config.COMPLAINT_CATEGORIES
        assert res["category"] == expected_category
        assert len(res["explanation"]) > 10
        assert res["used_fallback"] is True
        assert "Fallback" in res["source"]


def test_gemini_error_triggers_fallback_cleanly(monkeypatch):
    """When Gemini raises GeminiUnavailableError (e.g. network/quota), fallback takes over."""
    def _raise_unavailable(*args, **kwargs):
        raise GeminiUnavailableError("Simulated network outage")

    monkeypatch.setattr("ai.classifier.generate_json", _raise_unavailable)
    monkeypatch.setattr("backend.services.repeat_detector.generate_json", _raise_unavailable)

    class_res = classify_complaint(
        "No hot water in Hostel Block C",
        "The hostel solar geyser is cold and residents have no hot water.",
        use_ai=True,
    )
    assert class_res["category"] == "Hostel & Housing"
    assert class_res["used_fallback"] is True
    assert "Fallback" in class_res["source"]

    sim_res = find_similar_complaints(
        {
            "id": 999,
            "title": "Cold water in Hostel Block C rooms",
            "description": "Solar water heaters in hostel block C stopped providing hot water.",
            "category": "Hostel & Housing",
            "department": "Hostel & Housing",
        },
        candidates=[
            {
                "id": 7,
                "title": "Hot water outage in Hostel Block C (3rd Floor)",
                "description": "Solar water heaters serving Rooms C-301 to C-324 have had no hot water since yesterday evening.",
                "category": "Hostel & Housing",
                "department": "Hostel & Housing",
                "status": "In Progress",
            }
        ],
        use_ai=True,
    )
    assert sim_res["used_fallback"] is True
    assert "Fallback" in sim_res["source"]
    assert len(sim_res["matches"]) == 1
    assert sim_res["matches"][0]["id"] == 7
    assert sim_res["matches"][0]["similarity_score"] > 0


def test_single_keyword_overlap_does_not_claim_similarity():
    """Two unrelated complaints sharing only a single generic keyword must NOT match."""
    target = {
        "id": 100,
        "title": "Broken chair in Seminar Room",
        "description": "A wooden chair leg snapped inside the seminar room.",
        "category": "Facilities & Maintenance",
        "department": "Facilities & Maintenance",
    }
    unrelated = [
        {
            "id": 101,
            "title": "Double payment deducted on portal",
            "description": "Tuition fee was charged twice inside the finance payment portal.",
            "category": "Finance & Billing",
            "department": "Finance & Payroll",
            "status": "Open",
        },
        {
            "id": 102,
            "title": "Payroll salary slip room number typo",
            "description": "The salary slip displays an outdated office address.",
            "category": "HR & Administration",
            "department": "Human Resources",
            "status": "Open",
        },
    ]

    sim_res = find_similar_complaints(target, candidates=unrelated, use_ai=False)
    assert sim_res["matches"] == []


def test_gemini_grounding_rejects_invented_ids(monkeypatch):
    """If Gemini returns a non-existent ID, grounding guard filters it out."""
    def _fake_gemini_sim(*args, **kwargs):
        return {
            "matches": [
                {
                    "id": 1,
                    "similarity_score": 0.87,
                    "reason": "Both report unstable wireless internet in Engineering Block B.",
                },
                {
                    "id": 999999,  # Invented ID not in candidates!
                    "similarity_score": 0.95,
                    "reason": "Hallucinated match.",
                },
            ]
        }

    monkeypatch.setattr("backend.services.repeat_detector.generate_json", _fake_gemini_sim)

    res = find_similar_complaints(
        {
            "id": 50,
            "title": "Wireless internet keeps dropping in Block B classrooms",
            "description": "Laptops disconnect from wireless internet during morning lectures in Engineering Block B.",
            "category": "IT & Infrastructure",
            "department": "IT Support",
        },
        candidates=[
            {
                "id": 1,
                "title": "Frequent Wi-Fi disconnections in Engineering Block B",
                "description": "Wi-Fi drops every 15-20 minutes during peak lecture hours.",
                "category": "IT & Infrastructure",
                "department": "IT Support",
                "status": "Open",
            }
        ],
        use_ai=True,
    )

    assert res["source"] == "AI (Gemini)"
    assert res["used_fallback"] is False
    assert [m["id"] for m in res["matches"]] == [1]
    assert res["matches"][0]["similarity_percent"] == 87


def test_auto_categorize_similarity_and_repeat_stored_in_db(isolated_db, monkeypatch):
    """Submitting a complaint with Auto-Detect stores category, explanation, similarity, and repeat pattern."""
    # Mock Gemini classification & semantic similarity with realistic grounded outputs
    def _mock_generate_json(prompt):
        if "Assign it to EXACTLY ONE category" in prompt or "assign it to EXACTLY ONE category" in prompt:
            return {
                "category": "IT & Infrastructure",
                "confidence": 0.94,
                "explanation": "The grievance describes repeated wireless network interruptions during classes.",
            }
        return {
            "matches": [
                {
                    "id": 1,
                    "similarity_score": 0.88,
                    "reason": "Both grievances describe recurring Wi-Fi/wireless dropouts in Engineering Block B.",
                }
            ]
        }

    monkeypatch.setattr("ai.classifier.generate_json", _mock_generate_json)
    monkeypatch.setattr("backend.services.repeat_detector.generate_json", _mock_generate_json)

    app = create_app({"TESTING": True, "DATABASE_PATH": isolated_db, "AI_ENABLED": True})
    with app.test_client() as client:
        res = client.post(
            "/complaints/submit",
            data={
                "title": "Wireless network disconnects repeatedly in Engineering Block B",
                "category": "Auto-Detect (AI)",
                "department": "IT Support",
                "submitted_by": "AI Tester",
                "description": "Students cannot stay connected to wireless internet during afternoon lab sessions in Block B.",
            },
            follow_redirects=True,
        )
        assert res.status_code == 200
        assert b"AI (Gemini)" in res.data
        assert b"GRV-0001" in res.data
        assert b"88% Similar" in res.data
        assert b"Recurring Pattern" in res.data

    with app.app_context():
        stored = fetch_analysis_by_complaint(11, db_path=isolated_db)
        assert stored is not None
        assert stored["predicted_category"] == "IT & Infrastructure"
        assert "wireless network interruptions" in stored["classification_reason"]
        assert stored["similar_complaint_ids"] == "1"
        assert stored["analysis_source"] == "AI (Gemini)"

        overview = get_repeat_overview(db_path=isolated_db)
        assert overview["repeat_count"] >= 1
        assert len(overview["clusters"]) >= 1


def test_root_cause_analysis_fallback_and_real_evidence_ids(isolated_db):
    """Root-cause fallback produces grounded hypotheses citing only real DB IDs."""
    all_rows = fetch_complaints(db_path=isolated_db)
    repeat_group = [c for c in all_rows if c["is_repeat"] == 1 and c["category"] == "IT & Infrastructure"]
    assert len(repeat_group) >= 1

    rc = analyze_root_causes(repeat_group, use_ai=False)
    assert rc["used_fallback"] is True
    assert "Not Confirmed Fact" in rc["source"]
    assert len(rc["hypotheses"]) >= 1

    valid_ids = {c["id"] for c in repeat_group}
    for hyp in rc["hypotheses"]:
        assert hyp["confidence_level"] in ("High", "Medium", "Low")
        assert len(hyp["supporting_complaint_ids"]) >= 1
        assert set(hyp["supporting_complaint_ids"]).issubset(valid_ids)


def test_root_cause_gemini_rejects_invented_ids(isolated_db, monkeypatch):
    """Gemini root-cause grounding strips fabricated complaint IDs not in DB group."""
    all_rows = fetch_complaints(db_path=isolated_db)
    group = [c for c in all_rows if c["id"] in (1, 2)]

    def _mock_rc_json(prompt):
        return {
            "hypotheses": [
                {
                    "cause_title": "Access Point Overload During Peak Lectures",
                    "explanation": "Concurrent connections exceed router capacity in Block B.",
                    "confidence_level": "High",
                    "confidence_score": 0.86,
                    "supporting_complaint_ids": [1, 88888, 99999],
                }
            ]
        }

    monkeypatch.setattr("ai.root_cause_analyzer.generate_json", _mock_rc_json)
    rc = analyze_root_causes(group, use_ai=True)
    assert rc["used_fallback"] is False
    assert "AI-Generated Hypothesis" in rc["source"]
    assert rc["hypotheses"][0]["supporting_complaint_ids"] == [1]


def test_recommendations_generation_and_fallback():
    """Recommendation engine generates structured actions with department, priority, and mechanism."""
    hypotheses = [
        {
            "cause_title": "Network Capacity Saturation",
            "explanation": "Peak-hour Wi-Fi load exceeds AP limits.",
        }
    ]
    rec_res = generate_recommendations(
        hypotheses,
        category="IT & Infrastructure",
        department="IT Support",
        use_ai=False,
    )
    assert rec_res["used_fallback"] is True
    assert len(rec_res["recommendations"]) >= 1
    first = rec_res["recommendations"][0]
    assert first["department"] == "IT Support"
    assert first["priority"] in ("High", "Medium", "Low")
    assert len(first["prevention_mechanism"]) > 10


def test_human_verification_workflow_never_auto_verifies(isolated_db):
    """AI root-cause hypotheses always start Pending and require explicit admin verification."""
    app = create_app({"TESTING": True, "DATABASE_PATH": isolated_db, "AI_ENABLED": False})
    with app.app_context():
        result = run_root_cause_and_recommendations(1, use_ai=False, db_path=isolated_db)
        assert result is not None
        assert result["verification_status"] == "Pending"

        stored = fetch_analysis_by_complaint(1, db_path=isolated_db)
        assert stored["verification_status"] == "Pending"

    with app.test_client() as client:
        res = client.post(
            "/complaints/1/verify-root-cause",
            data={
                "verification_status": "Verified",
                "verified_by": "Ops Admin",
                "admin_feedback": "Confirmed via router DHCP logs on Floor 2.",
            },
            follow_redirects=True,
        )
        assert res.status_code == 200
        assert b"Confirmed via router DHCP logs on Floor 2." in res.data

    with app.app_context():
        updated = fetch_analysis_by_complaint(1, db_path=isolated_db)
        assert updated["verification_status"] == "Verified"
        assert updated["verified_by"] == "Ops Admin"
        assert "Confirmed via router DHCP logs" in updated["admin_feedback"]


def test_hindi_submission_preserves_text_and_reports_fallback_limitation(isolated_db):
    """Hindi complaint preserves original Devanagari text and transparently reports offline fallback limitation."""
    app = create_app({"TESTING": True, "DATABASE_PATH": isolated_db, "AI_ENABLED": False})
    hindi_title = "इंजीनियरिंग ब्लॉक बी में वाई-फाई बार-बार बंद हो रहा है"
    hindi_desc = "कक्षाओं के दौरान इंटरनेट कनेक्शन हर पंद्रह मिनट में टूट जाता है जिससे ऑनलाइन परीक्षा प्रभावित होती है।"

    with app.test_client() as client:
        res = client.post(
            "/complaints/submit",
            data={
                "title": hindi_title,
                "category": "Auto-Detect (AI)",
                "department": "IT Support",
                "location": "Engineering Block B (Demo)",
                "language": "Auto-Detect",
                "description": hindi_desc,
            },
            follow_redirects=True,
        )
        assert res.status_code == 200
        assert hindi_title.encode("utf-8") in res.data
        assert b"Hindi" in res.data
        assert b"Fallback Limitation" in res.data


def test_officer_recommendation_feedback_loop(isolated_db):
    """Officers can mark AI recommendations as Accepted, Rejected, or Modified with notes."""
    app = create_app({"TESTING": True, "DATABASE_PATH": isolated_db, "AI_ENABLED": False})
    with app.test_client() as client:
        res = client.post(
            "/complaints/1/recommendation-feedback",
            data={
                "recommendation_decision": "Modified",
                "recommendation_feedback": "Will expand DHCP pool first before purchasing new APs.",
            },
            follow_redirects=True,
        )
        assert res.status_code == 200
        assert b"Modified" in res.data
        assert b"Will expand DHCP pool first" in res.data


def test_find_similar_complaints_includes_older_matches_beyond_200():
    """Similarity detection must not silently drop older matching complaints when >200 rows exist."""
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        init_db(db_path)
        older_id = insert_complaint(
            title="Frequent Wi-Fi disconnections in Engineering Block B",
            description="Students in Engineering Block B experience Wi-Fi drops during lab sessions.",
            category="IT & Infrastructure",
            department="IT Support",
            created_at="2026-01-01 10:00:00",
            db_path=db_path,
        )
        for i in range(205):
            insert_complaint(
                title=f"Unrelated cafeteria snack item #{i}",
                description=f"Cafeteria menu feedback number {i} regarding tea temperature.",
                category="Service Quality",
                department="Customer Operations",
                created_at="2026-11-01 10:00:00",
                db_path=db_path,
            )

        target = {
            "id": 999,
            "title": "Wi-Fi keeps disconnecting in Engineering Block B",
            "description": "Wireless network drops during lab sessions in Block B.",
            "category": "IT & Infrastructure",
            "department": "IT Support",
        }
        res = find_similar_complaints(target, use_ai=False, db_path=db_path)
        matched_ids = [m["id"] for m in res["matches"]]
        assert older_id in matched_ids
    finally:
        if os.path.exists(db_path):
            os.remove(db_path)
