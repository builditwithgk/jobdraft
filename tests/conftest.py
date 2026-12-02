from __future__ import annotations

import json

import pytest

from jobdraft.constants import NOTICE_VERSION
from jobdraft.demo import samples
from jobdraft.flow import App
from jobdraft.llm.client import LLMError, LLMResult
from jobdraft.settings import Home, Settings


class FakeModel:
    """A stand-in model. `replies[kind]` is a list used in order; the last one repeats."""

    KINDS = {
        "You extract structured facts": "extract",
        "You score how well": "score",
        "You write the job-specific parts": "letter",
        "You condense a resume": "resume",
        "You propose sentences": "facts",
        "You transcribe screenshots": "screenshot",
    }

    def __init__(self):
        job = samples.JOBS[0]
        self.replies = {
            "extract": [job["extract"]], "score": [job["score"]], "letter": [job["letter"]],
            "resume": [samples.PROFILE], "facts": [{"facts": samples.FACTS}],
            "screenshot": [{"text": job["posting"], "is_job_posting": True}],
        }
        self.calls: list[tuple[str, str]] = []
        self.connections: list = []

    def __call__(self, connection):
        self.connections.append(connection)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None

    def complete_json(self, system, user_text, images=None, max_tokens=None):
        kind = next((k for start, k in self.KINDS.items() if system.startswith(start)), "test")
        self.calls.append((kind, user_text))
        if kind == "test":
            return LLMResult('{"ok": true}', 1, 1, "fake")
        queue = self.replies[kind]
        reply = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(reply, Exception):
            raise reply
        if reply is None:
            raise LLMError("boom")
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return LLMResult(text, 1000, 100, "gpt-6-luna")


@pytest.fixture(autouse=True)
def no_real_environment(monkeypatch, tmp_path):
    """No test may read real keys or the developer's own data folder."""
    for name in ("JOBDRAFT_API_KEY", "JOBDRAFT_GMAIL_APP_PASSWORD", "JOBDRAFT_SERVER",
                 "JOBDRAFT_HOST", "JOBDRAFT_PORT", "JOBDRAFT_ALLOWED_HOSTS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("JOBDRAFT_HOME", str(tmp_path / "default-home"))


@pytest.fixture
def model() -> FakeModel:
    return FakeModel()


@pytest.fixture
def home(tmp_path) -> Home:
    return Home(tmp_path / "home")


@pytest.fixture
def app(home, model) -> App:
    """A fully set up app talking to the stand-in model."""
    settings = Settings()
    settings.accepted_notice = NOTICE_VERSION
    settings.resume_file = "resume.txt"
    settings.resume_name = "Sam-Rivera-Resume.txt"
    settings.resume_profile = samples.PROFILE
    settings.letter.facts = samples.FACTS[:5]
    settings.letter.your_name = "Sam Rivera"
    (home.root / "resume.txt").write_text(samples.RESUME, encoding="utf-8")
    home.save(settings)
    home.set_bound_secret("api_key:openai", "test-key-openai", "https://api.openai.com/v1")
    return App(home, client_factory=model)


@pytest.fixture
def posting() -> str:
    return samples.JOBS[0]["posting"]
