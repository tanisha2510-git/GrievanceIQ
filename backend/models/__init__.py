# backend/models/__init__.py
# PURPOSE: Exports database initialization and model helper functions.

from backend.models.db import close_db, get_connection, get_db, init_db
from backend.models.complaint import (
    count_complaints,
    fetch_complaint_by_id,
    fetch_complaints,
    insert_complaint,
    update_complaint_category_db,
    update_complaint_repeat_flag_db,
    update_complaint_status_db,
)
from backend.models.analysis import (
    fetch_all_interventions,
    fetch_all_latest_analyses,
    fetch_analysis_by_complaint,
    fetch_analysis_by_id,
    fetch_intervention_by_id,
    fetch_interventions_by_complaint,
    insert_ai_analysis,
    insert_preventive_intervention,
    update_analysis_root_cause_fields,
    update_analysis_verification,
    update_intervention_status_db,
)
from backend.models.user import create_user, get_all_users, get_user_by_email

__all__ = [
    "init_db",
    "get_db",
    "close_db",
    "get_connection",
    "insert_complaint",
    "fetch_complaints",
    "fetch_complaint_by_id",
    "update_complaint_status_db",
    "update_complaint_category_db",
    "update_complaint_repeat_flag_db",
    "count_complaints",
    "insert_ai_analysis",
    "fetch_analysis_by_complaint",
    "fetch_analysis_by_id",
    "fetch_all_latest_analyses",
    "update_analysis_root_cause_fields",
    "update_analysis_verification",
    "insert_preventive_intervention",
    "fetch_interventions_by_complaint",
    "fetch_all_interventions",
    "fetch_intervention_by_id",
    "update_intervention_status_db",
    "create_user",
    "get_user_by_email",
    "get_all_users",
]
