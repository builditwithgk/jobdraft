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

#: Raise this when the notice changes in a way people must read again.
NOTICE_VERSION: Final[str] = "1"
NOTICE_POINTS: Final[tuple[str, ...]] = (
    "You use your own accounts and keys with OpenAI, DeepSeek, Google, Modal or any other service, "
    "under their terms. jobdraft is not affiliated with, endorsed by or sponsored by any of them.",
    "You pay your provider directly for what you use. jobdraft cannot limit your spending: "
    "add only a little credit and set a budget with your provider.",
    "Your resume, the job text and your facts are sent to the AI provider you choose. Check its data "
    "policy, and make sure you are allowed to share that information under the rules that apply to you "
    "(your employer, the job site, privacy law).",
    "A Gmail app password gives full access to your mailbox. Keep every key and password private, and "
    "remove them if in doubt.",
    "The AI can make mistakes, including wrong or invented details. You are responsible for reading and "
    "correcting every letter, and for everything you send and every application you make.",
    "jobdraft is provided as it is, under the MIT licence, without warranty. It is not career, legal or "
    "financial advice.",
)
GUIDE_URL: Final[str] = "https://github.com/builditwithgk/jobdraft/blob/main/docs/SETUP-KEYS.md"

MIN_POSTING_CHARS: Final[int] = 40
MAX_POSTING_CHARS: Final[int] = 12_000
MAX_IMAGE_BYTES: Final[int] = 8 * 1024 * 1024
MAX_RESUME_BYTES: Final[int] = 5 * 1024 * 1024
MIN_FACTS: Final[int] = 3
