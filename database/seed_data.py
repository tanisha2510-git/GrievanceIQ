# database/seed_data.py
# PURPOSE: Initializes the SQLite database and populates realistic fictional
#          sample data for GrievanceIQ demonstration.

import os
import sys
from werkzeug.security import generate_password_hash

# Ensure project root is on sys.path when running this script directly
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.models.analysis import (
    insert_ai_analysis,
    insert_preventive_intervention,
)
from backend.models.complaint import count_complaints, insert_complaint
from backend.models.db import init_db
from backend.models.user import create_user, get_user_by_email

SAMPLE_COMPLAINTS = [
    {
        "title": "Frequent Wi-Fi disconnections in Engineering Block B",
        "description": (
            "Students and lab instructors in Engineering Block B (Floors 2 and 3) "
            "experience Wi-Fi drops every 15-20 minutes during peak lecture hours "
            "(10:00 AM to 2:00 PM), interrupting online assessments and lab uploads."
        ),
        "category": "IT & Infrastructure",
        "status": "Open",
        "department": "IT Support",
        "location": "Engineering Block B (Demo)",
        "language": "English",
        "submitted_by": "Aarav Mehta",
        "is_repeat": 1,
        "reopened_count": 0,
        "post_resolution_repeat": 1,
        "created_at": "2026-11-28 10:15:00",
    },
    {
        "title": "Water cooler leakage near Central Library entrance",
        "description": (
            "The drinking water dispenser on the ground floor outside Central Library "
            "has been leaking onto the hallway tiles since Monday morning, creating a "
            "slippery floor hazard for visitors."
        ),
        "category": "Facilities & Maintenance",
        "status": "In Progress",
        "department": "Facilities & Maintenance",
        "location": "Central Library Zone (Demo)",
        "language": "English",
        "submitted_by": "Priya Nair",
        "is_repeat": 1,
        "reopened_count": 1,
        "post_resolution_repeat": 1,
        "created_at": "2026-11-28 14:40:00",
    },
    {
        "title": "Duplicate semester fee deduction on payment portal",
        "description": (
            "My tuition payment via UPI timed out on the portal, and when I retried, "
            "the amount was debited twice from my bank account. Receipt #TXN-84920 "
            "only reflects one payment while both transactions succeeded."
        ),
        "category": "Finance & Billing",
        "status": "In Progress",
        "department": "Finance & Payroll",
        "location": "Admin & Finance Wing (Demo)",
        "language": "English",
        "submitted_by": "Rohan Kulkarni",
        "is_repeat": 0,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-11-29 09:20:00",
    },
    {
        "title": "Morning shuttle Route 4 arriving 25 minutes late",
        "description": (
            "Shuttle Bus #4 serving Metro Gate to North Campus has arrived 20 to 25 "
            "minutes behind schedule for four consecutive weekdays, causing students "
            "and staff to miss 8:30 AM classes."
        ),
        "category": "Transport & Logistics",
        "status": "Open",
        "department": "Campus Transport",
        "location": "North Campus Corridor (Demo)",
        "language": "English",
        "submitted_by": "Sneha Verma",
        "is_repeat": 1,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-11-29 11:05:00",
    },
    {
        "title": "Air conditioning unit not cooling in Seminar Hall 2",
        "description": (
            "The central AC vent in Seminar Hall 2 blows warm air during afternoon "
            "sessions. Room temperature reaches above 30C during workshops with 60+ attendees."
        ),
        "category": "Facilities & Maintenance",
        "status": "Resolved",
        "department": "Facilities & Maintenance",
        "location": "Engineering Block B (Demo)",
        "language": "English",
        "submitted_by": "Dr. Kavita Rao",
        "is_repeat": 0,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-11-27 16:10:00",
    },
    {
        "title": "Delayed reimbursement for approved conference travel",
        "description": (
            "Travel expense claim #TRV-312 submitted 45 days ago with all original "
            "boarding passes and approvals is still marked 'Pending Verification' in "
            "the employee portal."
        ),
        "category": "Finance & Billing",
        "status": "Open",
        "department": "Finance & Payroll",
        "location": "Admin & Finance Wing (Demo)",
        "language": "English",
        "submitted_by": "Vikram Joshi",
        "is_repeat": 0,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-11-30 09:45:00",
    },
    {
        "title": "Hot water outage in Hostel Block C (3rd Floor)",
        "description": (
            "Solar water heaters serving Rooms C-301 to C-324 have had no hot water "
            "since yesterday evening. Morning temperatures are cold and residents need "
            "urgent inspection of the rooftop valve."
        ),
        "category": "Hostel & Housing",
        "status": "In Progress",
        "department": "Hostel & Housing",
        "location": "Hostel Zone C (Demo)",
        "language": "English",
        "submitted_by": "Ananya Gupta",
        "is_repeat": 1,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-11-30 07:30:00",
    },
    {
        "title": "Streetlight outage along South Parking walkway",
        "description": (
            "Three consecutive LED poles along the South Parking pedestrian path are "
            "completely dark after 6:30 PM, creating poor visibility for evening shift staff."
        ),
        "category": "Safety & Security",
        "status": "Open",
        "department": "Campus Security",
        "location": "South Parking Sector (Demo)",
        "language": "English",
        "submitted_by": "Nikhil Sharma",
        "is_repeat": 0,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-11-30 19:15:00",
    },
    {
        "title": "Wireless internet dropouts during lab quiz in Block B",
        "description": (
            "Students on Engineering Block B second floor could not stay connected "
            "to campus wireless internet during the 11 AM lab assessment, causing "
            "repeated submission disconnects."
        ),
        "category": "IT & Infrastructure",
        "status": "Resolved",
        "department": "IT Support",
        "location": "Engineering Block B (Demo)",
        "language": "English",
        "submitted_by": "Meera Iyer",
        "is_repeat": 1,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-11-26 13:50:00",
    },
    {
        "title": "Slow onboarding ID card issuance for new interns",
        "description": (
            "Twelve winter interns who joined last Monday have still not received "
            "temporary access badges, requiring security escort at every building entry."
        ),
        "category": "HR & Administration",
        "status": "Open",
        "department": "Human Resources",
        "location": "Admin & Finance Wing (Demo)",
        "language": "English",
        "submitted_by": "Siddharth Roy",
        "is_repeat": 0,
        "reopened_count": 0,
        "post_resolution_repeat": 0,
        "created_at": "2026-12-01 09:05:00",
    },
]


def seed_database(db_path: str | None = None, force: bool = False) -> bool:
    """
    Initialize schema and insert realistic sample users, complaints,
    analyses, and preventive interventions if the database is empty.

    Returns True if seeding was performed, False if data already existed.
    """
    init_db(db_path)

    if not force and count_complaints(db_path) > 0:
        return False

    # 1. Seed sample users if not present
    admin_user = get_user_by_email("admin@grievanceiq.demo", db_path=db_path)
    if not admin_user:
        admin_id = create_user(
            name="GrievanceIQ Admin",
            email="admin@grievanceiq.demo",
            password_hash=generate_password_hash("demo-admin-password"),
            role="admin",
            department="General Administration",
            db_path=db_path,
        )
    else:
        admin_id = admin_user["id"]

    staff_user = get_user_by_email("operations@grievanceiq.demo", db_path=db_path)
    if not staff_user:
        create_user(
            name="Operations Coordinator",
            email="operations@grievanceiq.demo",
            password_hash=generate_password_hash("demo-staff-password"),
            role="user",
            department="Customer Operations",
            db_path=db_path,
        )

    # 2. Seed realistic complaints
    inserted_ids: list[int] = []
    for item in SAMPLE_COMPLAINTS:
        cid = insert_complaint(
            title=item["title"],
            description=item["description"],
            category=item["category"],
            status=item["status"],
            department=item["department"],
            location=item["location"],
            language=item["language"],
            submitted_by=item["submitted_by"],
            user_id=admin_id,
            is_repeat=item["is_repeat"],
            reopened_count=item.get("reopened_count", 0),
            post_resolution_repeat=item.get("post_resolution_repeat", 0),
            created_at=item["created_at"],
            db_path=db_path,
        )
        inserted_ids.append(cid)

    # 3. Seed baseline sample hypothesis & preventive intervention records
    if inserted_ids:
        wifi_id = inserted_ids[0]
        earlier_wifi_id = inserted_ids[8]
        wifi_cause = (
            "Access point saturation during peak 10 AM - 2 PM class schedules "
            "combined with DHCP lease pool exhaustion on Block B Floor 2/3 routers."
        )
        analysis_id = insert_ai_analysis(
            complaint_id=wifi_id,
            predicted_category="IT & Infrastructure",
            classification_reason=(
                "Mentions Wi-Fi drops, routers, and online lab connectivity in Engineering Block B."
            ),
            root_cause=wifi_cause,
            root_cause_hypotheses=[
                {
                    "cause_title": "Peak-Hour Access Point & DHCP Pool Saturation",
                    "explanation": wifi_cause,
                    "confidence_level": "High",
                    "confidence_score": 0.85,
                    "supporting_complaint_ids": [wifi_id, earlier_wifi_id],
                    "source": "Pre-seeded Demo Hypothesis (Not Confirmed Fact)",
                }
            ],
            root_cause_confidence="High",
            root_cause_source="Pre-seeded Demo Hypothesis (Not Confirmed Fact)",
            recommendations_json=[
                {
                    "action_title": "Upgrade Block B AP capacity & expand DHCP subnet",
                    "recommendation": (
                        "Add high-density Wi-Fi 6 access points in Block B lecture rooms and "
                        "reduce DHCP lease timeout from 24h to 2h."
                    ),
                    "department": "IT Support",
                    "priority": "High",
                    "prevention_mechanism": (
                        "Prevents concurrent student device spikes from exhausting IP leases "
                        "or overloading single access points during peak class blocks."
                    ),
                    "source": "Pre-seeded Demo Recommendation",
                }
            ],
            verification_status="Pending",
            summary="Recurring peak-hour Wi-Fi instability in Engineering Block B.",
            confidence_score=0.92,
            similar_complaint_ids=str(earlier_wifi_id),
            similarity_details=[
                {
                    "id": earlier_wifi_id,
                    "complaint_code": f"GRV-{earlier_wifi_id:04d}",
                    "title": SAMPLE_COMPLAINTS[8]["title"],
                    "category": SAMPLE_COMPLAINTS[8]["category"],
                    "department": SAMPLE_COMPLAINTS[8]["department"],
                    "status": SAMPLE_COMPLAINTS[8]["status"],
                    "similarity_score": 0.89,
                    "similarity_percent": 89,
                    "match_label": "Strong Semantic Match",
                    "reason": "Both report recurring wireless network dropouts in Engineering Block B during scheduled classes.",
                    "source": "Pre-seeded Demo Baseline",
                }
            ],
            repeat_pattern_summary=(
                f"Recurring pattern detected (Category + Department + Semantic Match): "
                f"related to GRV-{earlier_wifi_id:04d}."
            ),
            analysis_source="Pre-seeded Demo Baseline",
            db_path=db_path,
        )
        insert_preventive_intervention(
            complaint_id=wifi_id,
            analysis_id=analysis_id,
            department="IT Support",
            category="IT & Infrastructure",
            action_title="Upgrade Block B AP capacity & expand DHCP subnet",
            recommendation=(
                "Add high-density Wi-Fi 6 access points in Block B lecture rooms and "
                "reduce DHCP lease timeout from 24h to 2h."
            ),
            prevention_mechanism=(
                "Increases simultaneous client capacity and recycles stale DHCP leases "
                "between lecture transitions."
            ),
            priority="High",
            status="Planned",
            source="Admin-Tracked (Seeded Demo)",
            intervention_date="2026-11-29",
            db_path=db_path,
        )

        cooler_id = inserted_ids[1]
        cooler_cause = (
            "Worn solenoid inlet valve and clogged drainage tray causing repeated "
            "overflow despite temporary wiping."
        )
        cooler_analysis_id = insert_ai_analysis(
            complaint_id=cooler_id,
            predicted_category="Facilities & Maintenance",
            classification_reason=(
                "Describes a leaking drinking water dispenser and hallway floor maintenance hazard."
            ),
            root_cause=cooler_cause,
            root_cause_hypotheses=[
                {
                    "cause_title": "Degraded Inlet Valve & Clogged Drain Tray",
                    "explanation": cooler_cause,
                    "confidence_level": "Medium",
                    "confidence_score": 0.76,
                    "supporting_complaint_ids": [cooler_id],
                    "source": "Pre-seeded Demo Hypothesis (Not Confirmed Fact)",
                }
            ],
            root_cause_confidence="Medium",
            root_cause_source="Pre-seeded Demo Hypothesis (Not Confirmed Fact)",
            recommendations_json=[
                {
                    "action_title": "Replace inlet valve & schedule monthly preventive check",
                    "recommendation": (
                        "Replace aging valve assembly on Central Library dispenser and add "
                        "bi-weekly plumbing inspection checklist for high-footfall units."
                    ),
                    "department": "Facilities & Maintenance",
                    "priority": "Medium",
                    "prevention_mechanism": (
                        "Eliminates the mechanical leak source and catches drain blockages "
                        "before floor pooling recurs."
                    ),
                    "source": "Pre-seeded Demo Recommendation",
                }
            ],
            verification_status="Verified",
            admin_feedback="Confirmed inlet valve wear during plumbing inspection.",
            verified_by="Facilities Lead",
            verified_at="2026-11-29 11:30:00",
            summary="Baseline hypothesis for Central Library plumbing maintenance.",
            confidence_score=0.89,
            similar_complaint_ids="",
            similarity_details=[],
            repeat_pattern_summary="Baseline demo record for Central Library plumbing maintenance.",
            analysis_source="Pre-seeded Demo Baseline",
            db_path=db_path,
        )
        insert_preventive_intervention(
            complaint_id=cooler_id,
            analysis_id=cooler_analysis_id,
            department="Facilities & Maintenance",
            category="Facilities & Maintenance",
            action_title="Replace inlet valve & schedule monthly preventive check",
            recommendation=(
                "Replace aging valve assembly on Central Library dispenser and add "
                "bi-weekly plumbing inspection checklist for high-footfall units."
            ),
            prevention_mechanism=(
                "Fixes worn sealing components and prevents drainage backups via scheduled maintenance."
            ),
            priority="Medium",
            status="In Progress",
            source="Admin-Tracked (Seeded Demo)",
            intervention_date="2026-11-29",
            db_path=db_path,
        )

    return True


if __name__ == "__main__":
    seeded = seed_database()
    if seeded:
        print("[OK] Database initialized and seeded with realistic sample grievances.")
    else:
        print("[INFO] Database already contains complaints; skipping duplicate seeding.")
