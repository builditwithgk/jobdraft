"""Model access: one narrow, tool-less, JSON-only call.

The calls read untrusted job postings, so no tools are ever offered. The model's
only power is to return JSON, which is then validated against a schema.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

import httpx

from ..settings import ModelSettings
from . import presets

_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.I)
#: A server that scales to zero answers these while it boots or has just gone.
_COLD_STATUSES = frozenset({502, 503, 504})
_WARMUP_SECONDS = 900.0
_WARMUP_POLL_SECONDS = 10.0
#: Generous, because reasoning models spend part of it before answering.
DEFAULT_MAX_TOKENS = 4000


class LLMError(RuntimeError):
    """The provider failed, or returned something that is not usable JSON."""

    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message)
        #: False when asking again cannot help, such as a refused key.
        self.retryable = retryable


#: Answers that will be the same on a second attempt.
_FINAL_STATUSES = frozenset({400, 401, 402, 403, 404, 422})


@dataclass(slots=True, frozen=True)
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    model: str


@dataclass(slots=True, frozen=True)
class ImagePart:
    """A pasted screenshot, base64-encoded."""

    media_type: str
    data: str


@dataclass(slots=True, frozen=True)
class Connection:
    """Everything needed to reach one model."""

    preset: str
    base_url: str
    model: str
    api_key: str
    limit_parameter: str
    timeout_seconds: float = 120
    warmup: bool = False
    extra: Mapping[str, Any] = field(default_factory=dict)

    def __repr__(self) -> str:  # never let a key reach a log or a traceback
        return f"Connection(preset={self.preset!r}, model={self.model!r})"


def connection_for(settings: ModelSettings, api_key: str) -> Connection:
    """Combine the preset with the user's own values. Raises `LLMError` if incomplete."""
    preset = presets.get(settings.preset)
    base_url = presets.address(settings.preset, settings.base_url)
    model = settings.model or preset.model
    if not base_url:
        raise LLMError("Enter the model server address in Settings.")
    parts = urlsplit(base_url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise LLMError("The model server address must start with http:// or https://.")
    if not model:
        raise LLMError("Enter the model name in Settings.")
    if preset.needs_key and not api_key:
        raise LLMError("Enter your API key in Settings.")
    return Connection(
        preset=preset.key,
        base_url=base_url,
        model=model,
        api_key=api_key if preset.needs_key or api_key else "not-needed",
        limit_parameter=settings.limit_parameter or preset.limit_parameter,
        timeout_seconds=settings.timeout_seconds,
        warmup=settings.warmup or preset.warmup,
        # Provider extras belong to the preset's own address only.
        extra=preset.extra if base_url == preset.base_url.rstrip("/") else {},
    )


def extract_json(text: str) -> Any:
    """Pull one JSON object out of a reply, which may be fenced or have a preamble."""
    cleaned = _FENCE_RE.sub("", (text or "").strip())
    if not cleaned:
        raise LLMError("the reply was empty")
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    except RecursionError as exc:
        raise LLMError("the reply was too deeply nested to read") from exc
    start = cleaned.find("{")
    if start < 0:
        raise LLMError("the reply contained no JSON object")
    try:
        value, _ = json.JSONDecoder().raw_decode(cleaned, start)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise LLMError(f"the reply contained malformed JSON: {exc}") from exc
    return value


class LLMClient:
    def __init__(self, connection: Connection, transport: httpx.BaseTransport | None = None):
        self.connection = connection
        self._http = httpx.Client(timeout=connection.timeout_seconds, transport=transport)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> LLMClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def complete_json(
        self,
        system: str,
        user_text: str,
        images: list[ImagePart] | None = None,
        max_tokens: int | None = None,
    ) -> LLMResult:
        """Ask for a single JSON object."""
        content: Any = user_text
        if images:
            content = [{"type": "text", "text": user_text}] + [
                {"type": "image_url", "image_url": {"url": f"data:{i.media_type};base64,{i.data}"}}
                for i in images
            ]
        c = self.connection
        payload: dict[str, Any] = {
            "model": c.model,
            c.limit_parameter: max_tokens or DEFAULT_MAX_TOKENS,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            **c.extra,
        }
        response = self._post(payload)
        if c.warmup and response.status_code in _COLD_STATUSES:
            self._wait_until_ready()
            response = self._post(payload)
        if response.status_code == 400 and "response_format" in response.text:
            payload.pop("response_format")  # some servers do not offer JSON mode
            response = self._post(payload)
        if response.status_code != 200:
            raise LLMError(self._describe(response), response.status_code not in _FINAL_STATUSES)
        try:
            body = response.json()
            text = body["choices"][0]["message"]["content"] or ""
            usage = body.get("usage") or {}
            return LLMResult(
                text,
                int(usage.get("prompt_tokens") or 0),
                int(usage.get("completion_tokens") or 0),
                c.model,
            )
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LLMError("the server's reply was not in the expected format") from exc

    def _describe(self, response: httpx.Response) -> str:
        detail = response.text[:300]
        if self.connection.api_key:
            detail = detail.replace(self.connection.api_key, "[key]")
        hint = {401: " Check the API key.", 403: " Check the API key and its permissions.",
                404: " Check the server address and the model name.",
                429: " The provider is limiting requests or the account has no credit."}
        return f"The model server answered HTTP {response.status_code}.{hint.get(response.status_code, '')} {detail}"

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        try:
            return self._http.post(
                f"{self.connection.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.connection.api_key}"},
                json=payload,
            )
        except (httpx.HTTPError, UnicodeError) as exc:
            raise LLMError(f"Could not reach the model server: {type(exc).__name__}") from exc

    def _wait_until_ready(self) -> None:
        """Wait for a scale-to-zero server to start, so a cold start is a wait and not a failure."""
        health = re.sub(r"/v1$", "", self.connection.base_url) + "/health"
        deadline = time.monotonic() + _WARMUP_SECONDS
        while time.monotonic() < deadline:
            try:
                if self._http.get(health, timeout=10).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(_WARMUP_POLL_SECONDS)
        raise LLMError("The model server did not start in time. Try again in a few minutes.")
