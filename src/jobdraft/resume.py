"""Reading the uploaded resume: file to plain text."""

from __future__ import annotations

import io
from pathlib import Path

from .constants import MAX_RESUME_BYTES

SUFFIXES = (".pdf", ".docx", ".txt", ".md")
_MIN_TEXT = 200
_MAX_TEXT = 30_000


class ResumeError(RuntimeError):
    """The file cannot be used; the message is shown to the user."""


def extract_text(name: str, data: bytes) -> str:
    suffix = Path(name).suffix.lower()
    if suffix not in SUFFIXES:
        raise ResumeError("Upload a PDF, Word (.docx) or text file.")
    if not data:
        raise ResumeError("The file is empty.")
    if len(data) > MAX_RESUME_BYTES:
        raise ResumeError(f"The file is larger than {MAX_RESUME_BYTES // (1024 * 1024)} MB.")
    try:
        if suffix == ".pdf":
            text = _pdf(data)
        elif suffix == ".docx":
            text = _docx(data)
        else:
            text = data.decode("utf-8-sig")
    except ResumeError:
        raise
    except Exception as exc:  # the parsers raise many unrelated types on damaged files
        raise ResumeError("The file could not be read. Save it again and retry.") from exc
    text = "\n".join(line.rstrip() for line in text.splitlines() if line.strip())
    if len(text) < _MIN_TEXT:
        raise ResumeError(
            "Hardly any text was found. A scanned or image-only resume cannot be used: "
            "export it from your editor as a PDF or Word file with selectable text."
        )
    return text[:_MAX_TEXT]


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ResumeError("The PDF is password protected. Upload one without a password.")
    return "\n".join(page.extract_text() or "" for page in reader.pages[:30])


def _docx(data: bytes) -> str:
    from docx import Document

    document = Document(io.BytesIO(data))
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            # A merged cell appears once per column it spans.
            cells = list(dict.fromkeys(cell.text.strip() for cell in row.cells))
            lines.append(" | ".join(c for c in cells if c))
    return "\n".join(lines)
