# config.py
# PURPOSE: Central configuration file for the entire GrievanceIQ application.
#          All settings are loaded safely from environment variables (.env).

import os
from dotenv import load_dotenv

# Absolute path to the GrievanceIQ project root folder
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Load environment variables from .env without overriding system test overrides
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _resolve_db_path(raw_path: str) -> str:
    """Resolve database path relative to the project root if not already absolute."""
    if os.path.isabs(raw_path):
        return raw_path
    return os.path.join(BASE_DIR, raw_path)


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY", "grievanceiq-dev-secret-key")
    DATABASE_PATH = _resolve_db_path(
        os.getenv("DATABASE_PATH", os.path.join("database", "grievanceiq.db"))
    )
    DEBUG = os.getenv("DEBUG", "True").strip().lower() in ("true", "1", "yes")

    # Gemini configuration (key is read from environment, never hardcoded)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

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
