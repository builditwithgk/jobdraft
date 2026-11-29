"""jobdraft must not be able to send mail, or read it."""

import re
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "src"


def python_files():
    return list(SOURCE.rglob("*.py"))


def test_there_is_no_sending_code():
    forbidden = re.compile(r"\bsmtplib\b|\bSMTP(?:_SSL)?\s*\(|\.sendmail\b|\.send_message\b|aiosmtplib|messages\.send")
    found = [str(p) for p in python_files() if forbidden.search(p.read_text(encoding="utf-8"))]
    assert found == []


def test_only_one_module_talks_to_the_mailbox_and_it_cannot_read():
    users = [p.name for p in python_files() if "imaplib" in p.read_text(encoding="utf-8")]
    assert users == ["mail.py"]
    text = (SOURCE / "jobdraft" / "mail.py").read_text(encoding="utf-8")
    assert not re.search(r"box\.(select|examine|fetch|search|uid|store|copy|expunge|delete|rename)\b", text)
