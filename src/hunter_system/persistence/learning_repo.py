"""Acesso SQL das tabelas de aprendizagem (migração 3). Sem regras de negócio.

Quem decide o que gravar são os serviços de habilidades, estudo e Reavaliação.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date


# ------------------------------------------------------------------ linhas
@dataclass(frozen=True)
class SkillRow:
    id: int
    uuid: str
    discipline_id: int
    discipline_name: str
    area_id: int
    area_name: str
    code: str
    name: str
    category: str
    difficulty: int
    description: str
    challenge: str
    sort_order: int
    is_custom: bool


@dataclass(frozen=True)
class EvidenceRow:
    id: int
    uuid: str
    skill_id: int
    kind: str
    level: int
    source: str
    source_ref: str
    description: str
    link: str
    occurred_on: str
    recorded_at: str
    reversed_at: str | None
    reversal_reason: str | None

    @property
    def active(self) -> bool:
        return self.reversed_at is None


@dataclass(frozen=True)
class QuestionRow:
    id: int
    uuid: str
    skill_id: int
    prompt: str
    options: tuple[str, ...]
    correct_index: int
    explanation: str
    is_custom: bool


@dataclass(frozen=True)
class TrackRow:
    id: int
    uuid: str
    name: str
    description: str
    discipline_id: int | None
    discipline_name: str | None
    is_custom: bool


@dataclass(frozen=True)
class ContentRow:
    id: int
    uuid: str
    track_id: int | None
    discipline_id: int
    discipline_name: str
    skill_id: int | None
    skill_name: str | None
    title: str
    kind: str
    link: str
    position: int
    is_custom: bool
    started_at: str | None
    studied_at: str | None


@dataclass(frozen=True)
class AttemptRow:
    id: int
    uuid: str
    kind: str
    skill_id: int | None
    finished_at: str
    finished_on: str
    total: int
    correct: int
    passed: bool


@dataclass(frozen=True)
class GapNoteRow:
    id: int
    uuid: str
    discipline_id: int | None
    skill_id: int | None
    text: str
    created_at: str
    closed_at: str | None


@dataclass(frozen=True)
class ReevaluationRow:
    id: int
    uuid: str
    target_rank: str
    started_at: str
    plan: dict
    finished_at: str | None
    theory_correct: int | None
    theory_total: int | None
    challenges_done: int | None
    challenges_total: int | None
    passed: bool | None
    result: dict | None


# ------------------------------------------------------------------ habilidades
_SKILL_SELECT = """
SELECT s.*, d.name AS discipline_name, a.id AS area_id, a.name AS area_name
FROM skill s JOIN discipline d ON d.id = s.discipline_id JOIN area a ON a.id = d.area_id
"""


def _skill(r: sqlite3.Row) -> SkillRow:
    return SkillRow(
        r["id"], r["uuid"], r["discipline_id"], r["discipline_name"], r["area_id"], r["area_name"], r["code"],
        r["name"], r["category"], r["difficulty"], r["description"], r["challenge"], r["sort_order"], bool(r["is_custom"]),
    )


def list_skills(conn: sqlite3.Connection, discipline_id: int | None = None) -> list[SkillRow]:
    if discipline_id is None:
        rows = conn.execute(_SKILL_SELECT + " ORDER BY d.id, s.sort_order, s.id")
    else:
        rows = conn.execute(_SKILL_SELECT + " WHERE s.discipline_id = ? ORDER BY s.sort_order, s.id", (discipline_id,))
    return [_skill(r) for r in rows]


def get_skill(conn: sqlite3.Connection, skill_id: int) -> SkillRow | None:
    r = conn.execute(_SKILL_SELECT + " WHERE s.id = ?", (skill_id,)).fetchone()
    return _skill(r) if r else None


def skill_name_taken(conn: sqlite3.Connection, discipline_id: int, name: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM skill WHERE discipline_id = ? AND lower(name) = lower(?)", (discipline_id, name)
        ).fetchone()
        is not None
    )


def insert_skill(
    conn: sqlite3.Connection, *, discipline_id: int, name: str, category: str, difficulty: int,
    description: str, challenge: str, now: str,
) -> int:
    skill_uuid = str(uuid.uuid4())
    order = conn.execute(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 FROM skill WHERE discipline_id = ?", (discipline_id,)
    ).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO skill (uuid, discipline_id, code, name, category, difficulty, description, challenge,"
        " sort_order, is_custom, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
        (skill_uuid, discipline_id, f"custom.{skill_uuid}", name, category, difficulty, description, challenge, order, now),
    )
    return int(cur.lastrowid)


def prerequisites(conn: sqlite3.Connection) -> dict[int, list[list[int]]]:
    """habilidade → grupos de pré-requisitos (listas de ids)."""
    groups: dict[int, dict[int, list[int]]] = defaultdict(dict)
    for r in conn.execute("SELECT skill_id, group_no, requires_id FROM skill_prerequisite ORDER BY skill_id, group_no"):
        groups[r["skill_id"]].setdefault(r["group_no"], []).append(r["requires_id"])
    result: dict[int, list[list[int]]] = {s.id: [] for s in list_skills(conn)}
    for skill_id, by_group in groups.items():
        result[skill_id] = [by_group[g] for g in sorted(by_group)]
    return result


def insert_prerequisite(conn: sqlite3.Connection, skill_id: int, group_no: int, requires_id: int) -> None:
    conn.execute(
        "INSERT INTO skill_prerequisite (skill_id, group_no, requires_id) VALUES (?, ?, ?)", (skill_id, group_no, requires_id)
    )


# ------------------------------------------------------------------ evidências
def _evidence(r: sqlite3.Row) -> EvidenceRow:
    return EvidenceRow(
        r["id"], r["uuid"], r["skill_id"], r["kind"], r["level"], r["source"], r["source_ref"], r["description"],
        r["link"], r["occurred_on"], r["recorded_at"], r["reversed_at"], r["reversal_reason"],
    )


def list_evidence(conn: sqlite3.Connection, skill_id: int | None = None) -> list[EvidenceRow]:
    if skill_id is None:
        rows = conn.execute("SELECT * FROM evidence ORDER BY id")
    else:
        rows = conn.execute("SELECT * FROM evidence WHERE skill_id = ? ORDER BY id DESC", (skill_id,))
    return [_evidence(r) for r in rows]


def evidence_by_uuid(conn: sqlite3.Connection, evidence_uuid: str) -> EvidenceRow | None:
    r = conn.execute("SELECT * FROM evidence WHERE uuid = ?", (evidence_uuid,)).fetchone()
    return _evidence(r) if r else None


def insert_evidence(
    conn: sqlite3.Connection, *, evidence_uuid: str, skill_id: int, kind: str, level: int, source: str,
    source_ref: str, description: str, link: str, occurred_on: str, recorded_at: str,
) -> bool:
    cur = conn.execute(
        "INSERT INTO evidence (uuid, skill_id, kind, level, source, source_ref, description, link, occurred_on, recorded_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(uuid) DO NOTHING",
        (evidence_uuid, skill_id, kind, level, source, source_ref, description, link, occurred_on, recorded_at),
    )
    return cur.rowcount == 1


def reverse_evidence(conn: sqlite3.Connection, evidence_id: int, at: str, reason: str) -> None:
    conn.execute("UPDATE evidence SET reversed_at = ?, reversal_reason = ? WHERE id = ?", (at, reason, evidence_id))


# ------------------------------------------------------------------ trilhas e conteúdos
def list_tracks(conn: sqlite3.Connection) -> list[TrackRow]:
    rows = conn.execute(
        "SELECT t.*, d.name AS discipline_name FROM track t LEFT JOIN discipline d ON d.id = t.discipline_id"
        " ORDER BY t.is_custom, t.id"
    )
    return [
        TrackRow(r["id"], r["uuid"], r["name"], r["description"], r["discipline_id"], r["discipline_name"], bool(r["is_custom"]))
        for r in rows
    ]


def track_name_taken(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute("SELECT 1 FROM track WHERE lower(name) = lower(?)", (name,)).fetchone() is not None


def get_track(conn: sqlite3.Connection, track_id: int) -> TrackRow | None:
    return next((t for t in list_tracks(conn) if t.id == track_id), None)


def insert_track(conn: sqlite3.Connection, *, name: str, description: str, discipline_id: int | None, now: str) -> int:
    cur = conn.execute(
        "INSERT INTO track (uuid, name, description, discipline_id, is_custom, created_at) VALUES (?, ?, ?, ?, 1, ?)",
        (str(uuid.uuid4()), name, description, discipline_id, now),
    )
    return int(cur.lastrowid)


_CONTENT_SELECT = """
SELECT c.*, d.name AS discipline_name, s.name AS skill_name,
       (SELECT at FROM content_event e WHERE e.content_id = c.id AND e.event = 'started') AS started_at,
       (SELECT at FROM content_event e WHERE e.content_id = c.id AND e.event = 'studied') AS studied_at
FROM content c JOIN discipline d ON d.id = c.discipline_id LEFT JOIN skill s ON s.id = c.skill_id
"""


def _content(r: sqlite3.Row) -> ContentRow:
    return ContentRow(
        r["id"], r["uuid"], r["track_id"], r["discipline_id"], r["discipline_name"], r["skill_id"], r["skill_name"],
        r["title"], r["kind"], r["link"], r["position"], bool(r["is_custom"]), r["started_at"], r["studied_at"],
    )


def list_contents(conn: sqlite3.Connection, *, track_id: int | None = None, skill_id: int | None = None) -> list[ContentRow]:
    if track_id is not None:
        rows = conn.execute(_CONTENT_SELECT + " WHERE c.track_id = ? ORDER BY c.position, c.id", (track_id,))
    elif skill_id is not None:
        rows = conn.execute(_CONTENT_SELECT + " WHERE c.skill_id = ? ORDER BY c.id", (skill_id,))
    else:
        rows = conn.execute(_CONTENT_SELECT + " ORDER BY c.id")
    return [_content(r) for r in rows]


def content_by_uuid(conn: sqlite3.Connection, content_uuid: str) -> ContentRow | None:
    r = conn.execute(_CONTENT_SELECT + " WHERE c.uuid = ?", (content_uuid,)).fetchone()
    return _content(r) if r else None


def insert_content(
    conn: sqlite3.Connection, *, track_id: int | None, discipline_id: int, skill_id: int | None,
    title: str, kind: str, link: str, now: str,
) -> int:
    position = conn.execute(
        "SELECT COALESCE(MAX(position), -1) + 1 FROM content WHERE track_id IS ?", (track_id,)
    ).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO content (uuid, track_id, discipline_id, skill_id, title, kind, link, position, is_custom, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
        (str(uuid.uuid4()), track_id, discipline_id, skill_id, title, kind, link, position, now),
    )
    return int(cur.lastrowid)


def insert_content_event(conn: sqlite3.Connection, content_id: int, event: str, at: str) -> bool:
    cur = conn.execute(
        "INSERT INTO content_event (content_id, event, at) VALUES (?, ?, ?) ON CONFLICT(content_id, event) DO NOTHING",
        (content_id, event, at),
    )
    return cur.rowcount == 1


def skills_with_study(conn: sqlite3.Connection) -> set[int]:
    """Habilidades com algum conteúdo iniciado/estudado ou questionário tentado."""
    rows = conn.execute(
        "SELECT DISTINCT c.skill_id FROM content c JOIN content_event e ON e.content_id = c.id WHERE c.skill_id IS NOT NULL"
        " UNION SELECT DISTINCT skill_id FROM attempt WHERE kind = 'quiz'"
    )
    return {r[0] for r in rows}


# ------------------------------------------------------------------ perguntas e tentativas
def _question(r: sqlite3.Row) -> QuestionRow:
    return QuestionRow(
        r["id"], r["uuid"], r["skill_id"], r["prompt"], tuple(json.loads(r["options"])), r["correct_index"],
        r["explanation"], bool(r["is_custom"]),
    )


def list_questions(conn: sqlite3.Connection, skill_id: int | None = None) -> list[QuestionRow]:
    if skill_id is None:
        rows = conn.execute("SELECT * FROM question ORDER BY id")
    else:
        rows = conn.execute("SELECT * FROM question WHERE skill_id = ? ORDER BY id", (skill_id,))
    return [_question(r) for r in rows]


def questions_by_ids(conn: sqlite3.Connection, ids: list[int]) -> dict[int, QuestionRow]:
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {q.id: q for q in (_question(r) for r in conn.execute(f"SELECT * FROM question WHERE id IN ({marks})", ids))}


def question_counts(conn: sqlite3.Connection) -> dict[int, int]:
    return {r[0]: r[1] for r in conn.execute("SELECT skill_id, COUNT(*) FROM question GROUP BY skill_id")}


def insert_question(
    conn: sqlite3.Connection, *, skill_id: int, prompt: str, options: list[str], correct_index: int, explanation: str, now: str
) -> int:
    cur = conn.execute(
        "INSERT INTO question (uuid, skill_id, prompt, options, correct_index, explanation, is_custom, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, 1, ?)",
        (str(uuid.uuid4()), skill_id, prompt, json.dumps(options, ensure_ascii=False), correct_index, explanation, now),
    )
    return int(cur.lastrowid)


def attempt_by_uuid(conn: sqlite3.Connection, attempt_uuid: str) -> AttemptRow | None:
    r = conn.execute("SELECT * FROM attempt WHERE uuid = ?", (attempt_uuid,)).fetchone()
    return _attempt(r) if r else None


def _attempt(r: sqlite3.Row) -> AttemptRow:
    return AttemptRow(
        r["id"], r["uuid"], r["kind"], r["skill_id"], r["finished_at"], r["finished_on"], r["total"], r["correct"],
        bool(r["passed"]),
    )


def insert_attempt(
    conn: sqlite3.Connection, *, attempt_uuid: str, kind: str, skill_id: int | None, finished_at: str,
    finished_on: str, total: int, correct: int, passed: bool,
) -> int:
    cur = conn.execute(
        "INSERT INTO attempt (uuid, kind, skill_id, finished_at, finished_on, total, correct, passed)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (attempt_uuid, kind, skill_id, finished_at, finished_on, total, correct, int(passed)),
    )
    return int(cur.lastrowid)


def insert_answer(
    conn: sqlite3.Connection, *, attempt_id: int, question_id: int, chosen_index: int, correct: bool, answered_on: str
) -> None:
    conn.execute(
        "INSERT INTO answer (attempt_id, question_id, chosen_index, correct, answered_on) VALUES (?, ?, ?, ?, ?)",
        (attempt_id, question_id, chosen_index, int(correct), answered_on),
    )


def answer_history(conn: sqlite3.Connection) -> dict[int, list[tuple[date, bool]]]:
    """pergunta → respostas em ordem cronológica (data, acertou)."""
    history: dict[int, list[tuple[date, bool]]] = defaultdict(list)
    for r in conn.execute("SELECT question_id, answered_on, correct FROM answer ORDER BY id"):
        history[r["question_id"]].append((date.fromisoformat(r["answered_on"]), bool(r["correct"])))
    return dict(history)


def list_attempts(conn: sqlite3.Connection, *, kind: str | None = None, skill_id: int | None = None, limit: int = 50) -> list[AttemptRow]:
    sql = "SELECT * FROM attempt WHERE 1 = 1"
    args: list[object] = []
    if kind is not None:
        sql += " AND kind = ?"
        args.append(kind)
    if skill_id is not None:
        sql += " AND skill_id = ?"
        args.append(skill_id)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    return [_attempt(r) for r in conn.execute(sql, args)]


def latest_quiz_ratio(conn: sqlite3.Connection) -> dict[int, float]:
    rows = conn.execute(
        "SELECT skill_id, correct, total FROM attempt a WHERE kind = 'quiz'"
        " AND id = (SELECT MAX(id) FROM attempt b WHERE b.kind = 'quiz' AND b.skill_id = a.skill_id)"
    )
    return {r["skill_id"]: r["correct"] / r["total"] for r in rows}


def skills_answered_since(conn: sqlite3.Connection, since_iso: str, kinds: tuple[str, ...] = ("quiz", "review")) -> set[int]:
    marks = ",".join("?" * len(kinds))
    rows = conn.execute(
        f"SELECT DISTINCT q.skill_id FROM answer an JOIN attempt a ON a.id = an.attempt_id"
        f" JOIN question q ON q.id = an.question_id WHERE a.finished_at >= ? AND a.kind IN ({marks})",
        (since_iso, *kinds),
    )
    return {r[0] for r in rows}


def last_review_by_skill(conn: sqlite3.Connection) -> dict[int, str]:
    """habilidade → data/hora da última revisão (para "conteúdo revisado")."""
    rows = conn.execute(
        "SELECT q.skill_id, MAX(a.finished_at) FROM answer an JOIN attempt a ON a.id = an.attempt_id"
        " JOIN question q ON q.id = an.question_id WHERE a.kind = 'review' GROUP BY q.skill_id"
    )
    return {r[0]: r[1] for r in rows}


# ------------------------------------------------------------------ lacunas registradas
def list_gap_notes(conn: sqlite3.Connection, *, open_only: bool = True) -> list[GapNoteRow]:
    sql = "SELECT * FROM gap_note" + (" WHERE closed_at IS NULL" if open_only else "") + " ORDER BY id DESC"
    return [
        GapNoteRow(r["id"], r["uuid"], r["discipline_id"], r["skill_id"], r["text"], r["created_at"], r["closed_at"])
        for r in conn.execute(sql)
    ]


def gap_note_by_uuid(conn: sqlite3.Connection, note_uuid: str) -> GapNoteRow | None:
    return next((g for g in list_gap_notes(conn, open_only=False) if g.uuid == note_uuid), None)


def insert_gap_note(
    conn: sqlite3.Connection, *, note_uuid: str, discipline_id: int | None, skill_id: int | None, text: str, now: str
) -> bool:
    cur = conn.execute(
        "INSERT INTO gap_note (uuid, discipline_id, skill_id, text, created_at) VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT(uuid) DO NOTHING",
        (note_uuid, discipline_id, skill_id, text, now),
    )
    return cur.rowcount == 1


def close_gap_note(conn: sqlite3.Connection, note_id: int, at: str, reason: str) -> None:
    conn.execute("UPDATE gap_note SET closed_at = ?, close_reason = ? WHERE id = ?", (at, reason, note_id))


# ------------------------------------------------------------------ Reavaliação
def _reevaluation(r: sqlite3.Row) -> ReevaluationRow:
    return ReevaluationRow(
        r["id"], r["uuid"], r["target_rank"], r["started_at"], json.loads(r["plan"]), r["finished_at"],
        r["theory_correct"], r["theory_total"], r["challenges_done"], r["challenges_total"],
        None if r["passed"] is None else bool(r["passed"]), json.loads(r["result"]) if r["result"] else None,
    )


def insert_reevaluation(conn: sqlite3.Connection, *, reeval_uuid: str, target_rank: str, started_at: str, plan: dict) -> None:
    conn.execute(
        "INSERT INTO reevaluation (uuid, target_rank, started_at, plan) VALUES (?, ?, ?, ?)",
        (reeval_uuid, target_rank, started_at, json.dumps(plan)),
    )


def reevaluation_by_uuid(conn: sqlite3.Connection, reeval_uuid: str) -> ReevaluationRow | None:
    r = conn.execute("SELECT * FROM reevaluation WHERE uuid = ?", (reeval_uuid,)).fetchone()
    return _reevaluation(r) if r else None


def finish_reevaluation(
    conn: sqlite3.Connection, *, reeval_id: int, finished_at: str, theory_correct: int, theory_total: int,
    challenges_done: int, challenges_total: int, passed: bool, result: dict,
) -> None:
    conn.execute(
        "UPDATE reevaluation SET finished_at = ?, theory_correct = ?, theory_total = ?, challenges_done = ?,"
        " challenges_total = ?, passed = ?, result = ? WHERE id = ?",
        (finished_at, theory_correct, theory_total, challenges_done, challenges_total, int(passed), json.dumps(result), reeval_id),
    )


def list_reevaluations(conn: sqlite3.Connection, limit: int = 20) -> list[ReevaluationRow]:
    return [_reevaluation(r) for r in conn.execute("SELECT * FROM reevaluation ORDER BY id DESC LIMIT ?", (limit,))]


def last_finished_reevaluation(conn: sqlite3.Connection, target_rank: str) -> ReevaluationRow | None:
    r = conn.execute(
        "SELECT * FROM reevaluation WHERE target_rank = ? AND finished_at IS NOT NULL ORDER BY id DESC LIMIT 1",
        (target_rank,),
    ).fetchone()
    return _reevaluation(r) if r else None
