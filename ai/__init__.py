# ai/__init__.py
# PURPOSE: Exports AI complaint intelligence, root-cause analysis, and recommendation functions.

from ai.classifier import classify_complaint
from ai.gemini_client import GeminiUnavailableError, is_gemini_configured
from ai.recommendation_engine import generate_recommendations
from ai.root_cause_analyzer import analyze_root_causes

__all__ = [
    "classify_complaint",
    "analyze_root_causes",
    "generate_recommendations",
    "GeminiUnavailableError",
    "is_gemini_configured",
]
