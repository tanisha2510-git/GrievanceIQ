# ai/prompt_templates.py
# PURPOSE: Central prompt templates for Gemini AI complaint intelligence,
#          probable root-cause analysis, and preventive recommendations.

CLASSIFICATION_PROMPT = """You are an expert bilingual (English and Hindi) grievance triage assistant for GrievanceIQ.
The complaint may be written in English, Hindi (Devanagari script), or Hinglish.
Analyze the complaint title and description below and assign it to EXACTLY ONE category from this allowed list:
{categories}

Complaint Title: {title}
Complaint Description: {description}

Respond with valid JSON only (no markdown fences) using this exact structure (write explanation in clear English):
{{
  "category": "<one exact category name from the allowed list>",
  "confidence": <number between 0.0 and 1.0>,
  "explanation": "<1 to 2 clear sentences explaining why this category fits>"
}}
"""

SIMILARITY_PROMPT = """You are an expert bilingual (English and Hindi) semantic similarity analyst for GrievanceIQ.
Complaints may be in English, Hindi (Devanagari), or Hinglish. Compare meaning across languages too.
Compare the TARGET COMPLAINT against the CANDIDATE COMPLAINTS below and identify ONLY candidates that describe a genuinely similar underlying issue or problem meaning, even if they use completely different wording, synonyms, or different languages (Hindi vs English).

STRICT RULES:
1. Do NOT mark two complaints as similar merely because they share a generic word like "issue", "problem", "block", "portal", "service", or "delay".
2. Only return IDs that appear verbatim in the CANDIDATE COMPLAINTS list. Never invent IDs.
3. Score semantic similarity from 0.0 to 1.0 (only include matches >= 0.50).
4. Explain briefly WHY the underlying meaning is similar.

TARGET COMPLAINT:
Title: {target_title}
Description: {target_description}
Department: {target_department}
Category: {target_category}

CANDIDATE COMPLAINTS (JSON):
{candidates_json}

Respond with valid JSON only (no markdown fences) using this exact structure:
{{
  "matches": [
    {{
      "id": <integer candidate id>,
      "similarity_score": <number between 0.50 and 1.0>,
      "reason": "<1 short sentence explaining the shared underlying problem>"
    }}
  ]
}}
If no candidate shares a genuine underlying problem, return {{"matches": []}}.
"""

ROOT_CAUSE_PROMPT = """You are an operational root-cause intelligence analyst for GrievanceIQ.
Analyze the group of related/repeated complaints below and propose 1 to 2 PROBABLE underlying root causes (treated strictly as hypotheses to be reviewed by a human administrator, NOT confirmed facts).

STRICT GROUNDING RULES:
1. Base your hypotheses ONLY on the complaints provided below.
2. Every hypothesis MUST cite supporting_complaint_ids taken strictly from the provided complaint IDs: {valid_ids}. NEVER invent complaint IDs.
3. Keep explanations concise, specific, and plain-English (2-3 sentences).
4. Assign confidence_level strictly as "High", "Medium", or "Low" and confidence_score between 0.0 and 1.0.

COMPLAINT GROUP (JSON):
{complaints_json}

Respond with valid JSON only (no markdown fences) using this exact structure:
{{
  "hypotheses": [
    {{
      "cause_title": "<short descriptive cause title>",
      "explanation": "<2-3 clear sentences explaining the probable underlying mechanism>",
      "confidence_level": "High" | "Medium" | "Low",
      "confidence_score": <number between 0.0 and 1.0>,
      "supporting_complaint_ids": [<integer id from valid_ids>]
    }}
  ]
}}
"""

RECOMMENDATION_PROMPT = """You are a preventive operations advisor for GrievanceIQ.
Given the probable root-cause hypotheses and complaint context below, propose 1 to 3 practical, specific, and realistic preventive actions to stop these complaints from recurring.

ALLOWED DEPARTMENTS:
{departments}

COMPLAINT CONTEXT:
Category: {category}
Department: {department}

PROBABLE ROOT CAUSES (JSON):
{hypotheses_json}

Respond with valid JSON only (no markdown fences) using this exact structure:
{{
  "recommendations": [
    {{
      "action_title": "<short concrete action title>",
      "recommendation": "<specific operational steps to execute>",
      "department": "<most appropriate responsible department>",
      "priority": "High" | "Medium" | "Low",
      "prevention_mechanism": "<1-2 sentences explaining how this action prevents future recurrence>"
    }}
  ]
}}
"""
