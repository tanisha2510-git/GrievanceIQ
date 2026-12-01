# ai/recommendation_engine.py
# PURPOSE: Feature 2 (Step 3) — Preventive Recommendations engine.
#          Generates specific, realistic preventive actions for each probable
#          root cause, including department, priority, and prevention mechanism.

import json
from config import Config
from ai.gemini_client import GeminiUnavailableError, generate_json
from ai.prompt_templates import RECOMMENDATION_PROMPT

_VALID_PRIORITIES = {"High", "Medium", "Low"}

_FALLBACK_RECOMMENDATIONS_BY_CATEGORY = {
    "IT & Infrastructure": [
        {
            "action_title": "Audit Peak-Hour Network Load & Expand AP / DHCP Pool",
            "recommendation": (
                "Inspect router telemetry during 10 AM - 2 PM peak hours, shorten DHCP "
                "lease timers, and deploy additional high-density access points where drop rates spike."
            ),
            "department": "IT Support",
            "priority": "High",
            "prevention_mechanism": (
                "Prevents concurrent device spikes from exhausting IP allocations or "
                "saturating single access points during scheduled classes."
            ),
        },
        {
            "action_title": "Set Automated Connectivity Alerting Before Classes",
            "recommendation": (
                "Enable automated ping and packet-loss alerts for instructional blocks "
                "15 minutes before morning sessions."
            ),
            "department": "IT Support",
            "priority": "Medium",
            "prevention_mechanism": (
                "Detects degraded switches early so technicians intervene before users experience dropouts."
            ),
        },
    ],
    "Facilities & Maintenance": [
        {
            "action_title": "Replace Worn Hardware & Schedule Bi-Weekly Preventive Inspection",
            "recommendation": (
                "Replace failing valves, seals, or cooling filters permanently and add "
                "high-traffic fixtures to a recurring bi-weekly inspection checklist."
            ),
            "department": "Facilities & Maintenance",
            "priority": "High",
            "prevention_mechanism": (
                "Addresses the underlying mechanical wear rather than temporary cleanup, "
                "catching leaks or HVAC drift before complaints recur."
            ),
        },
    ],
    "Finance & Billing": [
        {
            "action_title": "Enforce Payment Idempotency & Automated Reconciliation Alerts",
            "recommendation": (
                "Add transaction idempotency keys for gateway timeout retries and flag "
                "unverified claims older than 14 days in the Finance dashboard."
            ),
            "department": "Finance & Payroll",
            "priority": "High",
            "prevention_mechanism": (
                "Stops duplicate charges on network timeouts and prevents reimbursement claims "
                "from stalling silently in approval queues."
            ),
        },
    ],
    "Transport & Logistics": [
        {
            "action_title": "Add Peak-Hour Dispatch Buffer & Backup Shuttle Allocation",
            "recommendation": (
                "Shift morning departure 10 minutes earlier on congested routes and keep one "
                "standby shuttle assigned for peak 8:00 AM windows."
            ),
            "department": "Campus Transport",
            "priority": "High",
            "prevention_mechanism": (
                "Absorbs weekday traffic variance so cascading late arrivals do not repeat."
            ),
        },
    ],
    "Hostel & Housing": [
        {
            "action_title": "Inspect Rooftop Solar Valves & Add Daily Morning Telemetry Check",
            "recommendation": (
                "Service pressure valves and backup heating elements across residential blocks "
                "and log morning outlet temperatures prior to 6:30 AM."
            ),
            "department": "Hostel & Housing",
            "priority": "High",
            "prevention_mechanism": (
                "Ensures valve faults or overnight heating drops are resolved before peak morning usage."
            ),
        },
    ],
    "HR & Administration": [
        {
            "action_title": "Pre-Provision Access Badges 72 Hours Before Joining Date",
            "recommendation": (
                "Trigger automated ID badge batch generation upon offer acceptance confirmation "
                "instead of waiting for arrival day."
            ),
            "department": "Human Resources",
            "priority": "Medium",
            "prevention_mechanism": (
                "Eliminates onboarding entry bottlenecks for cohorts and interns."
            ),
        },
    ],
    "Safety & Security": [
        {
            "action_title": "Institute Dusk Lighting Patrol & Rapid Replacement Stock",
            "recommendation": (
                "Add a 6:00 PM security walkway lighting verification check and keep spare LED "
                "drivers in on-site maintenance inventory."
            ),
            "department": "Campus Security",
            "priority": "High",
            "prevention_mechanism": (
                "Identifies dark walkways immediately after sunset and prevents multi-day outages."
            ),
        },
    ],
    "Service Quality": [
        {
            "action_title": "Disable Auto-Closure Without Requester Confirmation",
            "recommendation": (
                "Update helpdesk workflow rules so unresolved tickets escalate to a supervisor "
                "after 24 hours instead of auto-closing after 48 hours."
            ),
            "department": "IT Support",
            "priority": "High",
            "prevention_mechanism": (
                "Prevents premature ticket closure and ensures issues stay visible until genuinely fixed."
            ),
        },
    ],
}


def _normalize_priority(raw_priority: str | None) -> str:
    if raw_priority:
        clean = raw_priority.strip().capitalize()
        if clean in _VALID_PRIORITIES:
            return clean
    return "Medium"


def _fallback_recommendations(
    hypotheses: list[dict],
    category: str,
    department: str,
    fallback_reason: str,
) -> dict:
    """Return realistic domain-specific preventive recommendations when Gemini is unavailable."""
    templates = _FALLBACK_RECOMMENDATIONS_BY_CATEGORY.get(category)
    recs: list[dict] = []

    if templates:
        for tpl in templates:
            recs.append(
                {
                    "action_title": tpl["action_title"],
                    "recommendation": tpl["recommendation"],
                    "department": department or tpl["department"],
                    "priority": tpl["priority"],
                    "prevention_mechanism": tpl["prevention_mechanism"],
                    "source": "Fallback Recommendation (Rule-Based)",
                }
            )
    else:
        cause_ref = hypotheses[0]["cause_title"] if hypotheses else "identified operational gap"
        recs.append(
            {
                "action_title": f"Establish Preventive Standard Operating Check for {department or 'Department'}",
                "recommendation": (
                    f"Review workflow steps linked to '{cause_ref}', assign a dedicated owner "
                    f"in {department or 'Operations'}, and institute a recurring weekly audit."
                ),
                "department": department or "General Administration",
                "priority": "Medium",
                "prevention_mechanism": (
                    "Creates proactive verification before complaints accumulate into repeat incidents."
                ),
                "source": "Fallback Recommendation (Rule-Based)",
            }
        )

    return {
        "recommendations": recs,
        "source": "Fallback Recommendation (Rule-Based)",
        "used_fallback": True,
        "fallback_reason": fallback_reason,
    }


def generate_recommendations(
    hypotheses: list[dict],
    category: str,
    department: str,
    use_ai: bool = True,
) -> dict:
    """
    Generate practical preventive recommendations addressing the probable root causes.
    Uses Gemini API when available; falls back cleanly to rule-based recommendations.
    """
    if not use_ai:
        return _fallback_recommendations(
            hypotheses,
            category=category,
            department=department,
            fallback_reason="AI mode disabled for offline execution.",
        )

    prompt = RECOMMENDATION_PROMPT.format(
        departments=", ".join(Config.DEPARTMENTS),
        category=category or "Other",
        department=department or "General Administration",
        hypotheses_json=json.dumps(hypotheses[:3], ensure_ascii=False),
    )

    try:
        raw = generate_json(prompt)
        if not isinstance(raw, dict) or not isinstance(raw.get("recommendations"), list):
            raise GeminiUnavailableError("Gemini recommendations output had invalid format.")

        verified_recs: list[dict] = []
        for item in raw["recommendations"][:3]:
            if not isinstance(item, dict):
                continue
            action_title = str(item.get("action_title") or "").strip()
            recommendation = str(item.get("recommendation") or "").strip()
            mechanism = str(item.get("prevention_mechanism") or "").strip()
            resp_dept = str(item.get("department") or department or "General Administration").strip()
            priority = _normalize_priority(item.get("priority"))

            if not action_title or not recommendation:
                continue
            if not mechanism:
                mechanism = (
                    "Addresses the probable underlying root cause to reduce repeat occurrences."
                )

            verified_recs.append(
                {
                    "action_title": action_title,
                    "recommendation": recommendation,
                    "department": resp_dept,
                    "priority": priority,
                    "prevention_mechanism": mechanism,
                    "source": "AI-Suggested Recommendation (Gemini)",
                }
            )

        if not verified_recs:
            raise GeminiUnavailableError("Gemini produced no valid recommendations.")

        return {
            "recommendations": verified_recs,
            "source": "AI-Suggested Recommendation (Gemini)",
            "used_fallback": False,
            "fallback_reason": None,
        }

    except GeminiUnavailableError as exc:
        return _fallback_recommendations(
            hypotheses,
            category=category,
            department=department,
            fallback_reason=str(exc),
        )
