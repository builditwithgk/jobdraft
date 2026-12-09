"""Print the GitHub release notes for a version, taken from CHANGELOG.md.

    python scripts/release_notes.py v0.1.4

Fails if the changelog has no section for that version, so a release cannot go out
with empty notes. The release workflow runs it before publishing anything.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

INSTALL = """\
## Install

**Windows** (PowerShell or Command Prompt)

```
powershell -ExecutionPolicy ByPass -c "irm https://github.com/builditwithgk/jobdraft/releases/latest/download/install.ps1 | iex"
```

**macOS and Linux**

```
curl -LsSf https://github.com/builditwithgk/jobdraft/releases/latest/download/install.sh | sh
```

Or with Docker: `ghcr.io/builditwithgk/jobdraft`. Try it first with no key: `jobdraft demo`.
Setup guide for keys and passwords: [docs/SETUP-KEYS.md](https://github.com/builditwithgk/jobdraft/blob/main/docs/SETUP-KEYS.md).
"""


def section(changelog: str, version: str) -> str:
    """The text under `## <version> ...` in the changelog, without the heading."""
    version = version.removeprefix("v")
    match = re.search(
        rf"^## {re.escape(version)}\b[^\n]*\n(.*?)(?=^## |\Z)", changelog, re.S | re.M
    )
    if not match or not match.group(1).strip():
        raise SystemExit(f"CHANGELOG.md has no notes for version {version}. Add a section first.")
    return match.group(1).strip()


def notes(version: str, changelog: str | None = None) -> str:
    text = changelog if changelog is not None else (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    return f"## jobdraft {version.removeprefix('v')}\n\n{section(text, version)}\n\n{INSTALL}"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python scripts/release_notes.py v0.1.4")
    sys.stdout.reconfigure(encoding="utf-8")
    print(notes(sys.argv[1]))
