# backend/utils/validators.py
# PURPOSE: Input validation helpers for complaint submission and status updates.

import re
from config import Config

AUTO_CATEGORY_VALUE = "Auto-Detect (AI)"


def validate_complaint_form(form_data: dict) -> tuple[bool, dict[str, str], dict[str, str]]:
    """
    Validate complaint form inputs.

    Returns:
        (is_valid, errors_dict, cleaned_data_dict)
    """
    errors: dict[str, str] = {}

    title = (form_data.get("title") or "").strip()
    description = (form_data.get("description") or "").strip()
    category = (form_data.get("category") or "").strip()
    department = (form_data.get("department") or "").strip()
    location = (form_data.get("location") or "").strip()
    language = (form_data.get("language") or "Auto-Detect").strip()
    submitted_by = (form_data.get("submitted_by") or "").strip()

    if not title:
        errors["title"] = "Complaint title is required."
    elif len(title) < 5:
        errors["title"] = "Title must be at least 5 characters long."
    elif len(title) > 150:
        errors["title"] = "Title cannot exceed 150 characters."

    if not description:
        errors["description"] = "Complaint description is required."
    elif len(description) < 15:
        errors["description"] = "Please provide at least 15 characters describing the issue."
    elif len(description) > 3000:
        errors["description"] = "Description cannot exceed 3000 characters."

    allowed_categories = set(Config.COMPLAINT_CATEGORIES) | {AUTO_CATEGORY_VALUE}
    if not category:
        errors["category"] = "Please select a complaint category."
    elif category not in allowed_categories:
        errors["category"] = "Selected category is invalid."

    if not department:
        errors["department"] = "Location or department is required."
    elif len(department) < 2:
        errors["department"] = "Location or department must be at least 2 characters."
    elif len(department) > 100:
        errors["department"] = "Location or department cannot exceed 100 characters."

    if submitted_by and len(submitted_by) > 100:
        errors["submitted_by"] = "Reporter name cannot exceed 100 characters."

    if location and len(location) > 100:
        errors["location"] = "Location zone cannot exceed 100 characters."

    if language not in Config.SUPPORTED_LANGUAGES:
        language = "Auto-Detect"

    cleaned = {
        "title": title,
        "description": description,
        "category": category,
        "department": department,
        "location": location if location else "General Zone (Demo)",
        "language": language,
        "submitted_by": submitted_by if submitted_by else "Anonymous",
    }

    return len(errors) == 0, errors, cleaned


def validate_status(status: str | None) -> bool:
    """Return True if the provided complaint status is allowed."""
    if not status:
        return False
    return status.strip() in Config.COMPLAINT_STATUSES


def validate_verification_status(status: str | None) -> bool:
    """Return True if root-cause verification status is Pending, Verified, or Rejected."""
    if not status:
        return False
    return status.strip() in ("Pending", "Verified", "Rejected")


def validate_recommendation_decision(decision: str | None) -> bool:
    """Return True if officer recommendation decision is Pending, Accepted, Rejected, or Modified."""
    if not decision:
        return False
    return decision.strip() in ("Pending", "Accepted", "Rejected", "Modified")


def validate_intervention_form(form_data: dict) -> tuple[bool, dict[str, str], dict]:
    """Validate preventive intervention creation inputs."""
    errors: dict[str, str] = {}

    raw_complaint_id = (form_data.get("complaint_id") or "").strip()
    action_title = (form_data.get("action_title") or "").strip()
    recommendation = (form_data.get("recommendation") or "").strip()
    prevention_mechanism = (form_data.get("prevention_mechanism") or "").strip()
    department = (form_data.get("department") or "").strip()
    priority = (form_data.get("priority") or "Medium").strip()
    status = (form_data.get("status") or "Planned").strip()
    intervention_date = (form_data.get("intervention_date") or "").strip()

    complaint_id = None
    if not raw_complaint_id:
        errors["complaint_id"] = "Please select a linked complaint."
    else:
        try:
            complaint_id = int(raw_complaint_id)
            if complaint_id <= 0:
                errors["complaint_id"] = "Complaint ID must be a positive number."
        except ValueError:
            errors["complaint_id"] = "Invalid complaint ID."

    if not action_title or len(action_title) < 4:
        errors["action_title"] = "Action title must be at least 4 characters."
    elif len(action_title) > 150:
        errors["action_title"] = "Action title cannot exceed 150 characters."

    if not recommendation or len(recommendation) < 10:
        errors["recommendation"] = "Action steps must be at least 10 characters."

    if not department or len(department) < 2:
        errors["department"] = "Responsible department is required."

    if priority not in ("High", "Medium", "Low"):
        errors["priority"] = "Priority must be High, Medium, or Low."

    if status not in ("Planned", "In Progress", "Completed"):
        errors["status"] = "Status must be Planned, In Progress, or Completed."

    if intervention_date and not re.match(r"^\d{4}-\d{2}-\d{2}$", intervention_date):
        errors["intervention_date"] = "Intervention date must use YYYY-MM-DD format."

    cleaned = {
        "complaint_id": complaint_id,
        "action_title": action_title,
        "recommendation": recommendation,
        "prevention_mechanism": prevention_mechanism,
        "department": department,
        "priority": priority,
        "status": status,
        "intervention_date": intervention_date,
    }
    return len(errors) == 0, errors, cleaned


def validate_intervention_status(status: str | None) -> bool:
    """Return True if intervention status is Planned, In Progress, or Completed."""
    if not status:
        return False
    return status.strip() in ("Planned", "In Progress", "Completed")


def validate_email(email: str | None) -> bool:
    """Validate basic email format."""
    if not email:
        return False
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return bool(re.match(pattern, email.strip()))
