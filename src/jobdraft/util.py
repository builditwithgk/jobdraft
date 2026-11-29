"""Small helpers shared across modules. Nothing domain-specific lives here."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def utcnow() -> datetime:
    return datetime.now(UTC)


def utcnow_iso() -> str:
    return utcnow().isoformat(timespec="seconds")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def from_json(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def truncate(text: str, limit: int) -> str:
    """Cut to `limit` characters on a word boundary, marking the cut."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    if space > limit * 0.8:
        cut = cut[:space]
    return cut + "\n[...truncated]"


def collapse_whitespace(text: str) -> str:
    return " ".join(text.split())


def find_email(text: str) -> str | None:
    """The first email-looking address in free text, or None.

    A cheap, deterministic net under LLM extraction: catches an address
    sitting in plain text — a "Mail To-" line, a signature — even when the
    surrounding text is too short to be worth an LLM call, or when
    extraction ran but missed it anyway.
    """
    match = _EMAIL_RE.search(text)
    return match.group(0).rstrip(".,;:") if match else None
