"""Take your data with you, or remove it."""

from __future__ import annotations

import io
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from .settings import Home

#: Everything jobdraft creates in its data folder. Delete touches nothing else.
_OWNED = ("jobdraft.db", "jobdraft.db-wal", "jobdraft.db-shm", "settings.json", "secrets.json")
_OWNED_PATTERNS = ("resume.*", ".tmp-*")


def export_zip(home: Home) -> bytes:
    """Database, settings (with your facts and letter text) and resume. Never the secrets."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        if home.db_path.exists():
            with tempfile.TemporaryDirectory() as folder:
                copy = Path(folder) / "jobdraft.db"
                source, target = sqlite3.connect(home.db_path), sqlite3.connect(copy)
                try:
                    source.backup(target)  # a consistent copy while the app is running
                finally:
                    target.close()
                    source.close()
                archive.write(copy, "jobdraft.db")
        if home.settings_path.exists():
            archive.write(home.settings_path, "settings.json")
        resume = home.resume_path(home.load())
        if resume is not None:
            archive.write(resume, resume.name)
    return buffer.getvalue()


def delete_all(home: Home, keep_password: bool = False) -> None:
    """Remove jobdraft's files. With `keep_password`, a server stays locked."""
    password = home.secret("password_hash") if keep_password else ""
    paths = [home.root / name for name in _OWNED]
    for pattern in _OWNED_PATTERNS:
        paths += home.root.glob(pattern)
    for path in paths:
        path.unlink(missing_ok=True)
    if password:
        home.set_secret("password_hash", password)
