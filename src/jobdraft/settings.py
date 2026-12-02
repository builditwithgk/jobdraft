"""Settings, secrets and the data folder.

Everything the user configures is edited in the browser and stored in one folder:
`settings.json` (behaviour and letter text) and `secrets.json` (keys and
passwords, kept apart so exports and logs never touch them).
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .constants import DEFAULT_WEIGHTS, DIMENSIONS

HOME_ENV = "JOBDRAFT_HOME"
#: Environment variables that override the stored secrets.
SECRET_ENV = {"api_key": "JOBDRAFT_API_KEY", "gmail_app_password": "JOBDRAFT_GMAIL_APP_PASSWORD"}


class SettingsError(RuntimeError):
    """The settings file cannot be used."""


class _Section(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True, validate_assignment=True)


class ModelSettings(_Section):
    preset: str = "openai"
    base_url: str = ""
    model: str = ""
    #: "max_tokens" or "max_completion_tokens"; blank uses the preset's value.
    limit_parameter: str = ""
    timeout_seconds: float = Field(default=120, ge=5, le=900)
    #: Wait for a scale-to-zero server to start instead of failing.
    warmup: bool = False


class LetterSettings(_Section):
    greeting_named: str = "Hi {name},"
    greeting: str = "Hi,"
    first_sentence: str = "I came across your posting for the {role} role{on_source}."
    facts: list[str] = Field(default_factory=list)
    closing: str = "I would welcome a short conversation about the role."
    signature: str = ""
    note: str = ""
    subject: str = "{role} - {name}"
    your_name: str = ""
    max_words: int = Field(default=130, ge=60, le=400)
    tone: str = "direct and specific; plain sentences; no corporate filler"
    asks_sentences: int = Field(default=1, ge=0, le=2)
    reply_to: str = ""
    postscript: str = ""

    @field_validator("facts")
    @classmethod
    def _clean_facts(cls, facts: list[str]) -> list[str]:
        return [" ".join(f.split()) for f in facts if f and f.strip()]


class Preferences(_Section):
    target_role: str = ""
    years_experience: float | None = Field(default=None, ge=0, le=60)
    preferred: list[str] = Field(default_factory=list)
    acceptable: list[str] = Field(default_factory=list)
    excluded: list[str] = Field(default_factory=list)
    #: Extra spellings, e.g. {"blr": "bangalore"}.
    aliases: dict[str, str] = Field(default_factory=dict)


class GmailSettings(_Section):
    address: str = ""
    host: str = "imap.gmail.com"
    port: int = Field(default=993, ge=1, le=65535)


class Settings(_Section):
    model: ModelSettings = Field(default_factory=ModelSettings)
    letter: LetterSettings = Field(default_factory=LetterSettings)
    preferences: Preferences = Field(default_factory=Preferences)
    gmail: GmailSettings = Field(default_factory=GmailSettings)
    weights: dict[str, float] = Field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    #: The version of the notice the user accepted, and when.
    accepted_notice: str = ""
    accepted_at: str = ""
    #: The stored resume's file name inside the data folder.
    resume_file: str = ""
    #: The name the resume was uploaded with; used when attaching it.
    resume_name: str = ""
    #: The structured profile the model made from the resume.
    resume_profile: dict = Field(default_factory=dict)

    @field_validator("weights")
    @classmethod
    def _weights_sum_to_one(cls, weights: dict[str, float]) -> dict[str, float]:
        unknown = set(weights) - set(DIMENSIONS)
        if unknown or any(v < 0 for v in weights.values()):
            raise ValueError(f"weights must be non-negative and use only: {', '.join(DIMENSIONS)}")
        if abs(sum(weights.values()) - 1.0) > 0.01:
            raise ValueError("weights must add up to 1.0")
        return weights


def data_dir(override: str | os.PathLike[str] | None = None) -> Path:
    return Path(override or os.getenv(HOME_ENV) or Path.home() / ".jobdraft").expanduser()


def write_private(path: Path, text: str) -> None:
    """Replace `path` atomically with owner-only permissions (where the OS has them)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")  # created 0600
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            out.write(text)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class Home:
    """One data folder: settings, secrets, database and the resume."""

    def __init__(self, root: str | os.PathLike[str] | None = None):
        self.root = data_dir(root)
        self.root.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            os.chmod(self.root, 0o700)

    @property
    def settings_path(self) -> Path:
        return self.root / "settings.json"

    @property
    def secrets_path(self) -> Path:
        return self.root / "secrets.json"

    @property
    def db_path(self) -> Path:
        return self.root / "jobdraft.db"

    def resume_path(self, settings: Settings) -> Path | None:
        if not settings.resume_file:
            return None
        path = self.root / Path(settings.resume_file).name
        return path if path.is_file() else None

    # -- settings -------------------------------------------------------------

    def load(self) -> Settings:
        if not self.settings_path.exists():
            return Settings()
        try:
            return Settings.model_validate_json(self.settings_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError) as exc:
            raise SettingsError(f"{self.settings_path} is not valid: {exc}") from exc

    def save(self, settings: Settings) -> None:
        write_private(self.settings_path, settings.model_dump_json(indent=2) + "\n")

    # -- secrets --------------------------------------------------------------

    def _stored_secrets(self) -> dict[str, str]:
        try:
            data = json.loads(self.secrets_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            raise SettingsError(f"{self.secrets_path} cannot be read") from exc
        return {k: v for k, v in data.items() if isinstance(v, str)}

    def secret(self, name: str) -> str:
        """`name` may carry a scope, as in "api_key:openai": one key per provider."""
        env = SECRET_ENV.get(name.split(":", 1)[0])
        if env and os.getenv(env):
            return os.environ[env]
        return self._stored_secrets().get(name, "")

    def set_secret(self, name: str, value: str) -> None:
        data = self._stored_secrets()
        if value:
            data[name] = value
        else:
            data.pop(name, None)
        write_private(self.secrets_path, json.dumps(data, indent=2) + "\n")

    # A key or password is stored with the address it was entered for, and is
    # only handed out for that address.

    def set_bound_secret(self, name: str, value: str, address: str) -> None:
        self.set_secret(name, value)
        self.set_secret(f"{name}@", address if value else "")

    def bound_secret(self, name: str, address: str) -> str:
        env = SECRET_ENV.get(name.split(":", 1)[0])
        if env and os.getenv(env):
            return os.environ[env]
        stored = self._stored_secrets()
        return stored.get(name, "") if stored.get(f"{name}@") == address else ""

    def api_key(self, preset: str, address: str) -> str:
        return self.bound_secret(f"api_key:{preset}", address)

    def gmail_password(self, gmail: GmailSettings) -> str:
        return self.bound_secret("gmail_app_password", f"{gmail.host}:{gmail.port}")
