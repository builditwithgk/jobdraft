"""SQLite storage. Standard library only; every SQL statement lives here.

Schema changes are appended to `MIGRATIONS` and applied with `PRAGMA user_version`.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .util import from_json, to_json, utcnow_iso

MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        """
        CREATE TABLE jobs (
            id             INTEGER PRIMARY KEY,
            fingerprint    TEXT NOT NULL UNIQUE,
            title          TEXT,
            company        TEXT,
            location       TEXT,
            work_mode      TEXT,
            experience_min REAL,
            experience_max REAL,
            skills_json    TEXT,
            contact_name   TEXT,
            contact_email  TEXT,
            apply_url      TEXT,
            summary        TEXT,
            description    TEXT NOT NULL,
            source         TEXT NOT NULL,
            seen_on        TEXT,
            status         TEXT NOT NULL DEFAULT 'new',
            status_note    TEXT,
            created_at     TEXT NOT NULL,
            updated_at     TEXT NOT NULL
        );
        CREATE INDEX idx_jobs_status ON jobs(status);

        CREATE TABLE scores (
            job_id          INTEGER PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
            composite       REAL,
            coverage        REAL NOT NULL,
            dimensions_json TEXT NOT NULL,
            verdict         TEXT,
            red_flags_json  TEXT,
            model           TEXT,
            created_at      TEXT NOT NULL
        );

        CREATE TABLE drafts (
            id            INTEGER PRIMARY KEY,
            job_id        INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            to_address    TEXT,
            subject       TEXT NOT NULL,
            body          TEXT NOT NULL,
            notes_json    TEXT,
            delivered_via TEXT,
            delivered_at  TEXT,
            created_at    TEXT NOT NULL,
            updated_at    TEXT NOT NULL
        );
        CREATE INDEX idx_drafts_job ON drafts(job_id);

        CREATE TABLE llm_calls (
            id                INTEGER PRIMARY KEY,
            job_id            INTEGER,
            kind              TEXT NOT NULL,
            preset            TEXT NOT NULL,
            model             TEXT NOT NULL,
            prompt_tokens     INTEGER NOT NULL DEFAULT 0,
            completion_tokens INTEGER NOT NULL DEFAULT 0,
            cost_estimate     REAL,
            ok                INTEGER NOT NULL,
            error             TEXT,
            created_at        TEXT NOT NULL
        );
        CREATE INDEX idx_llm_calls_job ON llm_calls(job_id);
        """,
    ),
)

#: Columns a caller may set on a job. Anything else is a programming error.
JOB_FIELDS = (
    "title", "company", "location", "work_mode", "experience_min", "experience_max",
    "contact_name", "contact_email", "apply_url", "summary", "seen_on",
)


@contextmanager
def session(path: Path) -> Iterator[sqlite3.Connection]:
    """One short transaction. Never open a session inside a session."""
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            yield conn
    finally:
        conn.close()


def init(path: Path) -> int:
    """Create or upgrade the database. Returns the schema version."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        for version, script in MIGRATIONS:
            if version > current:
                conn.executescript(f"BEGIN;\n{script}\nPRAGMA user_version={version};\nCOMMIT;")
                current = version
        return current
    finally:
        conn.close()


# -- jobs ---------------------------------------------------------------------

def job_by_fingerprint(conn: sqlite3.Connection, fingerprint: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM jobs WHERE fingerprint=?", (fingerprint,)).fetchone()


def insert_job(
    conn: sqlite3.Connection, fingerprint: str, description: str, source: str,
    skills: dict[str, list[str]], fields: dict[str, Any],
) -> int:
    now = utcnow_iso()
    values = {name: fields.get(name) for name in JOB_FIELDS}
    values.update(fingerprint=fingerprint, description=description, source=source,
                  skills_json=to_json(skills), created_at=now, updated_at=now)
    columns = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    cursor = conn.execute(f"INSERT INTO jobs ({columns}) VALUES ({marks})", tuple(values.values()))
    return int(cursor.lastrowid)


def get_job(conn: sqlite3.Connection, job_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()


def update_job(conn: sqlite3.Connection, job_id: int, fields: dict[str, Any]) -> None:
    chosen = {k: v for k, v in fields.items() if k in JOB_FIELDS}
    if not chosen:
        return
    assignments = ", ".join(f"{name}=?" for name in chosen)
    conn.execute(
        f"UPDATE jobs SET {assignments}, updated_at=? WHERE id=?",
        (*chosen.values(), utcnow_iso(), job_id),
    )


def set_status(conn: sqlite3.Connection, job_id: int, status: str, note: str | None = None) -> None:
    conn.execute(
        "UPDATE jobs SET status=?, status_note=?, updated_at=? WHERE id=?",
        (status, note, utcnow_iso(), job_id),
    )


def delete_job(conn: sqlite3.Connection, job_id: int) -> None:
    conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))


def list_jobs(conn: sqlite3.Connection, status: str | None = None, search: str = "") -> list[sqlite3.Row]:
    clauses, params = [], []
    if status:
        clauses.append("j.status=?")
        params.append(status)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append("(j.title LIKE ? ESCAPE '\\' OR j.company LIKE ? ESCAPE '\\')")
        params += [f"%{escaped}%"] * 2
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return conn.execute(
        f"""SELECT j.*, s.composite, s.coverage FROM jobs j
            LEFT JOIN scores s ON s.job_id = j.id {where}
            ORDER BY j.created_at DESC, j.id DESC""",
        params,
    ).fetchall()


def status_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {r["status"]: r["n"] for r in
            conn.execute("SELECT status, COUNT(*) AS n FROM jobs GROUP BY status")}


# -- scores -------------------------------------------------------------------

def save_score(
    conn: sqlite3.Connection, job_id: int, composite: float | None, coverage: float,
    dimensions: dict[str, Any], verdict: str, red_flags: list[str], model: str,
) -> None:
    conn.execute(
        """INSERT OR REPLACE INTO scores
           (job_id, composite, coverage, dimensions_json, verdict, red_flags_json, model, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (job_id, composite, coverage, to_json(dimensions), verdict, to_json(red_flags), model, utcnow_iso()),
    )


def get_score(conn: sqlite3.Connection, job_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM scores WHERE job_id=?", (job_id,)).fetchone()
    if row is None:
        return None
    return {**dict(row), "dimensions": from_json(row["dimensions_json"], {}),
            "red_flags": from_json(row["red_flags_json"], [])}


# -- drafts -------------------------------------------------------------------

def save_draft(
    conn: sqlite3.Connection, job_id: int, to_address: str, subject: str, body: str, notes: list[str],
) -> int:
    """One working draft per job: writing a new letter replaces the previous text."""
    now = utcnow_iso()
    conn.execute("DELETE FROM drafts WHERE job_id=? AND delivered_at IS NULL", (job_id,))
    cursor = conn.execute(
        """INSERT INTO drafts (job_id, to_address, subject, body, notes_json, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?)""",
        (job_id, to_address, subject, body, to_json(notes), now, now),
    )
    return int(cursor.lastrowid)


def update_draft(conn: sqlite3.Connection, draft_id: int, to_address: str, subject: str, body: str) -> None:
    conn.execute(
        "UPDATE drafts SET to_address=?, subject=?, body=?, updated_at=? WHERE id=?",
        (to_address, subject, body, utcnow_iso(), draft_id),
    )


def mark_delivered(conn: sqlite3.Connection, draft_id: int, via: str) -> None:
    conn.execute(
        "UPDATE drafts SET delivered_via=?, delivered_at=? WHERE id=?", (via, utcnow_iso(), draft_id)
    )


def _draft(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return None if row is None else {**dict(row), "notes": from_json(row["notes_json"], [])}


def get_draft(conn: sqlite3.Connection, draft_id: int) -> dict[str, Any] | None:
    return _draft(conn.execute("SELECT * FROM drafts WHERE id=?", (draft_id,)).fetchone())


def latest_draft(conn: sqlite3.Connection, job_id: int) -> dict[str, Any] | None:
    return _draft(conn.execute(
        "SELECT * FROM drafts WHERE job_id=? ORDER BY id DESC LIMIT 1", (job_id,)).fetchone())


# -- model calls --------------------------------------------------------------

def record_call(
    conn: sqlite3.Connection, *, job_id: int | None, kind: str, preset: str, model: str,
    prompt_tokens: int, completion_tokens: int, cost: float | None, ok: bool, error: str | None,
) -> int:
    cursor = conn.execute(
        """INSERT INTO llm_calls (job_id, kind, preset, model, prompt_tokens, completion_tokens,
                                  cost_estimate, ok, error, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (job_id, kind, preset, model, prompt_tokens, completion_tokens, cost, int(ok), error, utcnow_iso()),
    )
    return int(cursor.lastrowid)


def attach_calls(conn: sqlite3.Connection, call_ids: list[int], job_id: int) -> None:
    """Link calls made before the job existed (reading and extracting it)."""
    conn.executemany("UPDATE llm_calls SET job_id=? WHERE id=?", [(job_id, c) for c in call_ids])


def job_usage(conn: sqlite3.Connection, job_id: int) -> dict[str, Any]:
    """Tokens and estimated money for one job. `cost` is None if any call is unpriced."""
    row = conn.execute(
        """SELECT COUNT(*) AS calls,
                  COALESCE(SUM(prompt_tokens + completion_tokens), 0) AS tokens,
                  SUM(cost_estimate) AS cost,
                  SUM(CASE WHEN cost_estimate IS NULL AND prompt_tokens > 0 THEN 1 ELSE 0 END) AS unpriced
           FROM llm_calls WHERE job_id=?""",
        (job_id,),
    ).fetchone()
    return {"calls": row["calls"], "tokens": row["tokens"],
            "cost": None if row["unpriced"] or row["cost"] is None else row["cost"]}
