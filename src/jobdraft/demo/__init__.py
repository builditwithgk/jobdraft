"""Sample-data mode: a fictional person, three jobs and saved model replies.

It runs the real code with a stand-in model, so what you see is what the app
does, with no key, no network and no cost. Every name here is invented.
"""

from __future__ import annotations

import json
from typing import Any

from ..constants import NOTICE_VERSION
from ..flow import App
from ..llm.client import LLMError, LLMResult
from ..settings import Home, Settings
from ..util import utcnow_iso
from . import samples

NOT_A_SAMPLE = (
    "Sample-data mode only knows its three sample jobs. "
    "Run `jobdraft` and add an AI key to use your own."
)


class DemoClient:
    """Answers the app's requests from the saved replies."""

    def __init__(self, connection: Any = None):
        self.connection = connection

    def __enter__(self) -> DemoClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def complete_json(
        self, system: str, user_text: str, images: Any = None, max_tokens: int | None = None
    ) -> LLMResult:
        return LLMResult(json.dumps(self._reply(system, user_text)), 0, 0, "sample-data")

    def _reply(self, system: str, user_text: str) -> dict:
        if system.startswith("You condense a resume"):
            return samples.PROFILE
        if system.startswith("You propose sentences"):
            return {"facts": samples.FACTS}
        for job in samples.JOBS:
            if job["extract"]["company"] not in user_text:
                continue
            if system.startswith("You extract structured facts"):
                return job["extract"]
            if system.startswith("You score how well"):
                return job["score"]
            if system.startswith("You write the job-specific parts"):
                return job["letter"]
        raise LLMError(NOT_A_SAMPLE, retryable=False)


def seed(home: Home) -> App:
    """Fill an empty data folder with the sample person and jobs."""
    settings = Settings()
    settings.accepted_notice = NOTICE_VERSION  # nothing leaves this machine in the demo
    settings.accepted_at = utcnow_iso()
    settings.model.preset = "ollama"
    settings.model.model = "sample-data"
    settings.resume_file = "resume.txt"
    settings.resume_name = "Sam-Rivera-Resume.txt"
    settings.resume_profile = samples.PROFILE
    settings.letter.facts = samples.FACTS[:5]
    settings.letter.your_name = "Sam Rivera"
    settings.letter.signature = "Sam Rivera\nsam.rivera@mail.example"
    settings.letter.note = "I can start with four weeks' notice."
    settings.preferences.target_role = "Senior Data Engineer"
    settings.preferences.years_experience = 8
    settings.preferences.preferred = ["Remote", "Berlin"]
    settings.preferences.acceptable = ["Amsterdam"]
    (home.root / "resume.txt").write_text(samples.RESUME, encoding="utf-8")
    home.save(settings)

    app = App(home, client_factory=DemoClient)
    ids = [app.add_job(job["posting"], seen_on=job["seen_on"])[0] for job in samples.JOBS]
    app.write_letter(ids[0])
    return app
