# backend/utils/helpers.py
# PURPOSE: Small reusable helper functions used across templates and services.

from datetime import datetime
import re


def contains_devanagari(text: str | None) -> bool:
    """Return True if text contains Hindi/Devanagari Unicode characters."""
    if not text:
        return False
    return bool(re.search(r"[\u0900-\u097F]", text))


def detect_language(title: str | None, description: str | None = "", preferred: str | None = None) -> str:
    """Detect Hindi vs English from text unless explicitly specified."""
    if preferred and preferred in ("English", "Hindi"):
        return preferred
    if contains_devanagari(f"{title or ''} {description or ''}"):
        return "Hindi"
    return "English"


def clean_text(text: str | None) -> str:
    """Trim surrounding whitespace and normalize line spacing."""
    if not text:
        return ""
    return " ".join(text.strip().split())


def truncate_text(text: str | None, max_length: int = 90) -> str:
    """Shorten long text cleanly for table summaries."""
    if not text:
        return ""
    text = text.strip()
    if len(text) <= max_length:
        return text
    return text[: max_length - 3].rstrip() + "..."


def format_complaint_code(complaint_id: int) -> str:
    """Format integer complaint ID as a readable code like GRV-0001."""
    return f"GRV-{int(complaint_id):04d}"


def format_date(date_str: str | None) -> str:
    """Convert SQLite UTC/ISO timestamp into a friendly readable date."""
    if not date_str:
        return "N/A"
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(date_str[:19], fmt)
            return dt.strftime("%d %b %Y, %I:%M %p")
        except ValueError:
            continue
    return date_str
