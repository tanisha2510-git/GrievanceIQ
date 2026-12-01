# ai/gemini_client.py
# PURPOSE: Centralized Gemini API client using the google-genai SDK.
#          Reads GEMINI_API_KEY securely from the environment and never exposes it.

import json
import os
import re
from typing import Any

from config import Config

PLACEHOLDER_KEYS = {"", "your-gemini-api-key-here", "your_gemini_api_key_here"}


class GeminiUnavailableError(Exception):
    """Raised when Gemini cannot be reached, is unconfigured, or returns an invalid response."""


def _get_api_key() -> str:
    """Safely retrieve the Gemini API key from environment or Config."""
    key = (os.getenv("GEMINI_API_KEY") or Config.GEMINI_API_KEY or "").strip()
    return key


def is_gemini_configured() -> bool:
    """Return True if a non-placeholder GEMINI_API_KEY is present."""
    key = _get_api_key()
    return bool(key) and key not in PLACEHOLDER_KEYS


def _extract_json_block(raw_text: str) -> Any:
    """Parse JSON from a Gemini response, stripping optional Markdown code fences."""
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Attempt to locate the first JSON object or array in the output
        match = re.search(r"(\{.*\}|\[.*\])", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(1))
        raise


def generate_text(prompt: str, model_name: str | None = None) -> str:
    """
    Send a prompt to Gemini and return the generated text.
    Raises GeminiUnavailableError on missing credentials, quota limits, or network errors.
    """
    api_key = _get_api_key()
    if not api_key or api_key in PLACEHOLDER_KEYS:
        raise GeminiUnavailableError("GEMINI_API_KEY is not configured.")

    try:
        from google import genai
        from google.genai.errors import APIError
    except ImportError as exc:
        raise GeminiUnavailableError(f"google-genai SDK is unavailable: {exc}") from exc

    primary_model = model_name or Config.GEMINI_MODEL or "gemini-3.5-flash"

    try:
        client = genai.Client(api_key=api_key)
        try:
            response = client.models.generate_content(
                model=primary_model,
                contents=prompt,
            )
        except APIError as api_err:
            if api_err.code == 503 and primary_model != "gemini-3.8-flash":
                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=prompt,
                )
            else:
                raise

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise GeminiUnavailableError("Gemini returned an empty response.")
        return text

    except GeminiUnavailableError:
        raise
    except APIError as api_err:
        raise GeminiUnavailableError(
            f"Gemini API error (code {api_err.code})."
        ) from api_err
    except Exception as exc:
        raise GeminiUnavailableError(
            f"Gemini request failed ({type(exc).__name__})."
        ) from exc


def generate_json(prompt: str, model_name: str | None = None) -> Any:
    """Send a prompt expecting JSON and return the parsed Python object."""
    raw_text = generate_text(prompt, model_name=model_name)
    try:
        return _extract_json_block(raw_text)
    except (ValueError, TypeError) as exc:
        raise GeminiUnavailableError("Gemini response was not valid JSON.") from exc
