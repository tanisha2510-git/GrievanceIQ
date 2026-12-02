# config.py
# PURPOSE: Central configuration file for GrievanceIQ (Mock / Demo Mode).
#          Runs completely with built-in fictional demo data and offline intelligence;
#          no .env file or external API credentials required.

import os
import secrets

# Absolute path to the GrievanceIQ project root folder
BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _resolve_db_path(raw_path: str) -> str:
    """Resolve database path relative to the project root if not already absolute."""
    if os.path.isabs(raw_path):
        return raw_path
    return os.path.join(BASE_DIR, raw_path)


class Config:
    """Application configuration with secure environment defaults."""

    SECRET_KEY = (os.getenv("SECRET_KEY") or "").strip() or secrets.token_hex(32)
    DATABASE_PATH = _resolve_db_path(os.path.join("database", "grievanceiq.db"))
    DEBUG = os.getenv("DEBUG", "False").strip().lower() in ("true", "1", "yes")

    # Mock / Offline Demo Mode: uses deterministic TF-IDF & rule-based intelligence
    # with zero external API calls or environment credentials.
    AI_ENABLED = False
    GEMINI_API_KEY = None
    GEMINI_MODEL = "gemini-3.5-flash"

    # Allowed domain options for complaints
    COMPLAINT_CATEGORIES = [
        "IT & Infrastructure",
        "Facilities & Maintenance",
        "Finance & Billing",
        "HR & Administration",
        "Transport & Logistics",
        "Hostel & Housing",
        "Service Quality",
        "Safety & Security",
        "Other",
    ]

    COMPLAINT_STATUSES = [
        "Open",
        "In Progress",
        "Resolved",
    ]

    DEPARTMENTS = [
        "IT Support",
        "Facilities & Maintenance",
        "Finance & Payroll",
        "Human Resources",
        "Campus Transport",
        "Hostel & Housing",
        "Customer Operations",
        "Campus Security",
        "General Administration",
    ]

    # Aggregated fictional demo locations (no personal home addresses)
    DEMO_LOCATIONS = [
        "Engineering Block B (Demo)",
        "Central Library Zone (Demo)",
        "Admin & Finance Wing (Demo)",
        "North Campus Corridor (Demo)",
        "Hostel Zone C (Demo)",
        "South Parking Sector (Demo)",
        "General Zone (Demo)",
    ]

    SUPPORTED_LANGUAGES = [
        "Auto-Detect",
        "English",
        "Hindi",
    ]
