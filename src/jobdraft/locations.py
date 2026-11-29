"""Location matching.

Where you are willing to work is a fact about you, not something a posting can
reveal, so the location score comes from your lists and not from the model.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

#: Spellings that mean the same place. Add your own in Settings.
ALIASES: dict[str, str] = {
    "bengaluru": "bangalore",
    "bombay": "mumbai",
    "gurugram": "gurgaon",
    "calcutta": "kolkata",
    "madras": "chennai",
    "nyc": "new york",
    "sf": "san francisco",
    "usa": "united states",
    "us": "united states",
    "u s": "united states",
    "uk": "united kingdom",
    "uae": "united arab emirates",
    "wfh": "remote",
    "work from home": "remote",
    "anywhere": "remote",
}

PREFERRED_SCORE = 100
ACCEPTABLE_SCORE = 55
UNLISTED_SCORE = 25
EXCLUDED_SCORE = 0

_PUNCT = re.compile(r"[^\w\s&]+")


def normalize(text: str, aliases: Mapping[str, str] | None = None) -> str:
    """Lowercase, drop punctuation, apply the spelling map to the phrase and to each word."""
    table = {**ALIASES, **{_clean(k): _clean(v) for k, v in (aliases or {}).items()}}
    cleaned = _clean(text)
    if cleaned in table:
        return table[cleaned]
    return " ".join(table.get(word, word) for word in cleaned.split())


def _clean(text: str) -> str:
    return " ".join(_PUNCT.sub(" ", (text or "").lower()).split())


def tokens(text: str, aliases: Mapping[str, str] | None = None) -> list[str]:
    """Split a location string into individually normalised places."""
    parts = re.split(r"[,/;|()]| and | or |\+", (text or "").lower())
    return [norm for norm in (normalize(part, aliases) for part in parts) if norm]


def matches_any(location: str, wanted: list[str], aliases: Mapping[str, str] | None = None) -> bool:
    """True if `location` names any wanted place, matched on whole words only
    (so "India" does not match "Indiana")."""
    haystack = f" {' '.join(tokens(location, aliases))} "
    targets = (normalize(want, aliases) for want in wanted)
    return any(f" {target} " in haystack for target in targets if target)


def fit(
    location: str | None,
    preferred: list[str],
    acceptable: list[str],
    excluded: list[str],
    aliases: Mapping[str, str] | None = None,
) -> tuple[int | None, str]:
    """The location score from your lists, with the reason.

    A score of None means the posting states no location, which is an unknown
    dimension and not a bad one. Lists are checked preferred, excluded, then
    acceptable, so an explicit preference beats a broad exclusion.
    """
    if not location or not location.strip():
        return None, "The posting does not state a location."
    if matches_any(location, preferred, aliases):
        return PREFERRED_SCORE, f"{location} is one of your preferred locations."
    if matches_any(location, excluded, aliases):
        return EXCLUDED_SCORE, f"{location} is a place you excluded."
    if matches_any(location, acceptable, aliases):
        return ACCEPTABLE_SCORE, f"{location} is acceptable to you, but not preferred."
    return UNLISTED_SCORE, f"{location} is not in any of your location lists."
