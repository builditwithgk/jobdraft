"""What a generated email must not contain, checked rather than requested.

The draft prompt already names the phrases to avoid. A prompt is a request: it
works most of the time, and the times it does not are invisible unless something
looks. This looks, on every draft, and reports what it found.

It **warns, it does not block**. A draft with one soft word in it is still worth
having; a job you cannot apply to because a filter disliked an adjective is not.
Every draft is reviewed by a human before it is sent, so the right place for this
is on the review screen.
"""

from __future__ import annotations

import re

#: Words and phrases that push mail towards a spam folder, or read as a mass
#: mailing to the person opening it. Recruiters see hundreds of these a week and
#: filter on exactly this vocabulary.
SPAM_MARKERS: tuple[str, ...] = (
    "act now",
    "apply now",
    "amazing opportunity",
    "as seen on",
    "best price",
    "call now",
    "click here",
    "congratulations",
    "dear sir/madam",
    "dear sir or madam",
    "don't delete",
    "exclusive deal",
    "for free",
    "free consultation",
    "guarantee",
    "guaranteed",
    "hurry",
    "limited time",
    "limited offer",
    "no obligation",
    "once in a lifetime",
    "one time offer",
    "risk free",
    "risk-free",
    "special promotion",
    "this is not spam",
    "urgent",
    "why pay more",
    "winner",
    "you have been selected",
    "100% satisfied",
    "$$$",
)

#: Filler that is not spam but reads as a form letter. The same list the draft
#: prompt forbids; kept here so the request and the check cannot drift apart.
FILLER_PHRASES: tuple[str, ...] = (
    "i am writing to express my interest",
    "i hope this email finds you well",
    "i am excited about the opportunity",
    "i believe i would be a great fit",
    "thank you for considering my application",
    "i look forward to hearing from you",
    "proven track record",
    "passionate about",
    "results-driven",
    "dynamic environment",
    "leverage my expertise",
    "aligns with",
    "align with",
    "to whom it may concern",
)

_SHOUTED = re.compile(r"\b[A-Z]{4,}\b")

#: Common acronyms that are fine in capitals. Anything the posting or your own
#: facts already write in capitals is allowed as well (see `known_text`).
_ALLOWED_CAPS = frozenset(
    {
        "AWS", "GCP", "SAAS", "SLAS", "KPIS", "HTML", "HTTP", "JSON", "REST", "SOAP",
        "MBA", "APIS", "LLMS", "DEVOPS", "NOSQL", "LINUX", "SCRUM", "SAFE",
    }
)


def review(subject: str, body: str, known_text: str = "") -> list[str]:
    """Warnings about wording in one draft, or an empty list.

    Checked case-insensitively against the subject and body together, because a
    spam filter reads both and a recruiter reads the subject first.
    """
    haystack = f"{subject}\n{body}"
    lowered = haystack.lower()
    warnings: list[str] = []

    spam = sorted({marker for marker in SPAM_MARKERS if marker in lowered})
    if spam:
        warnings.append("Reads as spam: " + ", ".join(f"“{s}”" for s in spam))

    filler = sorted({phrase for phrase in FILLER_PHRASES if phrase in lowered})
    if filler:
        warnings.append("Form-letter phrasing: " + ", ".join(f"“{f}”" for f in filler))

    if haystack.count("!") > 1:
        warnings.append("More than one exclamation mark.")

    known = set(_SHOUTED.findall(known_text))
    shouted = sorted(
        {
            word
            for word in _SHOUTED.findall(haystack)
            if word not in _ALLOWED_CAPS and word not in known
        }
    )
    if shouted:
        warnings.append("Shouted words: " + ", ".join(shouted))

    if subject.strip().lower().startswith(("re:", "fwd:")):
        warnings.append("Subject fakes a reply — a recruiter will notice.")

    return warnings
