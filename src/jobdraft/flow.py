"""What the app does: read a posting, score it, write a letter, hand it over.

A fixed sequence, not an agent. The web pages and the command line both call this.
"""

from __future__ import annotations

import base64
import re
import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import db, fingerprint, letter, locations, resume, scoring
from .constants import (
    DIMENSIONS,
    MAX_IMAGE_BYTES,
    MAX_POSTING_CHARS,
    MIN_FACTS,
    MIN_POSTING_CHARS,
    NOTICE_VERSION,
)
from .llm import presets, prompts
from .llm.client import LLMClient, LLMError, LLMResult, connection_for
from .llm.schemas import ExtractedJob, ResumeProfile
from .llm.tasks import LLMTasks, SchemaError
from .settings import Home, Settings
from .util import find_email, from_json, truncate, utcnow_iso

#: Screenshot types by their first bytes; the browser's claimed type is not trusted.
_IMAGE_MAGIC = ((b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"))


class FlowError(RuntimeError):
    """Something the user can act on; the message is shown as it is."""


def image_type(data: bytes) -> str | None:
    for magic, media_type in _IMAGE_MAGIC:
        if data.startswith(magic):
            return media_type
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class App:
    def __init__(self, home: Home, client_factory: Callable[..., Any] | None = None):
        self.home = home
        self._client_factory = client_factory or LLMClient
        #: One model-using action at a time, so a double click cannot pay twice.
        self._lock = threading.Lock()
        db.init(home.db_path)

    # -- plumbing -------------------------------------------------------------

    def settings(self) -> Settings:
        return self.home.load()

    @staticmethod
    def accepted(settings: Settings) -> bool:
        return settings.accepted_notice == NOTICE_VERSION

    def require_accepted(self, settings: Settings | None = None) -> None:
        """Nothing is sent to a provider, and no key or password is stored, before the notice is accepted."""
        if not self.accepted(settings or self.settings()):
            raise FlowError("Read the notice at the top of Settings and tick the box first.")

    def accept_notice(self) -> None:
        settings = self.settings()
        settings.accepted_notice = NOTICE_VERSION
        settings.accepted_at = utcnow_iso()
        self.home.save(settings)

    def api_key(self, settings: Settings) -> str:
        """Each provider has its own key, so one is never sent to another."""
        model = settings.model
        return self.home.api_key(model.preset, presets.address(model.preset, model.base_url))

    @contextmanager
    def _tasks(self, settings: Settings, job_id: int | None = None) -> Iterator[tuple[LLMTasks, list[int]]]:
        """Model tasks whose every call is recorded. Yields the tasks and the call ids."""
        calls: list[int] = []
        self.require_accepted(settings)
        if not self._lock.acquire(timeout=1):
            raise FlowError("Another request to the model is still running. Wait for it to finish.")
        try:
            connection = connection_for(settings.model, self.api_key(settings))

            def sink(kind: str, result: LLMResult | None, error: str | None) -> None:
                prompt = result.prompt_tokens if result else 0
                completion = result.completion_tokens if result else 0
                cost = presets.estimate_cost(connection.preset, connection.model, prompt, completion)
                with db.session(self.home.db_path) as conn:
                    calls.append(db.record_call(
                        conn, job_id=job_id, kind=kind, preset=connection.preset,
                        model=connection.model, prompt_tokens=prompt, completion_tokens=completion,
                        cost=cost if result else None, ok=error is None,
                        error=error[:300] if error else None,
                    ))

            with self._client_factory(connection) as client:
                yield LLMTasks(client, sink), calls
        except LLMError as exc:
            raise FlowError(str(exc)) from exc
        except SchemaError as exc:
            raise FlowError(f"The model did not give a usable answer. {exc}") from exc
        finally:
            self._lock.release()

    # -- setup ----------------------------------------------------------------

    def test_model(self) -> str:
        """One tiny request, to show the address, key and model name work."""
        settings = self.settings()
        self.require_accepted(settings)
        try:
            connection = connection_for(settings.model, self.api_key(settings))
            with self._client_factory(connection) as client:
                client.complete_json(
                    "Respond with a single JSON object and nothing else.",
                    'Reply with the JSON object {"ok": true}.',
                    max_tokens=500,
                )
        except LLMError as exc:
            raise FlowError(str(exc)) from exc
        return f"Connected to {connection.model}."

    def save_resume(self, name: str, data: bytes) -> None:
        """Store the resume and make the profile the scorer reads."""
        try:
            text = resume.extract_text(name, data)
        except resume.ResumeError as exc:
            raise FlowError(str(exc)) from exc
        settings = self.settings()
        with self._tasks(settings) as (tasks, _calls):
            profile = tasks.resume_profile(text)
        suffix = Path(name).suffix.lower()
        stored = f"resume{suffix}"
        for old in self.home.root.glob("resume.*"):
            old.unlink()
        (self.home.root / stored).write_bytes(data)
        settings = self.settings()
        settings.resume_file = stored
        settings.resume_name = Path(name.replace("\\", "/")).name
        settings.resume_profile = profile.model_dump()
        if not settings.letter.your_name and profile.name:
            settings.letter.your_name = profile.name.title() if profile.name.isupper() else profile.name
        if not settings.preferences.target_role and profile.current_title:
            settings.preferences.target_role = profile.current_title
        if settings.preferences.years_experience is None:
            settings.preferences.years_experience = profile.years_experience
        self.home.save(settings)

    def suggest_facts(self) -> list[tuple[str, list[str]]]:
        """Proposed sentences, each with any figure that is not in the resume."""
        settings = self.settings()
        path = self.home.resume_path(settings)
        if path is None:
            raise FlowError("Upload your resume first.")
        try:
            text = resume.extract_text(path.name, path.read_bytes())
        except resume.ResumeError as exc:
            raise FlowError(str(exc)) from exc
        with self._tasks(settings) as (tasks, _calls):
            suggestions = tasks.suggest_facts(text)
        return [(fact, unsupported_figures(fact, text)) for fact in suggestions.facts if fact.strip()]

    def missing_setup(self) -> list[str]:
        """What still stops a posting from being scored."""
        settings = self.settings()
        missing = []
        if not self.accepted(settings):
            missing.append("notice")
        try:
            connection_for(settings.model, self.api_key(settings))
        except LLMError:
            missing.append("model")
        if self.home.resume_path(settings) is None or not settings.resume_profile:
            missing.append("resume")
        return missing

    # -- jobs -----------------------------------------------------------------

    def add_job(self, text: str = "", image: bytes | None = None, seen_on: str = "") -> tuple[int, bool]:
        """Read and score one posting. Returns (job id, whether it was already there)."""
        settings = self.settings()
        self.require_accepted(settings)
        if self.missing_setup():
            raise FlowError("Finish setting up the model and your resume first.")
        text = (text or "").strip()
        source = "text"
        if image is not None:
            media_type = image_type(image)
            if media_type is None:
                raise FlowError("The screenshot must be a PNG, JPEG or WebP image.")
            if len(image) > MAX_IMAGE_BYTES:
                raise FlowError(f"The image is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB.")
            source = "screenshot"
        elif len(text) < MIN_POSTING_CHARS:
            raise FlowError("Paste more of the job description.")

        with self._tasks(settings) as (tasks, calls):
            if image is not None:
                shot = tasks.transcribe(media_type, base64.b64encode(image).decode("ascii"))
                text = shot.text.strip()
                if not shot.is_job_posting or len(text) < MIN_POSTING_CHARS:
                    raise FlowError("That image does not look like a job posting.")
            text = truncate(text, MAX_POSTING_CHARS)
            extracted = tasks.extract(text)

        fields = _job_fields(extracted, text, seen_on)
        mark = fingerprint.compute(
            fields["company"], fields["title"], fields["location"],
            fields["apply_url"], fields["contact_email"], text,
        )
        with db.session(self.home.db_path) as conn:
            existing = db.job_by_fingerprint(conn, mark)
            if existing is not None:
                db.attach_calls(conn, calls, int(existing["id"]))
                return int(existing["id"]), True
            job_id = db.insert_job(conn, mark, text, source, extracted.skills(), fields)
            db.attach_calls(conn, calls, job_id)
        try:
            self.score(job_id)
        except FlowError as exc:
            with db.session(self.home.db_path) as conn:
                db.set_status(conn, job_id, "needs_review", str(exc)[:300])
        return job_id, False

    def job(self, job_id: int) -> sqlite3.Row:
        with db.session(self.home.db_path) as conn:
            row = db.get_job(conn, job_id)
        if row is None:
            raise FlowError("That job no longer exists.")
        return row

    def score(self, job_id: int) -> None:
        job = self.job(job_id)
        settings = self.settings()
        if not settings.resume_profile:
            raise FlowError("Upload your resume first.")
        profile = ResumeProfile.model_validate(settings.resume_profile)
        prefs = settings.preferences
        if prefs.years_experience is not None:
            profile.years_experience = prefs.years_experience
        with self._tasks(settings, job_id) as (tasks, _calls):
            card = tasks.score(job_fields(job), prompts.profile_text(profile), prefs.target_role)
        # Where you are willing to work is your fact, not the model's guess.
        if prefs.preferred or prefs.acceptable or prefs.excluded:
            value, evidence = locations.fit(
                job["location"], prefs.preferred, prefs.acceptable, prefs.excluded, prefs.aliases
            )
            card.location_fit.score = value
            card.location_fit.evidence = evidence
        composite = scoring.compute(card.dimension_scores(), settings.weights)
        model = settings.model.model or presets.get(settings.model.preset).model
        with db.session(self.home.db_path) as conn:
            db.save_score(
                conn, job_id, composite.rounded, composite.coverage,
                {name: getattr(card, name).model_dump() for name in DIMENSIONS},
                card.one_line_verdict, card.red_flags[:3], model,
            )
            current = db.get_job(conn, job_id)
            if current["status"] in ("new", "scored", "needs_review"):
                if composite.value is None:
                    db.set_status(conn, job_id, "needs_review", "There was not enough in the posting to score.")
                else:
                    db.set_status(conn, job_id, "scored")

    def write_letter(self, job_id: int, seen_on: str | None = None) -> int:
        """Write a new letter for the job. Returns the draft id."""
        if seen_on is not None:
            with db.session(self.home.db_path) as conn:
                db.update_job(conn, job_id, {"seen_on": seen_on.strip() or None})
        job = self.job(job_id)
        settings = self.settings()
        if len(settings.letter.facts) < MIN_FACTS:
            raise FlowError(f"Approve at least {MIN_FACTS} facts about yourself in Settings first.")
        profile = ResumeProfile.model_validate(settings.resume_profile or {})
        fields = job_fields(job)
        posting = letter.Posting(
            title=job["title"] or "", company=job["company"] or "",
            contact_name=job["contact_name"] or "", seen_on=job["seen_on"] or "",
            text=f"{job['description']}\n{fields}", fields=fields,
        )
        with self._tasks(settings, job_id) as (tasks, _calls):
            written = letter.build(
                settings.letter, posting,
                lambda feedback: tasks.letter(
                    f"{fields}\n\nposting text:\n{truncate(job['description'], 6000)}",
                    prompts.profile_text(profile), settings.letter.facts,
                    settings.letter.tone, settings.letter.asks_sentences, feedback,
                ),
            )
        with db.session(self.home.db_path) as conn:
            return db.save_draft(
                conn, job_id, job["contact_email"] or "", written.subject, written.body, written.notes
            )


def job_fields(job: sqlite3.Row) -> str:
    """The extracted fields, as the scoring and letter prompts see them."""
    skills = from_json(job["skills_json"], {}) or {}
    low, high = job["experience_min"], job["experience_max"]
    experience = "not stated"
    if low is not None or high is not None:
        experience = f"{'?' if low is None else f'{low:g}'}-{'?' if high is None else f'{high:g}'} years"
    lines = [
        f"title: {job['title'] or 'not stated'}",
        f"company: {job['company'] or 'not stated'}",
        f"location: {job['location'] or 'not stated'}",
        f"work mode: {job['work_mode'] or 'not stated'}",
        f"experience required: {experience}",
        f"must-have skills: {', '.join(skills.get('must_have') or []) or 'not stated'}",
        f"nice-to-have skills: {', '.join(skills.get('nice_to_have') or []) or 'not stated'}",
        f"summary: {job['summary'] or 'not stated'}",
    ]
    return "\n".join(lines)


def _job_fields(extracted: ExtractedJob, text: str, seen_on: str) -> dict[str, Any]:
    """Database fields from the model's extraction, keeping only addresses really in the text."""
    lowered = text.lower()
    email = extracted.contact_email
    if not email or email.lower() not in lowered:
        email = find_email(text)  # never address a letter to something the model made up
    url = extracted.apply_url
    if url and url.lower().rstrip("/") not in lowered:
        url = None
    return {
        "title": extracted.title, "company": extracted.company, "location": extracted.location,
        "work_mode": extracted.work_mode, "experience_min": extracted.experience_min,
        "experience_max": extracted.experience_max, "contact_name": extracted.contact_name,
        "contact_email": email, "apply_url": url, "summary": extracted.summary,
        "seen_on": seen_on.strip() or None,
    }


def unsupported_figures(fact: str, source: str) -> list[str]:
    """Numbers in `fact` that the resume does not contain."""

    def figures(text: str) -> set[str]:
        return {m.replace(",", "").rstrip(".") for m in re.findall(r"\d[\d,.]*", text)}

    return sorted(figures(fact) - figures(source))
