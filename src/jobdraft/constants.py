"""Shared vocabulary. Anything that appears in more than one module lives here."""

from __future__ import annotations

from typing import Final

#: Scoring dimensions, in the order they are shown.
#:
#: `role_alignment` leads because it answers the question the others assume: is
#: this even the same kind of job? Without it a posting for a different function
#: can score high because the skills, years, city and seniority all happen to match.
DIMENSIONS: Final[tuple[str, ...]] = (
    "role_alignment",
    "must_have_skills",
    "nice_to_have_skills",
    "experience_fit",
    "location_fit",
    "seniority_fit",
)

DIMENSION_LABELS: Final[dict[str, str]] = {
    "role_alignment": "Same kind of role",
    "must_have_skills": "Required skills",
    "nice_to_have_skills": "Preferred skills",
    "experience_fit": "Years of experience",
    "location_fit": "Location",
    "seniority_fit": "Seniority",
}

DEFAULT_WEIGHTS: Final[dict[str, float]] = {
    "role_alignment": 0.20,
    "must_have_skills": 0.30,
    "nice_to_have_skills": 0.10,
    "experience_fit": 0.15,
    "location_fit": 0.15,
    "seniority_fit": 0.10,
}

#: Below this score the letter is still available, with a notice.
LOW_SCORE: Final[int] = 75

JOB_STATUSES: Final[tuple[str, ...]] = (
    "new", "scored", "needs_review", "drafted", "applied", "dismissed",
)

#: Company-name legal suffixes stripped before fingerprinting.
LEGAL_SUFFIXES: Final[tuple[str, ...]] = (
    "pvt", "private", "ltd", "limited", "llp", "llc", "inc", "incorporated",
    "corp", "corporation", "co", "company", "gmbh", "plc", "technologies",
    "technology", "solutions", "services", "labs",
)

MIN_POSTING_CHARS: Final[int] = 40
MAX_POSTING_CHARS: Final[int] = 12_000
MAX_IMAGE_BYTES: Final[int] = 8 * 1024 * 1024
MAX_RESUME_BYTES: Final[int] = 5 * 1024 * 1024
MIN_FACTS: Final[int] = 3
