"""Nothing private may be committed: no keys, passwords, real addresses or phone numbers.

Set JOBDRAFT_PRIVATE_DENYLIST to a file of strings (one per line, kept outside
the repository) to also search for your own names, addresses and figures.
"""

import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".venv", "venv", "__pycache__", "build", "dist", ".pytest_cache", ".ruff_cache", ".serena"}

SECRETS = {
    "OpenAI or Anthropic style key": r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}",
    "Modal token": r"\b(?:ak|as)-[A-Za-z0-9]{18,}\b",
    "Hugging Face token": r"\bhf_[A-Za-z0-9]{30,}\b",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{30,}\b",
    "PyPI token": r"\bpypi-[A-Za-z0-9_\-]{50,}",
    "AWS access key": r"\bAKIA[0-9A-Z]{16}\b",
    "private key block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "phone number": r"(?<![\w.])\+\d{1,3}[ \-]?\d{4,5}[ \-]?\d{5,6}(?![\w.])",
}
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@([A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,})")
#: Reserved or obviously invented domains, and public free-mail names used only in matching tests.
INVENTED = re.compile(r"(?:^|\.)(?:example(?:\.com|\.org|\.net)?|invalid|test)$")
ALLOWED_ADDRESSES = {"r.lee@gmail.com", "noreply@anthropic.com"}


def files():
    for path in ROOT.rglob("*"):
        parts = set(path.relative_to(ROOT).parts)
        if path.is_file() and not parts & SKIP and not any(p.endswith(".egg-info") for p in parts):
            yield path


def contents():
    for path in files():
        yield path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8", errors="ignore")


@pytest.mark.parametrize("label", SECRETS)
def test_no_keys_or_numbers(label):
    pattern = re.compile(SECRETS[label])
    assert [name for name, text in contents() if pattern.search(text)] == []


def test_email_addresses_are_invented():
    found = {
        (name, match.group(0))
        for name, text in contents()
        for match in EMAIL.finditer(text)
        if not INVENTED.search(match.group(1).lower()) and match.group(0).lower() not in ALLOWED_ADDRESSES
    }
    assert found == set()


def test_no_data_files_in_the_repository():
    names = re.compile(r"(?:^|/)(?:\.env|secrets\.json|settings\.json|.*\.(?:db|sqlite3?|eml|docx|pdf))$")
    assert [n for n, _ in contents() if names.search(n)] == []


def test_private_denylist():
    location = os.getenv("JOBDRAFT_PRIVATE_DENYLIST")
    if not location:
        pytest.skip("no private denylist given")
    words = [w.strip().lower() for w in Path(location).read_text(encoding="utf-8").splitlines()]
    words = [w for w in words if w and not w.startswith("#")]
    hits = {(name, w[:3] + "…") for name, text in contents() for w in words if w in text.lower()}
    assert hits == set()
