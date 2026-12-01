# backend/services/analytics_service.py
# PURPOSE: Computes dashboard summary metrics, root-cause review queues, and
#          preventive intervention tracking with before/after frequency comparisons.

from datetime import datetime

from backend.models.analysis import (
    fetch_all_interventions,
    fetch_all_latest_analyses,
    fetch_intervention_by_id,
    insert_preventive_intervention,
    update_intervention_status_db,
)
from backend.models.complaint import fetch_complaint_by_id, fetch_complaints
from backend.models.db import db_session
from backend.utils.helpers import format_complaint_code, format_date, truncate_text


CAUSATION_DISCLAIMER = (
    "Correlation is not causation: a reduction (or increase) in complaint frequency "
    "after an intervention date does not by itself prove the intervention caused the change."
)


def get_location_service_hotspots(db_path: str | None = None) -> list[dict]:
    """
    Aggregate complaints by fictional demo location, department/service, and category.
    Exposes zero personal complainant data.
    """
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                location,
                department,
                category,
                COUNT(*) AS complaint_count,
                SUM(CASE WHEN is_repeat = 1 THEN 1 ELSE 0 END) AS repeat_count,
                SUM(CASE WHEN status = 'Open' THEN 1 ELSE 0 END) AS open_count
            FROM complaints
            GROUP BY location, department, category
            ORDER BY complaint_count DESC, repeat_count DESC, location ASC
            """
        ).fetchall()
        hotspots = []
        for r in rows:
            hotspots.append(
                {
                    "location": r["location"],
                    "department": r["department"],
                    "category": r["category"],
                    "complaint_count": int(r["complaint_count"] or 0),
                    "repeat_count": int(r["repeat_count"] or 0),
                    "open_count": int(r["open_count"] or 0),
                    "is_hotspot": int(r["complaint_count"] or 0) >= 2 or int(r["repeat_count"] or 0) >= 1,
                }
            )
        return hotspots


def get_resolution_quality_metrics(db_path: str | None = None) -> dict:
    """
    Distinguish 'Resolved' ticket status from sustained long-term resolution
    by tracking reopened complaints and post-resolution repeat complaints.
    """
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved_total,
                SUM(CASE WHEN reopened_count > 0 THEN 1 ELSE 0 END) AS reopened_complaints,
                SUM(COALESCE(reopened_count, 0)) AS total_reopen_events,
                SUM(CASE WHEN post_resolution_repeat = 1 THEN 1 ELSE 0 END) AS post_resolution_repeats,
                SUM(CASE WHEN status = 'Resolved' AND reopened_count = 0 AND post_resolution_repeat = 0 THEN 1 ELSE 0 END) AS sustained_resolutions
            FROM complaints
            """
        ).fetchone()

        resolved_total = int(row["resolved_total"] or 0)
        reopened_complaints = int(row["reopened_complaints"] or 0)
        total_reopen_events = int(row["total_reopen_events"] or 0)
        post_resolution_repeats = int(row["post_resolution_repeats"] or 0)
        sustained_resolutions = int(row["sustained_resolutions"] or 0)

        quality_rate = (
            round((sustained_resolutions / resolved_total) * 100, 1)
            if resolved_total > 0
            else 100.0
        )
        warning_active = reopened_complaints > 0 or post_resolution_repeats > 0

        return {
            "resolved_total": resolved_total,
            "reopened_complaints": reopened_complaints,
            "total_reopen_events": total_reopen_events,
            "post_resolution_repeats": post_resolution_repeats,
            "sustained_resolutions": sustained_resolutions,
            "resolution_quality_rate": quality_rate,
            "warning_active": warning_active,
        }


def get_emerging_trend_alerts(
    db_path: str | None = None,
    all_complaints: list[dict] | None = None,
) -> list[dict]:
    """
    Detect recurring / increasing complaint patterns by category, department, and location.
    Only emits alerts when >= 2 real complaints exist in the group; never invents trends
    or claims statistical significance.
    """
    if all_complaints is None:
        all_complaints = fetch_complaints(db_path=db_path)
    grouped: dict[tuple[str, str, str], list[dict]] = {}
    for c in all_complaints:
        key = (c["category"], c["department"], c.get("location") or "General Zone (Demo)")
        grouped.setdefault(key, []).append(c)

    alerts: list[dict] = []
    for (category, department, location), items in grouped.items():
        if len(items) < 2:
            continue
        codes = [format_complaint_code(i["id"]) for i in items]
        has_post_res = any(i.get("post_resolution_repeat") == 1 for i in items)
        severity = "High" if (len(items) >= 3 or has_post_res) else "Medium"
        alerts.append(
            {
                "severity": severity,
                "category": category,
                "department": department,
                "location": location,
                "count": len(items),
                "supporting_codes": codes,
                "supporting_ids": [i["id"] for i in items],
                "message": (
                    f"Repeated {category} complaints detected in {location} "
                    f"({department}) — {len(items)} recorded grievances ({', '.join(codes)})."
                ),
            }
        )

    alerts.sort(key=lambda a: (a["count"], a["severity"] == "High"), reverse=True)
    return alerts


def get_dashboard_summary(db_path: str | None = None) -> dict:
    """Return overall complaint counts, breakdowns, hotspots, resolution quality, and interventions."""
    with db_session(db_path) as conn:
        totals_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'Open' THEN 1 ELSE 0 END) AS open_count,
                SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress_count,
                SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved_count,
                SUM(CASE WHEN is_repeat = 1 THEN 1 ELSE 0 END) AS repeat_count
            FROM complaints
            """
        ).fetchone()

        total = int(totals_row["total"] or 0)
        open_count = int(totals_row["open_count"] or 0)
        in_progress_count = int(totals_row["in_progress_count"] or 0)
        resolved_count = int(totals_row["resolved_count"] or 0)
        repeat_count = int(totals_row["repeat_count"] or 0)
        repeat_rate = round((repeat_count / total) * 100, 1) if total > 0 else 0.0

        category_rows = conn.execute(
            """
            SELECT category, COUNT(*) AS count
            FROM complaints
            GROUP BY category
            ORDER BY count DESC, category ASC
            """
        ).fetchall()

        department_rows = conn.execute(
            """
            SELECT department, COUNT(*) AS count
            FROM complaints
            GROUP BY department
            ORDER BY count DESC, department ASC
            """
        ).fetchall()

        location_rows = conn.execute(
            """
            SELECT location, COUNT(*) AS count
            FROM complaints
            GROUP BY location
            ORDER BY count DESC, location ASC
            """
        ).fetchall()

        int_status_rows = conn.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM preventive_interventions
            GROUP BY status
            """
        ).fetchall()
        int_status_map = {r["status"]: int(r["count"] or 0) for r in int_status_rows}
        intervention_count = sum(int_status_map.values())

        analysis_row = conn.execute(
            "SELECT COUNT(*) AS total FROM ai_analyses"
        ).fetchone()
        analysis_count = int(analysis_row["total"] or 0)

        verified_row = conn.execute(
            "SELECT COUNT(*) AS total FROM ai_analyses WHERE verification_status = 'Verified'"
        ).fetchone()
        verified_count = int(verified_row["total"] or 0)

    # Non-PII probable root causes summary for Final Dashboard
    latest_analyses = fetch_all_latest_analyses(db_path=db_path)
    all_complaints = fetch_complaints(db_path=db_path)
    comp_by_id = {c["id"]: c for c in all_complaints}
    probable_root_causes = []
    for cid, analysis in latest_analyses.items():
        if not (analysis.get("root_cause") or analysis.get("parsed_root_cause_hypotheses")):
            continue
        comp = comp_by_id.get(cid)
        if not comp:
            continue
        probable_root_causes.append(
            {
                "complaint_id": cid,
                "complaint_code": format_complaint_code(cid),
                "category": comp["category"],
                "department": comp["department"],
                "location": comp.get("location", "General Zone (Demo)"),
                "root_cause": analysis.get("root_cause", ""),
                "confidence": analysis.get("root_cause_confidence") or "Medium",
                "verification_status": analysis.get("verification_status", "Pending"),
                "recommendation_decision": analysis.get("recommendation_decision", "Pending"),
            }
        )

    interventions_list = fetch_all_interventions(db_path=db_path)[:5]
    for item in interventions_list:
        item["complaint_code"] = format_complaint_code(item["complaint_id"])

    recent_complaints = []
    for row in all_complaints[:6]:
        enriched = dict(row)
        enriched["complaint_code"] = format_complaint_code(row["id"])
        enriched["formatted_date"] = format_date(row.get("created_at"))
        enriched["short_description"] = truncate_text(row.get("description"), 95)
        recent_complaints.append(enriched)

    return {
        "total": total,
        "open_count": open_count,
        "in_progress_count": in_progress_count,
        "resolved_count": resolved_count,
        "repeat_count": repeat_count,
        "repeat_rate": repeat_rate,
        "intervention_count": intervention_count,
        "intervention_status_counts": {
            "Planned": int_status_map.get("Planned", 0),
            "In Progress": int_status_map.get("In Progress", 0),
            "Completed": int_status_map.get("Completed", 0),
        },
        "recent_interventions": interventions_list,
        "recent_complaints": recent_complaints,
        "probable_root_causes": probable_root_causes[:5],
        "analysis_count": analysis_count,
        "verified_count": verified_count,
        "location_hotspots": get_location_service_hotspots(db_path=db_path),
        "resolution_quality": get_resolution_quality_metrics(db_path=db_path),
        "trend_alerts": get_emerging_trend_alerts(
            db_path=db_path, all_complaints=all_complaints
        ),
        "by_category": [
            {
                "category": r["category"],
                "count": r["count"],
                "percent": round((r["count"] / total) * 100, 1) if total > 0 else 0,
            }
            for r in category_rows
        ],
        "by_department": [
            {
                "department": r["department"],
                "count": r["count"],
                "percent": round((r["count"] / total) * 100, 1) if total > 0 else 0,
            }
            for r in department_rows
        ],
        "by_location": [
            {
                "location": r["location"],
                "count": r["count"],
                "percent": round((r["count"] / total) * 100, 1) if total > 0 else 0,
            }
            for r in location_rows
        ],
    }


def compute_intervention_frequency_comparison(
    intervention: dict,
    all_complaints: list[dict] | None = None,
    db_path: str | None = None,
) -> dict:
    """
    Compare matching complaint frequency before vs. on/after intervention_date
    when sufficient data exists. Never claims causation.
    """
    if all_complaints is None:
        all_complaints = fetch_complaints(db_path=db_path)

    int_date = (intervention.get("intervention_date") or "").strip()[:10]
    if not int_date:
        int_date = (intervention.get("created_at") or "").strip()[:10]

    target_dept = (intervention.get("department") or "").strip()
    target_cat = (
        intervention.get("category") or intervention.get("complaint_category") or ""
    ).strip()

    # Match complaints scoped to the same department (or category if department is broad)
    scoped = [
        c
        for c in all_complaints
        if (target_dept and c.get("department") == target_dept)
        or (not target_dept and target_cat and c.get("category") == target_cat)
    ]

    if not int_date:
        return {
            "has_sufficient_data": False,
            "before_count": 0,
            "after_count": 0,
            "change_percent": None,
            "summary": "No intervention date recorded yet.",
            "disclaimer": CAUSATION_DISCLAIMER,
        }

    before_count = 0
    after_count = 0
    for c in scoped:
        c_date = (c.get("created_at") or "")[:10]
        if not c_date:
            continue
        if c_date < int_date:
            before_count += 1
        else:
            after_count += 1

    today_str = datetime.now().strftime("%Y-%m-%d")
    has_sufficient_data = (
        before_count >= 1
        and int_date <= today_str
        and (int_date < today_str or after_count >= 1)
    )

    if not has_sufficient_data:
        return {
            "has_sufficient_data": False,
            "before_count": before_count,
            "after_count": after_count,
            "change_percent": None,
            "summary": (
                f"Insufficient post-intervention data for {target_dept or target_cat} "
                f"(Before {int_date}: {before_count}, On/After {int_date}: {after_count})."
            ),
            "disclaimer": CAUSATION_DISCLAIMER,
        }

    diff = after_count - before_count
    change_pct = round((diff / before_count) * 100, 1)
    direction = "fewer" if diff < 0 else ("more" if diff > 0 else "equal")
    return {
        "has_sufficient_data": True,
        "before_count": before_count,
        "after_count": after_count,
        "change_percent": change_pct,
        "summary": (
            f"Before {int_date}: {before_count} complaint(s) | "
            f"On/After {int_date}: {after_count} complaint(s) "
            f"({change_pct:+.1f}%, {direction} observed in {target_dept or target_cat})."
        ),
        "disclaimer": CAUSATION_DISCLAIMER,
    }


def create_tracked_intervention(
    cleaned_data: dict,
    analysis_id: int | None = None,
    source: str = "Admin-Created",
    db_path: str | None = None,
) -> dict | None:
    """Create a tracked preventive intervention linked to a real complaint."""
    complaint = fetch_complaint_by_id(cleaned_data["complaint_id"], db_path=db_path)
    if not complaint:
        return None

    new_id = insert_preventive_intervention(
        complaint_id=complaint["id"],
        analysis_id=analysis_id,
        department=cleaned_data["department"],
        category=complaint["category"],
        action_title=cleaned_data["action_title"],
        recommendation=cleaned_data["recommendation"],
        prevention_mechanism=cleaned_data.get("prevention_mechanism", ""),
        priority=cleaned_data["priority"],
        status=cleaned_data["status"],
        source=source,
        intervention_date=cleaned_data.get("intervention_date") or None,
        db_path=db_path,
    )
    return fetch_intervention_by_id(new_id, db_path=db_path)


def update_tracked_intervention_status(
    intervention_id: int,
    status: str,
    notes: str | None = None,
    db_path: str | None = None,
) -> bool:
    """Update status and optional notes for a tracked preventive intervention."""
    return update_intervention_status_db(
        intervention_id,
        status=status,
        notes=notes,
        db_path=db_path,
    )


def get_interventions_overview(
    status_filter: str | None = None, db_path: str | None = None
) -> dict:
    """
    Build complete data for the Root-Cause & Preventive Interventions Hub:
      - Tracked interventions enriched with before/after frequency comparisons
      - Root-cause hypotheses awaiting or having human verification
    """
    all_complaints = fetch_complaints(db_path=db_path)
    complaint_by_id = {c["id"]: c for c in all_complaints}
    interventions = fetch_all_interventions(status=status_filter or None, db_path=db_path)

    enriched_interventions = []
    for item in interventions:
        row = dict(item)
        row["complaint_code"] = format_complaint_code(item["complaint_id"])
        row["frequency_comparison"] = compute_intervention_frequency_comparison(
            item, all_complaints=all_complaints, db_path=db_path
        )
        enriched_interventions.append(row)

    latest_analyses = fetch_all_latest_analyses(db_path=db_path)
    root_cause_reviews = []
    for cid, analysis in latest_analyses.items():
        if not (analysis.get("root_cause") or analysis.get("parsed_root_cause_hypotheses")):
            continue
        comp = complaint_by_id.get(cid)
        if not comp:
            continue
        root_cause_reviews.append(
            {
                "complaint_id": cid,
                "complaint_code": format_complaint_code(cid),
                "complaint_title": comp["title"],
                "category": comp["category"],
                "department": comp["department"],
                "analysis": analysis,
            }
        )

    return {
        "interventions": enriched_interventions,
        "root_cause_reviews": root_cause_reviews,
        "complaints": [
            {
                "id": c["id"],
                "complaint_code": format_complaint_code(c["id"]),
                "title": c["title"],
                "department": c["department"],
                "category": c["category"],
            }
            for c in all_complaints
        ],
        "causation_disclaimer": CAUSATION_DISCLAIMER,
    }


def get_analytics_chart_data(db_path: str | None = None) -> dict:
    """
    Build structured datasets for the Chart.js Analytics Dashboard:
      - Complaints by category
      - Complaints by department
      - Complaint status distribution
      - Repeat complaint statistics
    """
    summary = get_dashboard_summary(db_path=db_path)

    repeat_by_cat: dict[str, dict[str, int]] = {}
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT category, is_repeat, COUNT(*) AS cnt
            FROM complaints
            GROUP BY category, is_repeat
            """
        ).fetchall()
        for r in rows:
            cat = r["category"]
            if cat not in repeat_by_cat:
                repeat_by_cat[cat] = {"repeat": 0, "single": 0}
            if r["is_repeat"] == 1:
                repeat_by_cat[cat]["repeat"] += int(r["cnt"] or 0)
            else:
                repeat_by_cat[cat]["single"] += int(r["cnt"] or 0)

    sorted_cats = sorted(
        repeat_by_cat.items(),
        key=lambda item: item[1]["repeat"] + item[1]["single"],
        reverse=True,
    )

    non_repeat_count = max(0, summary["total"] - summary["repeat_count"])

    return {
        "summary": {
            "total": summary["total"],
            "open_count": summary["open_count"],
            "in_progress_count": summary["in_progress_count"],
            "resolved_count": summary["resolved_count"],
            "repeat_count": summary["repeat_count"],
            "non_repeat_count": non_repeat_count,
            "repeat_rate": summary["repeat_rate"],
            "intervention_count": summary["intervention_count"],
            "verified_count": summary["verified_count"],
        },
        "by_category": {
            "labels": [item["category"] for item in summary["by_category"]],
            "counts": [item["count"] for item in summary["by_category"]],
        },
        "by_department": {
            "labels": [item["department"] for item in summary["by_department"]],
            "counts": [item["count"] for item in summary["by_department"]],
        },
        "by_status": {
            "labels": ["Open", "In Progress", "Resolved"],
            "counts": [
                summary["open_count"],
                summary["in_progress_count"],
                summary["resolved_count"],
            ],
        },
        "repeat_stats": {
            "overall_labels": ["Repeat / Recurring", "Single Occurrence"],
            "overall_counts": [summary["repeat_count"], non_repeat_count],
            "category_labels": [cat for cat, _ in sorted_cats],
            "repeat_counts": [vals["repeat"] for _, vals in sorted_cats],
            "single_counts": [vals["single"] for _, vals in sorted_cats],
        },
    }
