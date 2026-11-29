"""Building the letter: your facts, chosen to fit the posting.

The model says what the posting asks for and rates your facts. Everything else is
code: which facts are used, the first sentence, the greeting, the closing, the
signature and the subject. Your sentences are copied in word for word.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from . import checks, wording
from .llm.schemas import DynamicLetter, FactFit
from .settings import LetterSettings

#: A fact that names a theme of the title not yet covered counts for this much more.
_THEME_BONUS = 1.5
#: Share of the shorter fact's words that the other also uses, above which it is the same claim.
_RESTATES_AT = 0.5
_MAX_FACTS = 2

_TITLE_FILLER = frozenset(
    "vp svp evp avp vice president director senior sr jr junior head chief officer manager lead "
    "leader leadership global group associate assistant principal executive of and the for in at "
    "to a an with role position hiring gm remote hybrid onsite engineer developer analyst "
    "consultant specialist architect".split()
)
_FACT_STOP = frozenset(
    "i a an the and of in to by with it is for on at have has had that this as or my me behind "
    "across underneath".split()
)
_NOT_A_PERSON = frozenset(
    "hr team hiring recruiter recruitment talent careers jobs manager admin support the sir madam".split()
)


@dataclass(slots=True, frozen=True)
class Posting:
    """What the letter may know about the job."""

    title: str = ""
    company: str = ""
    contact_name: str = ""
    seen_on: str = ""
    #: The pasted text plus extracted fields: what the model's words are checked against.
    text: str = ""
    #: The extracted fields as shown to the model.
    fields: str = ""


@dataclass(slots=True)
class Letter:
    subject: str
    body: str
    #: Things to tell the user before they send. Never part of the email.
    notes: list[str] = field(default_factory=list)


def _terms(text: str) -> set[str]:
    """Lower-cased words with a plural "s" dropped, for comparing a fact with a title."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words}


def restates(fact: str, other: str) -> bool:
    """True if two facts make the same claim in different words."""
    mine = _terms(fact) - _FACT_STOP
    theirs = _terms(other) - _FACT_STOP
    if not mine or not theirs:
        return False
    return len(mine & theirs) / min(len(mine), len(theirs)) >= _RESTATES_AT


def title_themes(title: str) -> set[str]:
    """What a job is about, from its title: "Head of Data Platform" is {"data", "platform"}."""
    return {t for t in _terms(title) if len(t) >= 2 and not t.isdigit() and t not in _TITLE_FILLER}


def choose_picks(fits: list[FactFit], facts: list[str], title: str = "") -> list[int]:
    """The fact numbers to use, from the model's 0-3 rating of every fact.

    The rating is the model's judgement; choosing from it is not. The best rated
    goes first, ties going to the earlier fact (your list is in your own order of
    importance). The second is the best rated of the rest, except that a fact
    naming a theme of the title the first does not gets a bonus, and a fact that
    repeats the first is never used. If nothing reaches 2, the single best rated
    1 is used. Facts that do not exist are ignored.
    """
    best: dict[int, int] = {}
    for f in fits:
        if 1 <= f.fact <= len(facts) and f.fit > best.get(f.fact, 0):
            best[f.fact] = f.fit
    ranked = sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))
    pool = [(number, fit) for number, fit in ranked if fit >= 2]
    if not pool:
        return [ranked[0][0]] if ranked else []

    themes = title_themes(title)
    chosen: list[int] = []
    covered: set[str] = set()

    def value(candidate: tuple[int, int]) -> tuple[float, int]:
        number, fit = candidate
        new = themes & _terms(facts[number - 1]) - covered
        return fit + (_THEME_BONUS if chosen and new else 0.0), -number

    while pool and len(chosen) < _MAX_FACTS:
        number, _fit = max(pool, key=value)
        chosen.append(number)
        covered |= themes & _terms(facts[number - 1])
        pool = [c for c in pool if c[0] != number and not restates(facts[c[0] - 1], facts[number - 1])]
    return chosen


def _fill(template: str, **values: str) -> str:
    """Replace `{name}` placeholders; any other braces the user typed stay as they are."""
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template


def greeting_for(letter: LetterSettings, contact_name: str) -> str:
    words = re.findall(r"[^\W\d_][\w'’-]*", contact_name or "")
    while words and words[0].lower() in {"mr", "ms", "mrs", "mx", "dr"}:
        words = words[1:]
    if not words or len(words) > 4 or any(w.lower() in _NOT_A_PERSON for w in words):
        return letter.greeting
    first = words[0] if len(words[0]) > 1 else " ".join(words)
    if first.isupper() or first.islower():
        first = first.title()
    return _fill(letter.greeting_named, name=first)


def first_sentence(letter: LetterSettings, title: str, seen_on: str) -> str:
    """The opening line is code's: it claims a source only if you named one."""
    on_source = f" on {seen_on.strip()}" if seen_on.strip() else ""
    if not title.strip():
        return f"I came across your posting{on_source}."
    return _fill(letter.first_sentence, role=title.strip(), on_source=on_source)


# -- the subject a posting asks for -----------------------------------------------

_QUOTE = "\"'“‘"
_UNQUOTE = "\"'”’“‘"
_X_BOUNDED = rf"[{_QUOTE}]?(?P<x>[^{_UNQUOTE}\n.;|]{{2,60}}?)[{_UNQUOTE}]?"
_X_TO_END = rf"[{_QUOTE}]?(?P<x>[^{_UNQUOTE}\n.;|]{{2,60}})"
_SUBJECT_PATTERNS = (
    # "mention DATA-42 in the subject line"
    re.compile(
        r"(?:mention|include|put|write|use|add|quote|type|state|enter)\s+(?:the\s+)?"
        r"(?:words?\s+|text\s+|phrase\s+|code\s+|keyword\s+)?" + _X_BOUNDED +
        r"\s+(?:in|on|within|as)\s+(?:the\s+|your\s+)?(?:e-?mail\s+|mail\s+)?subject",
        re.I,
    ),
    # "the subject line should read Data Analyst"
    re.compile(
        r"subject(?:\s+line)?\s+(?:should|must|has\s+to|needs\s+to|to)\s+"
        r"(?:be|read|say|state|mention|include|contain)\s+" + _X_TO_END,
        re.I,
    ),
    # "send your profile with subject line: Data Analyst"
    re.compile(
        r"(?:with|under|using|having)\s+(?:the\s+)?(?:e-?mail\s+)?subject(?:\s+line)?\s*(?:as|:|-|–|—)\s*" + _X_TO_END,
        re.I,
    ),
    # "Email your CV to jobs@example.com. Subject: Data Analyst"
    re.compile(
        r"(?:send|share|email|mail|forward|apply|submit)\b[^\n]{0,120}?\bsubject(?:\s+line)?\s*[:\-–—]\s*" + _X_TO_END,
        re.I,
    ),
)
_NOT_A_LITERAL = re.compile(
    r"^(?:the\s+|your\s+|their\s+|a\s+)?(?:job\s+|current\s+|expected\s+|total\s+|notice\s+|relevant\s+)?"
    r"(?:title|position|role|post|name|designation|requirement|ctc|salary|notice|experience|location|"
    r"reference|ref(?:erence)?\s+(?:no|number|id)|job\s+(?:id|code|title))\b",
    re.I,
)


def required_subject(text: str) -> str | None:
    """The subject line a posting tells applicants to use, exactly as written, or None."""
    for pattern in _SUBJECT_PATTERNS:
        for match in pattern.finditer(text or ""):
            literal = match.group("x").strip(" \t:-–—,\"'“”‘’")
            if not literal or len(literal.split()) > 8:
                continue  # prose swallowed after the colon, not a subject
            if re.search(r"\b(?:and|or)\b|[,&]", literal, re.I) and not re.search(r"\d", literal):
                continue  # a list of things to mention, not one literal
            if _NOT_A_LITERAL.match(literal) and not re.search(r"\d", literal):
                continue
            return literal
    return None


def subject_for(letter: LetterSettings, posting: Posting, suggested: str) -> str:
    text = _fill(
        letter.subject, role=posting.title, company=posting.company, name=letter.your_name
    ) if letter.subject.strip() else suggested
    # An empty placeholder leaves a dangling separator behind.
    text = re.sub(r"\s*[-–—|:,]\s*(?=[-–—|:,]|$)", "", " ".join(text.split()))
    text = text.strip(" -–—|:,")
    return text or suggested.strip() or "Job application"


# -- details a posting asks applicants to send ------------------------------------

_ASK_VERB = (r"(?:share|mention|provide|send|include|attach|fill|specify|state|submit|reply|"
             r"quote|add|along\s+with|with\s+your|details\s+of)")
_DETAILS = (
    ("current salary", r"current\s+(?:ctc|salary|package|compensation)",
     ("current ctc", "current salary", "current package", "present salary")),
    ("expected salary", r"expected\s+(?:ctc|salary|package|compensation)|salary\s+expectations?",
     ("expected ctc", "expected salary", "expected package", "salary expectation")),
    ("notice period", r"notice\s+period|earliest\s+start\s+date|joining\s+(?:time|date)",
     ("notice", "immediate", "start", "join")),
    ("years of experience", r"(?:total|relevant|years\s+of)\s+experience", ("year",)),
    ("location or relocation", r"current\s+location|preferred\s+location|willing\s+to\s+relocate",
     ("location", "based in", "relocat", "available in")),
)


def asked_details(posting_text: str, letter_text: str) -> list[str]:
    """Details the posting asks for that the letter does not contain.

    They are private to you, so they are never made up: you are told, and add them.
    """
    lowered = letter_text.lower()
    return [
        label
        for label, pattern, covered_by in _DETAILS
        if re.search(rf"{_ASK_VERB}[^\n]{{0,120}}?(?:{pattern})", posting_text or "", re.I)
        and not any(word in lowered for word in covered_by)
    ]


# -- putting it together ----------------------------------------------------------

def _body(letter: LetterSettings, posting: Posting, opening: str, numbers: list[int]) -> str:
    proof = " ".join(letter.facts[n - 1] for n in numbers)
    if letter.note.strip():
        proof = f"{proof} {letter.note.strip()}".strip()
    parts = [
        greeting_for(letter, posting.contact_name), opening, proof,
        letter.closing, letter.signature, letter.postscript,
    ]
    return "\n\n".join(part.strip() for part in parts if part and part.strip())


def build(
    letter: LetterSettings,
    posting: Posting,
    ask_model: Callable[[list[str] | None], DynamicLetter],
) -> Letter:
    """Ask the model, check its words, ask once more if needed, then assemble.

    `ask_model(feedback)` returns the model's part of the letter.
    """
    facts = letter.facts

    def attempt(feedback: list[str] | None) -> tuple[DynamicLetter, str, list[tuple[int, str]]]:
        reply = ask_model(feedback)
        if reply.fits:
            asks = {f.fact: f.asks for f in reply.fits}
            picks = [(n, asks.get(n, "")) for n in choose_picks(reply.fits, facts, posting.title)]
        else:
            picks = [(p.fact, p.asks) for p in reply.picks]
        # The opening describes the posting. A sentence speaking as you, or repeating
        # a fact or your note, is removed without losing the rest.
        opening = checks.only_about_the_posting(reply.opening)
        for fact in facts:
            opening = checks.without_echo(opening, fact, run=6)
        opening = checks.without_echo(opening, letter.note)
        return reply, opening, picks

    def problems_in(opening: str, picks: list[tuple[int, str]]) -> list[checks.Problem]:
        return checks.check_dynamic(opening, picks, facts, letter.note, posting.text)

    reply, opening, picks = attempt(None)
    problems = problems_in(opening, picks)
    if problems:
        try:
            reply, opening, picks = attempt(checks.retry_feedback(problems))
        except Exception:  # keep the first attempt; what is wrong is dropped below
            pass
        problems = problems_in(opening, picks)

    opening, kept = checks.clean_dynamic(opening, picks, problems)
    notes = checks.notes_for(problems)
    numbers = [number for number, _asks in kept]
    if not numbers:
        numbers = [1]  # a letter with no evidence at all is worse than a general fact
        notes.append("No fact was picked for this posting, so your first one was used.")

    keep = letter.asks_sentences
    sentences = re.split(r"(?<=[.!?])\s+", opening.strip()) if opening.strip() else []
    asks = " ".join(sentences[:keep])
    if keep and not asks:
        asks = "I am applying for it."
    full_opening = " ".join(filter(None, [first_sentence(letter, posting.title, posting.seen_on), asks]))

    def words() -> int:
        pieces = [full_opening, letter.note, letter.closing, *(facts[n - 1] for n in numbers)]
        return sum(len(piece.split()) for piece in pieces)

    dropped = 0
    while len(numbers) > 1 and words() > letter.max_words:
        numbers.pop()
        dropped += 1
    if dropped:
        notes.append(f"Used one fact to stay within {letter.max_words} words.")

    body = _body(letter, posting, full_opening, numbers)
    subject = required_subject(posting.text)
    if subject:
        notes.append("The subject is the one the posting asks for.")
    else:
        subject = subject_for(letter, posting, reply.subject)

    known = "\n".join([posting.text, *facts, letter.signature, letter.your_name, letter.postscript])
    notes += wording.review(subject, body, known)
    missing = asked_details(posting.text, body)
    if missing:
        notes.append("The posting asks you to send: " + ", ".join(missing) + ".")
    return Letter(subject, body, notes)
