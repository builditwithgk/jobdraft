"""Pydantic schemas for every LLM response.

Model output is data, never control flow. Anything that fails validation is
rejected outright — the job is flagged `needs_review` instead of being retried
blindly against a prompt the model has already misunderstood once.
"""

from __future__ import annotations

from typing import Any, Literal, get_origin

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

WorkMode = Literal["onsite", "hybrid", "remote", "unknown"]

#: `ExtractedJob` list-field caps, kept in sync with each field's own
#: `max_length=` below. Module-level, not a class attribute — Pydantic's
#: metaclass wraps an underscore-prefixed class attribute as a private
#: instance attribute, not a plain dict reachable from `cls` in a validator.
_SKILL_LIST_LIMITS = {"must_have_skills": 25, "nice_to_have_skills": 25, "missing_fields": 20}


class Strict(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def _null_lists_are_empty(cls, data: Any) -> Any:
        """Treat an explicit `null` for a list field as "none of these".

        Asked for a resume's locations when the resume names none, a model
        answers `null` — which is correct, and which strict validation would
        otherwise reject, throwing away an entire good response over an absent
        field. Applied to every schema here so the next list field cannot
        reintroduce the same failure.
        """
        if not isinstance(data, dict):
            return data
        blanked = {
            name
            for name, field in cls.model_fields.items()
            if data.get(name, "") is None and get_origin(field.annotation) is list
        }
        return {**data, **dict.fromkeys(blanked, [])} if blanked else data


class ExtractedJob(Strict):
    """Structured fields lifted out of untrusted posting text."""

    title: str | None = None
    company: str | None = None
    location: str | None = None
    work_mode: WorkMode = "unknown"
    experience_min: float | None = Field(default=None, ge=0, le=60)
    experience_max: float | None = Field(default=None, ge=0, le=60)
    must_have_skills: list[str] = Field(default_factory=list, max_length=25)
    nice_to_have_skills: list[str] = Field(default_factory=list, max_length=25)
    seniority: str | None = None
    employment_type: str | None = None
    contact_email: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    apply_url: str | None = None
    summary: str = ""
    confidence: float = Field(default=0.5, ge=0, le=1)
    missing_fields: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("work_mode", mode="before")
    @classmethod
    def _null_work_mode_is_unknown(cls, v: object) -> object:
        """A model answering `null` for "not stated" is right; only the word differs."""
        return "unknown" if v in (None, "", "not stated") else v

    @field_validator("must_have_skills", "nice_to_have_skills", "missing_fields", mode="before")
    @classmethod
    def _null_list_is_empty(cls, v: object, info: ValidationInfo) -> object:
        """`null` becomes an empty list, same as before. A list longer than the
        cap is truncated rather than rejected outright: a dense enterprise JD
        genuinely listing 28 requirements is not the model misreading the
        schema, and scoring only ever looks at the first 25 anyway — failing
        the whole extraction over the last 3 threw away title, company and
        contact info along with them."""
        if v is None:
            return []
        if isinstance(v, list):
            return v[: _SKILL_LIST_LIMITS[info.field_name]]
        return v

    @field_validator("contact_email")
    @classmethod
    def _plausible_email(cls, v: str | None) -> str | None:
        if not v:
            return None
        return v if "@" in v and "." in v.split("@")[-1] and " " not in v else None

    @field_validator("apply_url")
    @classmethod
    def _http_only(cls, v: str | None) -> str | None:
        return v if v and v.startswith(("http://", "https://")) else None

    def skills(self) -> dict[str, list[str]]:
        return {"must_have": self.must_have_skills, "nice_to_have": self.nice_to_have_skills}


class Dimension(Strict):
    """One rubric dimension. `score` is null when the posting does not say."""

    score: int | None = Field(default=None, ge=0, le=100)
    matched: list[str] = Field(default_factory=list, max_length=20)
    missing: list[str] = Field(default_factory=list, max_length=20)
    evidence: str = ""

    @field_validator("matched", "missing", mode="before")
    @classmethod
    def _null_list_is_empty(cls, v: object) -> object:
        return [] if v is None else v

    @field_validator("evidence", mode="before")
    @classmethod
    def _null_evidence_is_blank(cls, v: object) -> object:
        # Models correctly answer `null` for a dimension they could not assess;
        # rejecting that would throw away an otherwise-valid score card.
        return "" if v is None else v


class ScoreCard(Strict):
    """Per-dimension judgement only. No total: Python computes that."""

    role_alignment: Dimension = Field(default_factory=Dimension)
    must_have_skills: Dimension = Field(default_factory=Dimension)
    nice_to_have_skills: Dimension = Field(default_factory=Dimension)
    experience_fit: Dimension = Field(default_factory=Dimension)
    location_fit: Dimension = Field(default_factory=Dimension)
    seniority_fit: Dimension = Field(default_factory=Dimension)
    red_flags: list[str] = Field(default_factory=list, max_length=10)
    one_line_verdict: str = ""

    @model_validator(mode="before")
    @classmethod
    def _null_dimension_is_unassessed(cls, data: object) -> object:
        """`"nice_to_have_skills": null` means "could not assess", not "invalid".

        Asked to return null for a dimension it cannot judge, a model will
        sometimes null the whole object rather than just the score. Both mean
        the same thing, so accept both.
        """
        if not isinstance(data, dict):
            return data
        from ..constants import DIMENSIONS

        return {
            key: ({} if key in DIMENSIONS and value is None else value)
            for key, value in data.items()
        }

    def dimension_scores(self) -> dict[str, float | None]:
        from ..constants import DIMENSIONS

        return {name: getattr(self, name).score for name in DIMENSIONS}


class ResumeProfile(Strict):
    """A resume reduced to the evidence the scorer is allowed to reason from."""

    name: str | None = None
    headline: str | None = None
    years_experience: float | None = Field(default=None, ge=0, le=60)
    current_title: str | None = None
    skills: list[str] = Field(default_factory=list, max_length=60)
    domains: list[str] = Field(default_factory=list, max_length=20)
    highlights: list[str] = Field(default_factory=list, max_length=15)
    education: list[str] = Field(default_factory=list, max_length=10)
    locations: list[str] = Field(default_factory=list, max_length=10)
    seniority: str | None = None


class Pick(Strict):
    """One approved fact chosen for this posting, and what the posting asks for that it answers.

    `asks` is a short phrase from the posting, not a sentence: the model never writes the
    sentence that joins it to the fact, so it has no way to restate the fact there."""

    fact: int = Field(ge=1)
    asks: str = ""


class FactFit(Strict):
    """How well one approved fact answers this posting: 0 unrelated .. 3 answers a main ask."""

    fact: int = Field(ge=1)
    fit: int = Field(ge=0, le=3)
    asks: str = ""


class DynamicLetter(Strict):
    """The job-specific parts of a letter, and nothing else.

    The candidate's own facts are never written by the model: it names the ones
    that fit by number (`picks[].fact`) and `letter.assemble` copies
    their text in verbatim. What the model does write is the opening, and for
    each fact the phrase from the posting that it answers; code joins the two.
    """

    subject: str = ""
    opening: str = ""
    #: A rating for every fact; code turns the best two into `picks` (see letter.choose_picks).
    fits: list[FactFit] = Field(default_factory=list, max_length=60)
    #: What is used. Filled in from `fits`; also accepted directly, for a model that gives only picks.
    picks: list[Pick] = Field(default_factory=list)

    @field_validator("picks", mode="after")
    @classmethod
    def _at_most_two(cls, v: list[Pick]) -> list[Pick]:
        # A third fact is padding, not a reason to reject an otherwise good letter. Two facts
        # back to back is as much evidence as a short letter can carry.
        return v[:2]


class TranscribedImage(Strict):
    """Vision pass over a pasted screenshot: text only, no interpretation."""

    text: str = ""
    is_job_posting: bool = True


class FactSuggestions(Strict):
    """Sentences proposed from the resume. Nothing is used until the user approves it."""

    facts: list[str] = Field(default_factory=list, max_length=20)
