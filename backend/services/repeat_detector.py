# backend/services/repeat_detector.py
# PURPOSE: Feature 2 (Similar Complaint Detection) and Feature 3 (Repeat Complaint Detection).
#          Primary: Gemini semantic similarity.
#          Fallback: Pure-Python TF-IDF + Cosine Similarity (unigrams + bigrams).

import json
import math
import re
from collections import Counter

from ai.gemini_client import GeminiUnavailableError, generate_json
from ai.prompt_templates import SIMILARITY_PROMPT
from backend.models.analysis import fetch_all_latest_analyses
from backend.models.complaint import (
    fetch_complaints,
    update_complaint_repeat_flag_db,
)
from backend.utils.helpers import contains_devanagari, format_complaint_code, format_date

# Generic English + complaint boilerplate words that must NOT drive false similarity
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can",
    "could", "did", "do", "does", "done", "during", "even", "every", "for",
    "from", "get", "had", "has", "have", "having", "he", "her", "here", "his",
    "how", "i", "if", "in", "into", "is", "it", "its", "just", "last", "many",
    "may", "me", "more", "most", "my", "no", "not", "now", "of", "on", "one",
    "only", "or", "other", "our", "out", "over", "please", "she", "should",
    "since", "so", "some", "still", "such", "than", "that", "the", "their",
    "them", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "two", "under", "until", "up", "very", "was", "we", "were",
    "what", "when", "where", "which", "while", "who", "will", "with", "would",
    # Generic grievance / location filler words
    "issue", "issues", "problem", "problems", "complaint", "complaints",
    "grievance", "grievances", "facing", "causing", "caused", "need", "needs",
    "urgent", "immediately", "days", "day", "week", "weeks", "hours", "hour",
    "time", "times", "morning", "evening", "afternoon", "today", "yesterday",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
    "sunday", "near", "outside", "inside", "around", "area", "block", "floor",
    "room", "building", "campus", "department", "support", "staff", "students",
    "student", "users", "user", "people", "multiple", "several", "consecutive",
}


def _extract_meaningful_terms(text: str) -> list[str]:
    """Extract normalized meaningful unigrams and bigrams from complaint text."""
    raw_words = re.findall(r"[a-z0-9]+", (text or "").lower())
    unigrams = [w for w in raw_words if len(w) >= 2 and w not in _STOPWORDS]
    bigrams = [f"{unigrams[i]}_{unigrams[i + 1]}" for i in range(len(unigrams) - 1)]
    return unigrams + bigrams


def _extract_unigram_set(text: str) -> set[str]:
    """Return meaningful unigram vocabulary for overlap verification."""
    raw_words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in raw_words if len(w) >= 2 and w not in _STOPWORDS}


def _compute_tfidf_cosine(
    target_text: str, candidate_texts: list[str]
) -> list[tuple[float, list[str]]]:
    """
    Compute TF-IDF cosine similarity between target_text and each candidate_text.
    Returns a list of (cosine_score, shared_meaningful_unigrams) tuples.
    """
    if not candidate_texts:
        return []

    all_docs = [target_text] + candidate_texts
    tokenized_docs = [_extract_meaningful_terms(doc) for doc in all_docs]
    num_docs = len(tokenized_docs)

    doc_freq: Counter[str] = Counter()
    for tokens in tokenized_docs:
        doc_freq.update(set(tokens))

    # Smoothed IDF matching standard TF-IDF formulation
    idf = {
        term: math.log((1.0 + num_docs) / (1.0 + df)) + 1.0
        for term, df in doc_freq.items()
    }

    def _vectorize(tokens: list[str]) -> dict[str, float]:
        if not tokens:
            return {}
        tf = Counter(tokens)
        vec = {term: (1.0 + math.log(count)) * idf[term] for term, count in tf.items()}
        norm = math.sqrt(sum(val * val for val in vec.values()))
        if norm == 0.0:
            return {}
        return {term: val / norm for term, val in vec.items()}

    target_vec = _vectorize(tokenized_docs[0])
    target_unigrams = _extract_unigram_set(target_text)

    results: list[tuple[float, list[str]]] = []
    for idx, cand_tokens in enumerate(tokenized_docs[1:]):
        cand_vec = _vectorize(cand_tokens)
        if not target_vec or not cand_vec:
            results.append((0.0, []))
            continue

        dot = sum(val * cand_vec.get(term, 0.0) for term, val in target_vec.items())
        score = max(0.0, min(1.0, round(dot, 4)))

        cand_unigrams = _extract_unigram_set(candidate_texts[idx])
        shared = sorted(target_unigrams & cand_unigrams)
        results.append((score, shared))

    return results


def _match_label(score: float) -> str:
    """Assign a truthful similarity label without overclaiming exact equivalence."""
    if score >= 0.85:
        return "Strong Semantic Match"
    if score >= 0.65:
        return "Highly Similar"
    return "Related"


def _fallback_similar_complaints(
    target: dict,
    candidates: list[dict],
    fallback_reason: str,
    top_k: int = 5,
) -> dict:
    """
    TF-IDF + Cosine Similarity fallback when Gemini is unavailable.
    Guards against single-keyword false matches by requiring >= 2 shared
    meaningful concepts (or a strong composite TF-IDF score >= 0.45).
    """
    target_text = f"{target.get('title', '')} {target.get('description', '')}"
    if contains_devanagari(target_text) and not _extract_meaningful_terms(target_text):
        return {
            "matches": [],
            "source": "Fallback (Limited — Hindi Requires Gemini)",
            "used_fallback": True,
            "fallback_reason": fallback_reason,
            "language_note": (
                "Fallback Limitation: TF-IDF fallback cannot match Hindi (Devanagari) text "
                "without Gemini API semantic embeddings."
            ),
        }

    cand_texts = [
        f"{c.get('title', '')} {c.get('description', '')}" for c in candidates
    ]

    scores_and_terms = _compute_tfidf_cosine(target_text, cand_texts)
    matches: list[dict] = []

    for cand, (score, shared_terms) in zip(candidates, scores_and_terms):
        # Never claim similarity on a single stray keyword alone
        qualifies = (score >= 0.18 and len(shared_terms) >= 2) or (score >= 0.45)
        if not qualifies:
            continue

        terms_text = ", ".join(shared_terms[:5]) if shared_terms else "shared phrasing"
        matches.append(
            {
                "id": cand["id"],
                "complaint_code": format_complaint_code(cand["id"]),
                "title": cand["title"],
                "category": cand["category"],
                "department": cand["department"],
                "status": cand["status"],
                "similarity_score": round(score, 2),
                "similarity_percent": int(round(score * 100)),
                "match_label": _match_label(score),
                "reason": f"TF-IDF cosine match ({int(round(score * 100))}%) on concepts: {terms_text}.",
                "source": "Fallback (TF-IDF Cosine Similarity)",
            }
        )

    matches.sort(key=lambda m: m["similarity_score"], reverse=True)
    matches = matches[:top_k]

    return {
        "matches": matches,
        "source": "Fallback (TF-IDF Cosine Similarity)",
        "used_fallback": True,
        "fallback_reason": fallback_reason,
    }


def find_similar_complaints(
    target_complaint: dict,
    candidates: list[dict] | None = None,
    use_ai: bool = True,
    top_k: int = 5,
    db_path: str | None = None,
) -> dict:
    """
    Identify complaints with similar meanings (even when wording differs).
    Uses Gemini semantic similarity when available; falls back to TF-IDF cosine similarity.
    """
    target_id = target_complaint.get("id")
    if candidates is None:
        all_rows = fetch_complaints(db_path=db_path)
        candidates = [row for row in all_rows if row["id"] != target_id]
    else:
        candidates = [row for row in candidates if row.get("id") != target_id]

    if not candidates:
        return {
            "matches": [],
            "source": "AI (Gemini)" if use_ai else "Fallback (TF-IDF Cosine Similarity)",
            "used_fallback": not use_ai,
            "fallback_reason": None if use_ai else "AI mode disabled.",
        }

    if not use_ai:
        return _fallback_similar_complaints(
            target_complaint,
            candidates,
            fallback_reason="AI mode disabled for offline execution.",
            top_k=top_k,
        )

    # Limit prompt payload to most recent 30 candidates for fast, focused semantic comparison
    prompt_candidates = candidates[:30]
    candidate_by_id = {c["id"]: c for c in prompt_candidates}

    compact_candidates = [
        {
            "id": c["id"],
            "title": c["title"],
            "description": (c.get("description") or "")[:350],
            "category": c["category"],
            "department": c["department"],
        }
        for c in prompt_candidates
    ]

    prompt = SIMILARITY_PROMPT.format(
        target_title=target_complaint.get("title", ""),
        target_description=target_complaint.get("description", ""),
        target_department=target_complaint.get("department", ""),
        target_category=target_complaint.get("category", ""),
        candidates_json=json.dumps(compact_candidates, ensure_ascii=False),
    )

    try:
        raw = generate_json(prompt)
        if not isinstance(raw, dict) or not isinstance(raw.get("matches"), list):
            raise GeminiUnavailableError("Gemini similarity output had invalid format.")

        verified_matches: list[dict] = []
        seen_ids: set[int] = set()

        for item in raw["matches"]:
            if not isinstance(item, dict):
                continue
            try:
                cand_id = int(item.get("id"))
                score = float(item.get("similarity_score", 0.0))
            except (TypeError, ValueError):
                continue

            # Grounding guard: ONLY accept real candidate IDs that exist in SQLite
            if cand_id not in candidate_by_id or cand_id in seen_ids:
                continue

            score = max(0.0, min(1.0, round(score, 2)))
            if score < 0.50:
                continue

            seen_ids.add(cand_id)
            cand = candidate_by_id[cand_id]
            reason = str(item.get("reason") or "").strip() or (
                "Semantically related underlying grievance."
            )

            verified_matches.append(
                {
                    "id": cand_id,
                    "complaint_code": format_complaint_code(cand_id),
                    "title": cand["title"],
                    "category": cand["category"],
                    "department": cand["department"],
                    "status": cand["status"],
                    "similarity_score": score,
                    "similarity_percent": int(round(score * 100)),
                    "match_label": _match_label(score),
                    "reason": reason,
                    "source": "AI (Gemini)",
                }
            )

        verified_matches.sort(key=lambda m: m["similarity_score"], reverse=True)
        return {
            "matches": verified_matches[:top_k],
            "source": "AI (Gemini)",
            "used_fallback": False,
            "fallback_reason": None,
        }

    except GeminiUnavailableError as exc:
        return _fallback_similar_complaints(
            target_complaint,
            candidates,
            fallback_reason=str(exc),
            top_k=top_k,
        )


def detect_repeat_pattern(
    target_complaint: dict,
    similar_result: dict,
    all_complaints: list[dict],
) -> dict:
    """
    Feature 3: Identify recurring complaint patterns by category, department,
    and semantic similarity. Only cites real complaint IDs from the database.
    """
    target_id = target_complaint.get("id")
    target_category = target_complaint.get("category", "")
    target_dept = target_complaint.get("department", "")

    others = [c for c in all_complaints if c.get("id") != target_id]
    same_category = [c for c in others if c.get("category") == target_category]
    same_dept = [c for c in others if c.get("department") == target_dept]
    same_cat_dept = [
        c
        for c in others
        if c.get("category") == target_category and c.get("department") == target_dept
    ]

    similar_matches = similar_result.get("matches", [])
    semantic_ids = [m["id"] for m in similar_matches]

    # Combine semantic matches with same-category & same-department matches that are
    # semantically related, or flag a departmental category recurrence when >= 2 prior
    # complaints already exist in that exact category + department.
    supporting_ids_ordered: list[int] = []
    for cid in semantic_ids:
        if cid not in supporting_ids_ordered:
            supporting_ids_ordered.append(cid)

    cat_dept_recurrence = len(same_cat_dept) >= 2
    if cat_dept_recurrence:
        for c in same_cat_dept:
            if c["id"] not in supporting_ids_ordered:
                supporting_ids_ordered.append(c["id"])

    has_semantic_match = len(semantic_ids) >= 1
    is_repeat = has_semantic_match or cat_dept_recurrence

    if has_semantic_match and any(
        m.get("category") == target_category and m.get("department") == target_dept
        for m in similar_matches
    ):
        pattern_type = "Category + Department + Semantic Match"
    elif has_semantic_match and any(
        m.get("category") == target_category for m in similar_matches
    ):
        pattern_type = "Category + Semantic Match"
    elif has_semantic_match:
        pattern_type = "Cross-Department Semantic Match"
    elif cat_dept_recurrence:
        pattern_type = "Recurring Category & Department Pattern"
    else:
        pattern_type = "Isolated / New Complaint"

    supporting_codes = [format_complaint_code(cid) for cid in supporting_ids_ordered]
    related_count = len(supporting_ids_ordered)

    if is_repeat:
        codes_preview = ", ".join(supporting_codes[:6])
        pattern_summary = (
            f"Recurring pattern detected ({pattern_type}): {related_count} related "
            f"complaint(s) found ({codes_preview})."
        )
    else:
        pattern_summary = (
            f"No recurring pattern detected yet for {target_category} in {target_dept}."
        )

    return {
        "is_repeat": is_repeat,
        "related_count": related_count,
        "supporting_ids": supporting_ids_ordered,
        "supporting_codes": supporting_codes,
        "pattern_type": pattern_type,
        "pattern_summary": pattern_summary,
        "group_stats": {
            "same_category_count": len(same_category),
            "same_department_count": len(same_dept),
            "same_cat_dept_count": len(same_cat_dept),
        },
    }


def flag_as_repeat(complaint_id: int, is_repeat: bool = True, db_path: str | None = None) -> bool:
    """Persist the repeat flag in SQLite."""
    return update_complaint_repeat_flag_db(
        complaint_id, 1 if is_repeat else 0, db_path=db_path
    )


def get_repeat_overview(db_path: str | None = None) -> dict:
    """
    Build grouped repeat complaint clusters and recurring category/department patterns
    from actual database records for the Repeat Complaint Monitor page.
    """
    complaints = fetch_complaints(db_path=db_path)
    analyses_by_id = fetch_all_latest_analyses(db_path=db_path)
    complaint_by_id = {c["id"]: c for c in complaints}

    total = len(complaints)
    repeat_complaints = []
    clusters_map: dict[tuple[int, ...], dict] = {}

    for c in complaints:
        cid = c["id"]
        analysis = analyses_by_id.get(cid)
        sim_details = analysis.get("parsed_similarity_details", []) if analysis else []
        supporting_ids = [
            int(item["id"])
            for item in sim_details
            if isinstance(item, dict) and item.get("id") in complaint_by_id
        ]

        enriched = dict(c)
        enriched["complaint_code"] = format_complaint_code(cid)
        enriched["formatted_date"] = format_date(c.get("created_at"))
        enriched["analysis"] = analysis
        enriched["supporting_matches"] = [
            item for item in sim_details if isinstance(item, dict) and item.get("id") in complaint_by_id
        ]
        enriched["supporting_codes"] = [format_complaint_code(sid) for sid in supporting_ids]

        if c.get("is_repeat") == 1 or supporting_ids:
            repeat_complaints.append(enriched)

        if supporting_ids:
            group_ids = tuple(sorted({cid, *supporting_ids}))
            if group_ids not in clusters_map:
                members = []
                for member_id in group_ids:
                    m = complaint_by_id[member_id]
                    members.append(
                        {
                            "id": member_id,
                            "complaint_code": format_complaint_code(member_id),
                            "title": m["title"],
                            "category": m["category"],
                            "department": m["department"],
                            "status": m["status"],
                        }
                    )
                top_score = max(
                    (int(item.get("similarity_percent", 0)) for item in enriched["supporting_matches"]),
                    default=0,
                )
                clusters_map[group_ids] = {
                    "group_key": ", ".join(format_complaint_code(mid) for mid in group_ids),
                    "member_count": len(members),
                    "members": members,
                    "primary_category": c["category"],
                    "primary_department": c["department"],
                    "top_similarity_percent": top_score,
                    "source": (analysis or {}).get("analysis_source", "Baseline"),
                }

    # Also summarize recurring Category + Department hotspots (>= 2 complaints)
    hotspot_counts: dict[tuple[str, str], list[dict]] = {}
    for c in complaints:
        key = (c["category"], c["department"])
        hotspot_counts.setdefault(key, []).append(c)

    department_patterns = []
    for (cat, dept), items in hotspot_counts.items():
        if len(items) >= 2:
            department_patterns.append(
                {
                    "category": cat,
                    "department": dept,
                    "count": len(items),
                    "complaint_codes": [format_complaint_code(i["id"]) for i in items],
                    "complaint_ids": [i["id"] for i in items],
                }
            )
    department_patterns.sort(key=lambda p: p["count"], reverse=True)

    repeat_count = sum(1 for c in complaints if c.get("is_repeat") == 1)
    repeat_rate = round((repeat_count / total) * 100, 1) if total > 0 else 0.0

    clusters = sorted(
        clusters_map.values(),
        key=lambda cl: (cl["member_count"], cl["top_similarity_percent"]),
        reverse=True,
    )

    return {
        "total_complaints": total,
        "repeat_count": repeat_count,
        "repeat_rate": repeat_rate,
        "repeat_complaints": repeat_complaints,
        "clusters": clusters,
        "department_patterns": department_patterns,
    }
