"""Stable identity for a posting, so the same job pasted twice is one entry.

A hash of who is hiring, the title and the location, after normalising case,
punctuation, legal suffixes and common city spellings.
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import urlparse

from . import locations
from .constants import LEGAL_SUFFIXES

_PUNCT = re.compile(r"[^\w\s]+")
_WS = re.compile(r"\s+")

#: Public mail domains identify a person, not an employer.
_FREE_MAIL = frozenset(
    {
        "gmail", "googlemail", "yahoo", "ymail", "rediffmail", "outlook", "hotmail",
        "live", "msn", "icloud", "me", "aol", "protonmail", "proton", "zoho",
        "mail", "gmx", "yandex", "qq", "163", "126",
    }
)


def _base(text: str | None) -> str:
    if not text:
        return ""
    return _WS.sub(" ", _PUNCT.sub(" ", text.lower())).strip()


def normalize_company(name: str | None) -> str:
    """`Meridian Technology Pvt. Ltd.` -> `meridian`.

    Tokens are joined with nothing between them, so `North Wind` and `NorthWind`
    agree: internal spacing is the first thing a model renders differently
    between two runs on identical text.
    """
    cleaned = _base(name).replace(" and ", " ")
    tokens = [token for token in cleaned.split() if token not in LEGAL_SUFFIXES]
    # A company whose whole name is suffix-like keeps it.
    return "".join(tokens) if tokens else _base(name).replace(" ", "")


def employer_key(company: str | None, apply_url: str | None = None, contact_email: str | None = None) -> str:
    """Who is hiring, preferring identity that is written in the posting.

    A pasted recruiter post often names no company, and a model asked for one
    derives it from the address, differently on each run. So: the link if there
    is one, then the address, and only then the model's wording.
    """
    if apply_url:
        parts = urlparse(apply_url)
        if parts.netloc and parts.path.strip("/"):
            return f"url:{parts.netloc.lower()}{parts.path.rstrip('/').lower()}"
    if contact_email and "@" in contact_email:
        local, _, domain = contact_email.strip().lower().rpartition("@")
        first = domain.split(".")[0]
        if first not in _FREE_MAIL:
            return f"dom:{domain}"
        # One recruiter's personal address can carry several employers' roles.
        local = local.split("+", 1)[0].replace(".", "")
        return f"mail:{local}@{domain}|{normalize_company(company)}"
    return normalize_company(company)


def compute(
    company: str | None,
    title: str | None,
    location: str | None,
    apply_url: str | None = None,
    contact_email: str | None = None,
    text: str = "",
) -> str:
    """Fingerprint a posting: who is hiring, for what, where.

    When the employer or the title is unknown, those three cannot tell two jobs
    apart, so the posting's own words are included.
    """
    places = "|".join(sorted(set(locations.tokens(location or ""))))
    employer = employer_key(company, apply_url, contact_email)
    material = f"{employer}\x1f{_base(title)}\x1f{places}"
    if not employer or not _base(title):
        material += f"\x1f{_base(text)}"
    return hashlib.sha1(material.encode("utf-8")).hexdigest()
