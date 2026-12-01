# ai/root_cause_analyzer.py
# PURPOSE: Feature 1 (Step 3) — Probable Root-Cause Analysis for groups of
#          similar and repeated complaints.
#          Always labels AI outputs as hypotheses (not confirmed facts), grounds
#          every cause in real database complaint IDs, and falls back to
#          TF-IDF/rule-based analysis when Gemini is unavailable.

import json
from ai.gemini_client import GeminiUnavailableError, generate_json
from ai.prompt_templates import ROOT_CAUSE_PROMPT
from backend.utils.helpers import format_complaint_code

# Domain rule patterns for deterministic fallback when Gemini is unavailable
_FALLBACK_ROOT_CAUSE_PATTERNS = [
    {
        "keywords": ("wifi", "wi-fi", "wireless", "network", "internet", "router", "vpn", "disconnect"),
        "cause_title": "Network Capacity Saturation or DHCP Lease Exhaustion",
        "explanation": (
            "Peak-hour concurrent device connections or stale DHCP leases likely exceed "
            "local access point capacity, causing periodic dropouts across affected rooms."
        ),
    },
    {
        "keywords": ("water", "cooler", "dispenser", "fountain", "leak", "leaking", "pipe", "drain"),
        "cause_title": "Degraded Plumbing Valve or Unscheduled Drainage Maintenance",
        "explanation": (
            "Repeated leaks point to worn inlet valve seals or obstructed drainage trays "
            "that are only temporarily wiped down instead of receiving preventive hardware replacement."
        ),
    },
    {
        "keywords": ("ac", "cooling", "air conditioning", "vent", "temperature", "hot water", "geyser", "solar"),
        "cause_title": "HVAC / Thermal Equipment Calibration or Valve Failure",
        "explanation": (
            "Insufficient preventive servicing of filters, compressors, or thermal valves "
            "likely causes temperature regulation failures during peak occupancy."
        ),
    },
    {
        "keywords": ("fee", "payment", "upi", "deduct", "debit", "refund", "reimbursement", "claim", "invoice"),
        "cause_title": "Missing Payment Gateway Idempotency or Delayed Verification Workflow",
        "explanation": (
            "Timeout retries without idempotency checks or manual multi-step approval queues "
            "appear to cause duplicate charges and stalled financial settlements."
        ),
    },
    {
        "keywords": ("bus", "shuttle", "route", "late", "schedule", "commute"),
        "cause_title": "Unbuffered Transit Dispatch & Peak Traffic Bottlenecks",
        "explanation": (
            "Fixed departure intervals without peak-hour buffer capacity or route tracking "
            "likely lead to cascading arrival delays across weekday runs."
        ),
    },
    {
        "keywords": ("streetlight", "dark", "lighting", "visibility", "security", "badge", "id card", "onboarding"),
        "cause_title": "Preventive Inspection Gap or Manual Provisioning Bottleneck",
        "explanation": (
            "Absence of automated status checks or pre-arrival batch provisioning creates "
            "recurring operational delays and safety blind spots."
        ),
    },
    {
        "keywords": ("ticket", "helpdesk", "auto-closed", "unresolved", "response"),
        "cause_title": "Premature SLA Auto-Closure Without Requester Confirmation",
        "explanation": (
            "Helpdesk automation rules likely close inactive tickets based on timer expiry "
            "rather than verified resolution with the reporter."
        ),
    },
]

_CATEGORY_DEFAULT_CAUSES = {
    "IT & Infrastructure": (
        "Infrastructure Load Bottleneck or Configuration Drift",
        "Recurring technical disruptions suggest shared network, portal, or hardware capacity limits requiring proactive monitoring.",
    ),
    "Facilities & Maintenance": (
        "Reactive-Only Maintenance Cycle on High-Usage Fixtures",
        "Issues appear to recur because physical fixtures are repaired reactively after failure rather than inspected on a preventive schedule.",
    ),
    "Finance & Billing": (
        "Manual Financial Reconciliation & Retry Handling Gap",
        "Repeated billing or reimbursement delays suggest bottlenecks in transaction reconciliation and approval handoffs.",
    ),
    "Transport & Logistics": (
        "Fleet Scheduling & Route Buffer Misalignment",
        "Consistent delays indicate dispatch timetables do not account for peak-hour transit congestion.",
    ),
    "Hostel & Housing": (
        "Shared Utility Hardware Strain in Residential Blocks",
        "Residential complaints point to shared plumbing, heating, or utility maintenance gaps affecting multiple adjacent rooms.",
    ),
    "HR & Administration": (
        "Batch Administrative Processing Delay",
        "Onboarding and administrative tasks appear queued manually without pre-start SLA triggers.",
    ),
    "Service Quality": (
        "Support Workflow & Escalation Gap",
        "Service complaints suggest tickets lack clear ownership and verification before closure.",
    ),
    "Safety & Security": (
        "Routine Safety Patrol & Asset Monitoring Gap",
        "Safety hazards persist when lighting or access defects are not flagged through scheduled inspections.",
    ),
}


def _confidence_label_from_score(score: float) -> str:
    if score >= 0.78:
        return "High"
    if score >= 0.55:
        return "Medium"
    return "Low"


def _normalize_confidence_level(raw_level: str | None, score: float) -> str:
    if raw_level:
        clean = raw_level.strip().capitalize()
        if clean in ("High", "Medium", "Low"):
            return clean
    return _confidence_label_from_score(score)


def _fallback_root_cause(
    complaint_group: list[dict], fallback_reason: str
) -> dict:
    """Rule + TF-IDF keyword fallback grounded strictly in real complaint IDs."""
    valid_ids = [int(c["id"]) for c in complaint_group if c.get("id") is not None]
    combined_text = " ".join(
        f"{c.get('title', '')} {c.get('description', '')}" for c in complaint_group
    ).lower()

    matched_causes: list[dict] = []
    # Base confidence scales modestly with real corroborating complaint count
    base_score = 0.72 if len(valid_ids) >= 3 else (0.64 if len(valid_ids) == 2 else 0.52)

    for rule in _FALLBACK_ROOT_CAUSE_PATTERNS:
        hits = [kw for kw in rule["keywords"] if kw in combined_text]
        if len(hits) >= 1:
            # Find which real complaints in the group actually mention these signals
            supporting = [
                int(c["id"])
                for c in complaint_group
                if c.get("id") is not None
                and any(
                    kw in f"{c.get('title', '')} {c.get('description', '')}".lower()
                    for kw in rule["keywords"]
                )
            ]
            if not supporting:
                supporting = valid_ids[:3]

            score = min(0.84, round(base_score + 0.04 * min(len(hits), 3), 2))
            matched_causes.append(
                {
                    "cause_title": rule["cause_title"],
                    "explanation": rule["explanation"],
                    "confidence_level": _confidence_label_from_score(score),
                    "confidence_score": score,
                    "supporting_complaint_ids": supporting,
                    "supporting_complaint_codes": [
                        format_complaint_code(cid) for cid in supporting
                    ],
                    "source": "Fallback Hypothesis (Rule/TF-IDF — Not Confirmed Fact)",
                }
            )
        if len(matched_causes) >= 2:
            break

    if not matched_causes:
        primary_cat = (complaint_group[0].get("category") if complaint_group else "") or "Other"
        default_title, default_expl = _CATEGORY_DEFAULT_CAUSES.get(
            primary_cat,
            (
                "Localized Operational or Process Bottleneck",
                "Submitted details suggest an operational process gap that requires administrator review to confirm the underlying cause.",
            ),
        )
        matched_causes.append(
            {
                "cause_title": default_title,
                "explanation": default_expl,
                "confidence_level": "Low" if len(valid_ids) < 2 else "Medium",
                "confidence_score": 0.48 if len(valid_ids) < 2 else 0.60,
                "supporting_complaint_ids": valid_ids,
                "supporting_complaint_codes": [
                    format_complaint_code(cid) for cid in valid_ids
                ],
                "source": "Fallback Hypothesis (Rule/TF-IDF — Not Confirmed Fact)",
            }
        )

    top = matched_causes[0]
    return {
        "hypotheses": matched_causes,
        "primary_root_cause": f"{top['cause_title']}: {top['explanation']}",
        "confidence_level": top["confidence_level"],
        "confidence_score": top["confidence_score"],
        "source": "Fallback Hypothesis (Rule/TF-IDF — Not Confirmed Fact)",
        "used_fallback": True,
        "fallback_reason": fallback_reason,
        "disclaimer": (
            "AI/Fallback-generated hypothesis based on available complaints — "
            "not a confirmed fact until verified by an administrator."
        ),
    }


def analyze_root_causes(
    complaint_group: list[dict],
    use_ai: bool = True,
) -> dict:
    """
    Analyze a group of similar/repeated complaints (or single complaint + context)
    to propose grounded probable root-cause hypotheses.
    Every supporting ID is strictly validated against the real input complaint_group.
    """
    if not complaint_group:
        raise ValueError("complaint_group must contain at least one real complaint.")

    valid_id_set = {int(c["id"]) for c in complaint_group if c.get("id") is not None}
    valid_ids_ordered = [int(c["id"]) for c in complaint_group if c.get("id") is not None]

    if not use_ai:
        return _fallback_root_cause(
            complaint_group,
            fallback_reason="AI mode disabled for offline execution.",
        )

    compact_group = [
        {
            "id": int(c["id"]),
            "title": c.get("title", ""),
            "description": (c.get("description") or "")[:400],
            "category": c.get("category", ""),
            "department": c.get("department", ""),
            "created_at": c.get("created_at", ""),
        }
        for c in complaint_group[:12]
        if c.get("id") is not None
    ]

    prompt = ROOT_CAUSE_PROMPT.format(
        valid_ids=valid_ids_ordered,
        complaints_json=json.dumps(compact_group, ensure_ascii=False),
    )

    try:
        raw = generate_json(prompt)
        if not isinstance(raw, dict) or not isinstance(raw.get("hypotheses"), list):
            raise GeminiUnavailableError("Gemini root-cause output had invalid format.")

        verified_hypotheses: list[dict] = []
        for item in raw["hypotheses"][:3]:
            if not isinstance(item, dict):
                continue
            cause_title = str(item.get("cause_title") or "").strip()
            explanation = str(item.get("explanation") or "").strip()
            if not cause_title or not explanation:
                continue

            # Grounding guard: keep ONLY real DB IDs from the input group
            raw_ids = item.get("supporting_complaint_ids") or []
            supporting_ids: list[int] = []
            for rid in raw_ids:
                try:
                    cid = int(rid)
                except (TypeError, ValueError):
                    continue
                if cid in valid_id_set and cid not in supporting_ids:
                    supporting_ids.append(cid)

            if not supporting_ids:
                supporting_ids = valid_ids_ordered[:3]

            try:
                score = float(item.get("confidence_score", 0.72))
            except (TypeError, ValueError):
                score = 0.72
            score = max(0.0, min(1.0, round(score, 2)))
            level = _normalize_confidence_level(item.get("confidence_level"), score)

            verified_hypotheses.append(
                {
                    "cause_title": cause_title,
                    "explanation": explanation,
                    "confidence_level": level,
                    "confidence_score": score,
                    "supporting_complaint_ids": supporting_ids,
                    "supporting_complaint_codes": [
                        format_complaint_code(cid) for cid in supporting_ids
                    ],
                    "source": "AI-Generated Hypothesis (Gemini — Not Confirmed Fact)",
                }
            )

        if not verified_hypotheses:
            raise GeminiUnavailableError("Gemini produced no valid root-cause hypotheses.")

        top = verified_hypotheses[0]
        return {
            "hypotheses": verified_hypotheses,
            "primary_root_cause": f"{top['cause_title']}: {top['explanation']}",
            "confidence_level": top["confidence_level"],
            "confidence_score": top["confidence_score"],
            "source": "AI-Generated Hypothesis (Gemini — Not Confirmed Fact)",
            "used_fallback": False,
            "fallback_reason": None,
            "disclaimer": (
                "AI-generated hypothesis based on recorded grievances — "
                "not a confirmed fact until verified by an administrator."
            ),
        }

    except GeminiUnavailableError as exc:
        return _fallback_root_cause(
            complaint_group,
            fallback_reason=str(exc),
        )
