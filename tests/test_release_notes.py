"""Every release must come with readable notes taken from the changelog."""

import importlib.util
from pathlib import Path

import pytest

import jobdraft

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("release_notes", ROOT / "scripts" / "release_notes.py")
release_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_notes)

CHANGELOG = """# Changelog

## 0.2.0 (2027-01-01)

- Something new.
- Something fixed.

## 0.1.9 (2026-12-31)

- An older change.
"""


def test_only_the_asked_version_is_used():
    text = release_notes.notes("v0.2.0", CHANGELOG)
    assert "Something new." in text and "An older change." not in text
    assert text.startswith("## jobdraft 0.2.0") and "## Install" in text


def test_a_version_without_notes_stops_the_release():
    with pytest.raises(SystemExit, match="no notes"):
        release_notes.notes("v9.9.9", CHANGELOG)


def test_the_current_version_has_notes_in_the_real_changelog():
    assert "- " in release_notes.notes(f"v{jobdraft.__version__}")
