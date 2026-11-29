"""The model tasks, each validated against a schema.

A reply that fails is asked for once more, with the reason. A second unusable
reply raises `SchemaError`: no retry loop against a prompt the model has misread
twice. A server that cannot be reached raises its own `LLMError`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from pydantic import ValidationError

from . import prompts
from .client import ImagePart, LLMClient, LLMError, LLMResult, extract_json
from .schemas import (
    DynamicLetter,
    ExtractedJob,
    FactSuggestions,
    ResumeProfile,
    ScoreCard,
    Strict,
    TranscribedImage,
)

T = TypeVar("T", bound=Strict)

#: Called after every attempt with (kind, result or None, error or None).
CallSink = Callable[[str, LLMResult | None, str | None], None]


class SchemaError(RuntimeError):
    """No usable reply after two attempts."""


class LLMTasks:
    """Every model call the application makes, and nothing else."""

    def __init__(self, client: LLMClient, sink: CallSink | None = None):
        self.client = client
        self.sink = sink or (lambda *_args: None)

    def extract(self, description: str) -> ExtractedJob:
        return self._run("extract", prompts.EXTRACT_SYSTEM, prompts.extract_user(description), ExtractedJob)

    def score(self, job_fields: str, resume_profile: str, target_role: str) -> ScoreCard:
        return self._run(
            "score", prompts.SCORE_SYSTEM,
            prompts.score_user(job_fields, resume_profile, target_role), ScoreCard,
        )

    def letter(
        self, job_fields: str, resume_profile: str, facts: list[str], tone: str,
        asks_sentences: int, feedback: list[str] | None = None,
    ) -> DynamicLetter:
        return self._run(
            "letter", prompts.letter_system(tone, facts, asks_sentences),
            prompts.letter_user(job_fields, resume_profile, feedback), DynamicLetter,
        )

    def transcribe(self, media_type: str, data_b64: str) -> TranscribedImage:
        return self._run(
            "screenshot", prompts.VISION_SYSTEM, prompts.VISION_USER, TranscribedImage,
            images=[ImagePart(media_type, data_b64)],
        )

    def resume_profile(self, resume_text: str) -> ResumeProfile:
        return self._run("resume", prompts.RESUME_SYSTEM, prompts.resume_user(resume_text), ResumeProfile)

    def suggest_facts(self, resume_text: str) -> FactSuggestions:
        return self._run("facts", prompts.FACTS_SYSTEM, prompts.facts_user(resume_text), FactSuggestions)

    def _run(
        self, kind: str, system: str, user: str, model: type[T], images: list[ImagePart] | None = None,
    ) -> T:
        attempt_user = user
        last_error = ""
        for attempt in (1, 2):
            try:
                result = self.client.complete_json(system, attempt_user, images)
            except LLMError as exc:
                self.sink(kind, None, str(exc))
                if attempt == 2 or not exc.retryable:
                    raise
                continue
            try:
                parsed = model.model_validate(extract_json(result.text))
            except (LLMError, ValidationError) as exc:
                # Validation errors quote the reply; keep only where and why.
                last_error = (
                    "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
                    if isinstance(exc, ValidationError) else str(exc)
                )
                self.sink(kind, result, last_error)
                attempt_user = (
                    f"{user}\n\nYour previous reply could not be used:\n{last_error[:600]}\n"
                    "Reply again with only the JSON object the schema describes."
                )
                continue
            self.sink(kind, result, None)
            return parsed
        raise SchemaError(last_error[:400])
