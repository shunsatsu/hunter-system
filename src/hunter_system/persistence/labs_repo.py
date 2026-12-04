"""Acesso à tabela `lab_attempt` (append-only)."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class LabAttemptRow:
    uuid: str
    lab_key: str
    kind: str
    passed: bool
    score: int
    total: int
    finished_on: date
    finished_at: str


def _row(r: sqlite3.Row) -> LabAttemptRow:
    return LabAttemptRow(
        uuid=r["uuid"], lab_key=r["lab_key"], kind=r["kind"], passed=bool(r["passed"]), score=r["score"],
        total=r["total"], finished_on=date.fromisoformat(r["finished_on"]), finished_at=r["finished_at"],
    )


_COLS = "uuid, lab_key, kind, passed, score, total, finished_on, finished_at"


def attempt_by_uuid(conn: sqlite3.Connection, attempt_uuid: str) -> LabAttemptRow | None:
    r = conn.execute(f"SELECT {_COLS} FROM lab_attempt WHERE uuid = ?", (attempt_uuid,)).fetchone()
    return _row(r) if r else None


def attempts(conn: sqlite3.Connection, lab_key: str | None = None) -> list[LabAttemptRow]:
    """Tentativas em ordem cronológica (todas, ou de um laboratório)."""
    if lab_key is None:
        rows = conn.execute(f"SELECT {_COLS} FROM lab_attempt ORDER BY finished_at, id").fetchall()
    else:
        rows = conn.execute(
            f"SELECT {_COLS} FROM lab_attempt WHERE lab_key = ? ORDER BY finished_at, id", (lab_key,)
        ).fetchall()
    return [_row(r) for r in rows]


def insert_attempt(
    conn: sqlite3.Connection, *, attempt_uuid: str, lab_key: str, kind: str, discipline_id: int | None,
    skill_id: int | None, passed: bool, score: int, total: int, submission: dict, feedback: dict,
    finished_on: str, finished_at: str,
) -> None:
    conn.execute(
        "INSERT INTO lab_attempt (uuid, lab_key, kind, discipline_id, skill_id, passed, score, total, submission,"
        " feedback, finished_on, finished_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (attempt_uuid, lab_key, kind, discipline_id, skill_id, int(passed), score, total,
         json.dumps(submission, ensure_ascii=False), json.dumps(feedback, ensure_ascii=False), finished_on, finished_at),
    )
