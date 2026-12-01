# ai/classifier.py
# PURPOSE: Feature 1 — AI Complaint Categorization with Gemini primary path
#          and deterministic keyword/TF-IDF fallback when Gemini is unavailable.

import re
from config import Config
from ai.gemini_client import GeminiUnavailableError, generate_json
from ai.prompt_templates import CLASSIFICATION_PROMPT
from backend.utils.helpers import contains_devanagari

# Keyword signals used ONLY when Gemini is unavailable (fallback mode)
_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "IT & Infrastructure": [
        "wifi", "wi-fi", "internet", "network", "router", "vpn", "server",
        "laptop", "computer", "projector", "hdmi", "portal", "login",
        "password", "software", "printer", "ethernet", "bandwidth", "timeout",
    ],
    "Facilities & Maintenance": [
        "water", "cooler", "leak", "leakage", "plumbing", "pipe", "ac",
        "air conditioning", "cooling", "fan", "elevator", "lift", "toilet",
        "washroom", "restroom", "repair", "broken", "tiles", "roof", "cleaning",
    ],
    "Finance & Billing": [
        "fee", "fees", "payment", "refund", "deduction", "debit", "upi",
        "invoice", "receipt", "billing", "reimbursement", "salary", "payroll",
        "claim", "expense", "tuition", "transaction", "bank", "charge",
    ],
    "HR & Administration": [
        "onboarding", "intern", "badge", "id card", "leave", "attendance",
        "hr", "human resources", "document", "certificate", "approval",
        "policy", "recruitment", "joining", "staffing",
    ],
    "Transport & Logistics": [
        "bus", "shuttle", "transport", "route", "driver", "late", "commute",
        "parking", "vehicle", "pickup", "drop", "schedule", "traffic",
    ],
    "Hostel & Housing": [
        "hostel", "dorm", "room", "mess", "hot water", "geyser", "solar",
        "warden", "bed", "mattress", "laundry", "housing", "curfew",
    ],
    "Service Quality": [
        "ticket", "helpdesk", "support", "response", "auto-closed", "rude",
        "delayed response", "unresolved", "customer service", "follow-up", "sla",
    ],
    "Safety & Security": [
        "streetlight", "dark", "lighting", "security", "guard", "cctv",
        "camera", "hazard", "slippery", "fire", "emergency", "theft", "gate",
        "visibility", "unsafe", "safety",
    ],
}


def _normalize_category(raw_category: str | None) -> str | None:
    """Match a returned category string against Config.COMPLAINT_CATEGORIES."""
    if not raw_category:
        return None
    candidate = raw_category.strip().lower()
    for allowed in Config.COMPLAINT_CATEGORIES:
        if allowed.lower() == candidate:
            return allowed
    for allowed in Config.COMPLAINT_CATEGORIES:
        if allowed.lower() in candidate or candidate in allowed.lower():
            return allowed
    return None


def _fallback_classify(title: str, description: str, fallback_reason: str) -> dict:
    """Classify a complaint deterministically using weighted keyword signals."""
    combined = f"{title} {description}".lower()
    has_hindi = contains_devanagari(combined)
    tokens = set(re.findall(r"[a-z0-9\-]+", combined))

    if has_hindi and not tokens:
        return {
            "category": "Other",
            "explanation": (
                "Fallback Limitation: This complaint is written in Hindi (Devanagari). "
                "Offline keyword fallback supports English tokens only; Gemini API is required "
                "for reliable Hindi categorization."
            ),
            "confidence": 0.25,
            "source": "Fallback (Limited — Hindi Requires Gemini)",
            "used_fallback": True,
            "fallback_reason": fallback_reason,
            "language_note": (
                "Fallback Limitation: Reliable Hindi (Devanagari) classification is unavailable offline; "
                "connect Gemini API for language-aware analysis."
            ),
        }

    scores: dict[str, tuple[int, list[str]]] = {}
    for category, keywords in _CATEGORY_KEYWORDS.items():
        matched: list[str] = []
        score = 0
        for kw in keywords:
            if " " in kw or "-" in kw:
                if kw in combined:
                    matched.append(kw)
                    score += 2
            elif kw in tokens:
                matched.append(kw)
                score += 1
        if score > 0:
            scores[category] = (score, matched)

    if scores:
        best_category = max(scores.items(), key=lambda item: item[1][0])[0]
        best_score, matched_terms = scores[best_category]
        confidence = min(0.88, round(0.55 + 0.08 * best_score, 2))
        terms_preview = ", ".join(matched_terms[:4])
        explanation = (
            f"Fallback classification based on domain indicators ({terms_preview}) "
            f"pointing to {best_category}."
        )
    else:
        best_category = "Other"
        confidence = 0.45
        explanation = (
            "Fallback classification assigned 'Other' because no strong category-specific "
            "keywords were detected in the title or description."
        )

    language_note = (
        "Fallback Limitation: Complaint contains Hindi (Devanagari) text; offline fallback only evaluates English tokens."
        if has_hindi
        else ""
    )

    return {
        "category": best_category,
        "explanation": explanation,
        "confidence": confidence,
        "source": "Fallback (Keyword/TF-IDF)",
        "used_fallback": True,
        "fallback_reason": fallback_reason,
        "language_note": language_note,
    }


def classify_complaint(title: str, description: str, use_ai: bool = True) -> dict:
    """
    Analyze complaint title and description to assign a category and short explanation.
    Uses Gemini API when available and enabled; otherwise uses deterministic fallback.
    """
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()

    if not use_ai:
        return _fallback_classify(
            clean_title,
            clean_desc,
            fallback_reason="AI mode disabled for offline execution.",
        )

    categories_text = "\n".join(f"- {cat}" for cat in Config.COMPLAINT_CATEGORIES)
    prompt = CLASSIFICATION_PROMPT.format(
        categories=categories_text,
        title=clean_title,
        description=clean_desc,
    )

    try:
        result = generate_json(prompt)
        if not isinstance(result, dict):
            raise GeminiUnavailableError("Expected JSON object from Gemini classifier.")

        category = _normalize_category(result.get("category"))
        if not category:
            raise GeminiUnavailableError("Gemini returned an unrecognized category.")

        explanation = str(result.get("explanation") or "").strip()
        if not explanation:
            explanation = f"Classified under {category} based on the complaint details."

        try:
            confidence = float(result.get("confidence", 0.85))
        except (TypeError, ValueError):
            confidence = 0.85
        confidence = max(0.0, min(1.0, round(confidence, 2)))

        return {
            "category": category,
            "explanation": explanation,
            "confidence": confidence,
            "source": "AI (Gemini)",
            "used_fallback": False,
            "fallback_reason": None,
        }

    except GeminiUnavailableError as exc:
        return _fallback_classify(
            clean_title,
            clean_desc,
            fallback_reason=str(exc),
        )
