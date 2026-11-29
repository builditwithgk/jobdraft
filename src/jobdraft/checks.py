"""Checks on the model's part of a letter.

Your facts are copied into the letter word for word, so what the model writes —
the sentence about the posting and the choice of facts — is where a letter can go
wrong. These checks are plain text comparison, so they do not depend on which
model wrote the text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: Words in a row that two parts of one letter may share before it reads as
#: repeating itself. Six is longer than any shared noun phrase ("client
#: engineering organisations") and shorter than a restated outcome.
REPEAT_RUN = 6

_WORD = re.compile(r"[a-z0-9]+")
#: Multi-digit numbers and percentages; a lone "8" or "3" is too common to mean anything.
_FIGURE = re.compile(r"\d[\d,.]*\d%?|\d%")
#: Acronyms and letter-digit names (RAG, J2EE, S3): the terms a model most
#: often imports from the resume into a description of the job.
_TERM = re.compile(r"\b(?:[A-Z]{2,}[A-Za-z0-9+#]*|[A-Za-z]+\d[A-Za-z0-9]*)\b")


@dataclass(frozen=True, slots=True)
class Problem:
    index: int  # 0 is the opening, then each picked fact from 1
    what: str  # a clause: 'repeats "…", which the letter already says'
    label: str  # "The opening", "Pick 1", "Ask 2"


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _figures(text: str) -> set[str]:
    return {m.group(0).rstrip(".,") for m in _FIGURE.finditer(text)}


def _shared_run(words: list[str], other: list[str], n: int = REPEAT_RUN) -> str | None:
    seen = {tuple(other[i : i + n]) for i in range(len(other) - n + 1)}
    for i in range(len(words) - n + 1):
        gram = tuple(words[i : i + n])
        if gram in seen:
            return " ".join(gram)
    return None


def _in_text(term: str, text: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", text, re.I) is not None


def retry_feedback(problems: list[Problem]) -> list[str]:
    """The faults, worded for the model's second attempt."""
    return [f"{p.label} {p.what}. Write it again without that, or return an empty string." for p in problems]


def notes_for(problems: list[Problem]) -> list[str]:
    """For the draft's note, so text that was dropped is never silent."""
    grouped: dict[tuple[int, str], list[str]] = {}
    for p in problems:
        grouped.setdefault((p.index, p.label), []).append(p.what)

    def lead(label: str) -> str:
        if label.startswith("Ask"):
            return f"Left out {label.lower()} and the fact it went with"
        return f"Left out {label.lower()}"

    return [lead(label) + f": it {' and '.join(whats)}." for (_, label), whats in sorted(grouped.items())]


# -- the opening, and what the posting asks for beside each fact --------------

#: Words too common to show that a phrase really comes from the posting.
_COMMON = frozenset(
    "with that this from your have their they will into across over such also than them been "
    "more most able each both other about which where what when while these those should would "
    "could within using ensure strong build lead drive work team".split()
)
#: Share of a phrase's content words that must appear in the posting for it to count as quoted from it.
_MIN_QUOTED = 0.6
#: "Acme Corp is seeking a Director ..." — the reader already knows who is hiring for what.
_RESTATES_ROLE = re.compile(
    r"^\s*[\w&.,'’()\- ]{1,60}?\s(?:is|are)\s+(?:currently\s+)?(?:seeking|hiring|looking\s+for|recruiting)\b",
    re.I,
)
#: The email's own first sentence is "I came across your posting ..."; the model must not say it again.
_REPEATS_LEAD = re.compile(r"^\s*I\s+(?:came\s+across|saw|noticed|found|spotted|read)\b", re.I)
#: The prompt asks for at most 45; a few more is tolerated before a retry is spent on it.
_OPENING_MAX_WORDS = 60
_NOWHERE = "which is in neither the posting nor the facts picked"


def _norm_figure(figure: str) -> str:
    return figure.rstrip("%.,")


def _not_in_posting(phrase: str, job_text: str) -> list[str]:
    """Content words of `phrase` that the posting never uses (matched on a 5-letter stem,
    so "managing" finds "management")."""
    stems = {w[:5] for w in re.findall(r"[a-z]{4,}", job_text.lower())}
    words = [w for w in re.findall(r"[a-z]{4,}", phrase.lower()) if w not in _COMMON]
    return [w for w in words if w[:5] not in stems]


def check_dynamic(
    opening: str,
    picks: list[tuple[int, str]],
    facts: list[str],
    note: str,
    job_text: str,
) -> list[Problem]:
    """What is wrong with the model's part of a dynamic letter, if anything.

    The facts arrive unchanged, so the model's own words are where a letter can go
    wrong: repeating a fact, bringing in a figure, tool or acronym that is in neither
    the posting nor a fact it picked, or giving as "what the posting asks for"
    something the posting never says. `picks` is (fact number, asks phrase) in the
    order the model gave them; indexes count the opening as 0 and the first ask as 1.
    """
    problems: list[Problem] = []
    chosen: list[tuple[int, int, str]] = []  # (position, fact number, asks)
    taken: set[int] = set()
    for position, (number, asks) in enumerate(picks, start=1):
        if not 1 <= number <= len(facts):
            problems.append(Problem(position, f"names fact {number}, which does not exist", f"Pick {position}"))
        elif number in taken:
            problems.append(Problem(position, f"picks fact {number} a second time", f"Pick {position}"))
        else:
            taken.add(number)
            chosen.append((position, number, asks))

    chosen_facts = [facts[number - 1] for _, number, _ in chosen]
    allowed = " ".join([job_text, *chosen_facts])
    allowed_figures = {_norm_figure(f) for f in _figures(allowed)}

    if _RESTATES_ROLE.match(opening):
        problems.append(
            Problem(0, "begins by saying the company is hiring, which the reader knows; "
                           "start with what the posting asks for", "The opening")
        )
    if _REPEATS_LEAD.match(opening):
        problems.append(
            Problem(0, "begins by saying where the posting was seen, which the email's first "
                           "sentence already says", "The opening")
        )
    if len(opening.split()) > _OPENING_MAX_WORDS:
        problems.append(
            Problem(0, f"is {len(opening.split())} words; keep it to one or two short sentences",
                        "The opening")
        )

    pieces = [(0, "The opening", opening)] + [(pos, f"Ask {pos}", asks) for pos, _, asks in chosen]
    for i, (index, label, text) in enumerate(pieces):
        text = text.strip()
        if not text:
            continue
        words = _words(text)
        # An opening is printed, so it must not repeat a fact, the note, or an earlier piece. An
        # `asks` phrase is never printed: it quotes the posting, as the opening does, so sharing
        # words with the opening is expected. It is only checked against the facts, to catch
        # a model that wrote the fact's wording where the posting's belongs.
        earlier = [t for _, _, t in pieces[:i]]
        compared = chosen_facts if label.startswith("Ask") else (*chosen_facts, *earlier, note)
        for other in compared:
            run = _shared_run(words, _words(other))
            if run:
                problems.append(Problem(index, f'repeats "{run}", which the letter already says', label))
                break
        stray = sorted(f for f in _figures(text) if _norm_figure(f) not in allowed_figures)
        if stray:
            problems.append(Problem(index, f"states {', '.join(stray)}, {_NOWHERE}", label))
        unsupported = sorted({t for t in _TERM.findall(text) if not _in_text(t, allowed)})
        if unsupported:
            problems.append(Problem(index, f"names {', '.join(unsupported)}, {_NOWHERE}", label))
        if label.startswith("Ask"):
            content = [w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in _COMMON]
            absent = _not_in_posting(text, job_text)
            if content and 1 - len(absent) / len(content) < _MIN_QUOTED:
                problems.append(
                    Problem(index, f"is not what the posting says ({', '.join(absent[:4])} are not in it)", label)
                )
    return problems


def clean_dynamic(
    opening: str, picks: list[tuple[int, str]], problems: list[Problem]
) -> tuple[str, list[tuple[int, str]]]:
    """Drop what is still wrong: a flawed opening is emptied; a bad pick, or a pick
    whose "asks" is flawed, is removed with its fact.

    A fact whose link to the posting cannot be trusted goes too: that link is what
    makes the fact about THIS posting, and a fact left standing without one is
    exactly the unrelated content a dynamic letter exists to avoid. A missing
    opening is replaced in code.
    """
    bad_labels = {p.label for p in problems}
    if "The opening" in bad_labels:
        opening = ""
    kept = [
        pick
        for position, pick in enumerate(picks, start=1)
        if f"Pick {position}" not in bad_labels and f"Ask {position}" not in bad_labels
    ]
    return opening, kept


_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def without_echo(text: str, other: str, run: int = 4) -> str:
    """`text` minus any sentence that repeats `other` (the candidate's note, or one of their facts).

    The model sometimes writes the note into its opening as well as into the note
    sentence, or restates a fact there. Throwing the whole opening away for that would
    lose the part that is about the posting, so only the echoing sentence goes. `run` is
    how many words in a row count as an echo.
    """
    if not other.strip():
        return text
    theirs = _words(other)
    kept = [s for s in _SENTENCE_END.split(text.strip()) if not _shared_run(_words(s), theirs, run)]
    return " ".join(kept)


_FIRST_PERSON = re.compile(r"^\s*(?:I|I'm|I’m|I've|I’ve|My|We|Our)\b")


def only_about_the_posting(text: str) -> str:
    """`text` minus any sentence that speaks as the candidate.

    An opening says what the posting asks for. What the candidate has done is the facts that
    follow it, and what they offer is their note, so a sentence beginning "I have led…" in
    the opening is a restated fact, in the model's words rather than yours. It goes; the
    sentences about the posting stay.
    """
    return " ".join(s for s in _SENTENCE_END.split(text.strip()) if s and not _FIRST_PERSON.match(s))
