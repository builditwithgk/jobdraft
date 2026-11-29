"""Protecting the local web app.

- Only expected host names are answered (blocks DNS rebinding).
- Every change needs a token only this app's own pages carry (blocks forged forms).
- Server mode adds a password.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import secrets
import threading
import time
from urllib.parse import urlsplit

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
SESSION_SECONDS = 7 * 24 * 3600
_MAX_FAILURES = 5
_FAILURE_WINDOW = 300.0
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}

CSP = (
    "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
    "form-action 'self'; frame-ancestors 'none'"
)


def is_loopback(host: str) -> bool:
    """True if binding to `host` keeps the app on this machine only."""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def host_name(host_header: str) -> str:
    """`localhost:8420` -> `localhost`, `[::1]:8420` -> `::1`; empty if unreadable."""
    try:
        return (urlsplit(f"//{host_header}").hostname or "").lower()
    except ValueError:
        return ""


def same_origin(origin: str, host_header: str) -> bool:
    try:
        return urlsplit(origin).netloc.lower() == host_header.lower()
    except ValueError:
        return False


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        kind, salt, digest = stored.split("$")
        if kind != "scrypt":
            return False
        found = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), **_SCRYPT)
        return hmac.compare_digest(found.hex(), digest)
    except (ValueError, UnicodeError):
        return False


def new_password() -> str:
    return secrets.token_urlsafe(12)


class Guard:
    """Tokens, sessions and the login limit for one running app."""

    def __init__(self) -> None:
        self._csrf_key = secrets.token_bytes(32)
        self._sessions: dict[str, tuple[float, str]] = {}
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def csrf_token(self, session: str = "") -> str:
        """The form token for one session, so a token read from the sign-in page is useless afterwards."""
        return hmac.new(self._csrf_key, session.encode("utf-8"), hashlib.sha256).hexdigest()

    def csrf_ok(self, submitted: str, session: str = "") -> bool:
        return hmac.compare_digest(submitted.encode("utf-8"), self.csrf_token(session).encode("ascii"))

    def start_session(self, password_hash: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[token] = (time.time() + SESSION_SECONDS, password_hash)
        return token

    def session_ok(self, token: str, password_hash: str) -> bool:
        """Valid, not expired, and made with the password that is still current."""
        with self._lock:
            found = self._sessions.get(token)
            if not found or found[0] < time.time() or found[1] != password_hash:
                self._sessions.pop(token, None)
                return False
            return True

    def end_session(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)

    def login_allowed(self, client: str) -> bool:
        """Records an attempt; False once too many have failed recently."""
        now = time.monotonic()
        with self._lock:
            recent = [t for t in self._failures.get(client, []) if now - t < _FAILURE_WINDOW]
            allowed = len(recent) < _MAX_FAILURES
            if allowed:
                recent.append(now)  # counted now, so parallel guesses cannot slip through
            self._failures[client] = recent
            return allowed

    def login_succeeded(self, client: str) -> None:
        with self._lock:
            self._failures.pop(client, None)
