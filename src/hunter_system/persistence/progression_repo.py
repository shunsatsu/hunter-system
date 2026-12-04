"""Acesso SQL das tabelas de progressão. Sem regras de negócio: só leitura e escrita.

Quem decide QUANDO e QUANTO gravar é o ProgressionService. As funções de escrita
dos históricos usam `ON CONFLICT(op_id) DO NOTHING` e devolvem se gravaram — é
isso que torna as recompensas idempotentes.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass

from hunter_system.clock import iso_now
from hunter_system.domain.levels import LevelCurve


@dataclass(frozen=True)
class RewardRule:
    code: str
    version: int
    name: str
    kind: str
    xp: int
    attributes: dict[str, int]


@dataclass(frozen=True)
class Area:
    id: int
    code: str
    name: str


@dataclass(frozen=True)
class Discipline:
    id: int
    uuid: str
    area_id: int
    area_code: str
    area_name: str
    code: str
    name: str
    is_custom: bool


@dataclass(frozen=True)
class ActivityRow:
    id: int
    uuid: str
    occurred_on: str
    recorded_at: str
    rule_code: str
    rule_version: int
    rule_name: str
    rule_xp: int
    discipline_id: int | None
    discipline_uuid: str | None
    discipline_name: str | None
    title: str
    notes: str
    duration_min: int | None
    xp_awarded: int
    capped: bool
    reversed_at: str | None
    reversal_reason: str | None


@dataclass(frozen=True)
class XpEntry:
    id: int
    created_at: str
    amount: int
    discipline_name: str | None
    source_type: str
    reason: str


# ------------------------------------------------------------------ regras e curvas
def _rule(row: sqlite3.Row) -> RewardRule:
    return RewardRule(
        code=row["code"],
        version=row["version"],
        name=row["name"],
        kind=row["kind"],
        xp=row["xp"],
        attributes=json.loads(row["attributes"]),
    )


def active_rules(conn: sqlite3.Connection, kind: str | None = None) -> list[RewardRule]:
    sql = "SELECT code, version, name, kind, xp, attributes FROM reward_rule WHERE active = 1"
    params: tuple[object, ...] = ()
    if kind is not None:
        sql += " AND kind = ?"
        params = (kind,)
    return [_rule(r) for r in conn.execute(sql + " ORDER BY sort_order", params)]


def active_rule(conn: sqlite3.Connection, code: str) -> RewardRule | None:
    row = conn.execute(
        "SELECT code, version, name, kind, xp, attributes FROM reward_rule WHERE active = 1 AND code = ?",
        (code,),
    ).fetchone()
    return _rule(row) if row else None


def active_curve(conn: sqlite3.Connection, scope: str) -> LevelCurve:
    row = conn.execute(
        "SELECT base, exponent FROM level_curve WHERE active = 1 AND scope = ?", (scope,)
    ).fetchone()
    if row is None:
        raise LookupError(f"Nenhuma curva ativa para {scope!r}")
    return LevelCurve(base=row["base"], exponent=row["exponent"])


def get_setting(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM progression_setting WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO progression_setting (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


# ------------------------------------------------------------------ catálogo
def list_areas(conn: sqlite3.Connection) -> list[Area]:
    return [Area(r["id"], r["code"], r["name"]) for r in conn.execute("SELECT id, code, name FROM area ORDER BY sort_order")]


_DISCIPLINE_SQL = (
    "SELECT d.id, d.uuid, d.area_id, a.code AS area_code, a.name AS area_name, d.code, d.name, d.is_custom "
    "FROM discipline d JOIN area a ON a.id = d.area_id"
)


def _discipline(r: sqlite3.Row) -> Discipline:
    return Discipline(
        r["id"], r["uuid"], r["area_id"], r["area_code"], r["area_name"], r["code"], r["name"], bool(r["is_custom"])
    )


def list_disciplines(conn: sqlite3.Connection) -> list[Discipline]:
    return [_discipline(r) for r in conn.execute(_DISCIPLINE_SQL + " ORDER BY a.sort_order, d.id")]


def get_discipline(conn: sqlite3.Connection, discipline_id: int) -> Discipline | None:
    row = conn.execute(_DISCIPLINE_SQL + " WHERE d.id = ?", (discipline_id,)).fetchone()
    return _discipline(row) if row else None


def discipline_name_taken(conn: sqlite3.Connection, area_id: int, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM discipline WHERE area_id = ? AND lower(name) = lower(?)", (area_id, name)
    ).fetchone()
    return row is not None


def insert_discipline(conn: sqlite3.Connection, area_id: int, name: str) -> int:
    new_uuid = str(uuid.uuid4())
    cur = conn.execute(
        "INSERT INTO discipline (uuid, area_id, code, name, is_custom, created_at) VALUES (?, ?, ?, ?, 1, ?)",
        (new_uuid, area_id, f"custom-{new_uuid[:8]}", name, iso_now()),
    )
    return int(cur.lastrowid or 0)


# ------------------------------------------------------------------ personagem e Despertar
def get_character(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute("SELECT id, name, created_at, awakened_at FROM character WHERE id = 1").fetchone()


def upsert_character(conn: sqlite3.Connection, name: str, now: str) -> bool:
    """Cria o personagem ou atualiza o nome. Devolve True se criou."""
    if get_character(conn) is None:
        conn.execute(
            "INSERT INTO character (id, name, created_at, awakened_at) VALUES (1, ?, ?, ?)", (name, now, now)
        )
        return True
    conn.execute("UPDATE character SET name = ? WHERE id = 1", (name,))
    return False


def session_exists(conn: sqlite3.Connection, session_uuid: str) -> bool:
    return conn.execute("SELECT 1 FROM awakening_session WHERE uuid = ?", (session_uuid,)).fetchone() is not None


def insert_session(
    conn: sqlite3.Connection,
    *,
    session_uuid: str,
    completed_at: str,
    character_name: str,
    technologies: str,
    courses: str,
    projects: str,
    weekly_hours: int,
    weekly_days: int,
) -> int:
    cur = conn.execute(
        "INSERT INTO awakening_session (uuid, completed_at, character_name, technologies, courses, projects, "
        "weekly_hours, weekly_days) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (session_uuid, completed_at, character_name, technologies, courses, projects, weekly_hours, weekly_days),
    )
    return int(cur.lastrowid or 0)


def insert_interest(conn: sqlite3.Connection, session_id: int, area_id: int) -> None:
    conn.execute("INSERT INTO awakening_interest (session_id, area_id) VALUES (?, ?)", (session_id, area_id))


def insert_self_assessment(conn: sqlite3.Connection, session_id: int, discipline_id: int, level: int) -> None:
    conn.execute(
        "INSERT INTO self_assessment (session_id, discipline_id, level) VALUES (?, ?, ?)",
        (session_id, discipline_id, level),
    )


def insert_goal(conn: sqlite3.Connection, session_id: int, horizon: str, text: str) -> None:
    conn.execute(
        "INSERT INTO character_goal (session_id, horizon, text) VALUES (?, ?, ?)", (session_id, horizon, text)
    )


def latest_session(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM awakening_session ORDER BY id DESC LIMIT 1").fetchone()


def session_count(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM awakening_session").fetchone()[0])


def latest_goals(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    session = latest_session(conn)
    if session is None:
        return []
    order = "CASE horizon WHEN 'short' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"
    return [
        (r["horizon"], r["text"])
        for r in conn.execute(
            f"SELECT horizon, text FROM character_goal WHERE session_id = ? ORDER BY {order}, id", (session["id"],)
        )
    ]


def latest_self_assessment(conn: sqlite3.Connection) -> dict[int, int]:
    session = latest_session(conn)
    if session is None:
        return {}
    return {
        r["discipline_id"]: r["level"]
        for r in conn.execute("SELECT discipline_id, level FROM self_assessment WHERE session_id = ?", (session["id"],))
    }


# ------------------------------------------------------------------ atividades
_ACTIVITY_SQL = (
    "SELECT a.*, r.name AS rule_name, r.xp AS rule_xp, d.uuid AS discipline_uuid, d.name AS discipline_name "
    "FROM activity a "
    "JOIN reward_rule r ON r.code = a.rule_code AND r.version = a.rule_version "
    "LEFT JOIN discipline d ON d.id = a.discipline_id"
)


def _activity(r: sqlite3.Row) -> ActivityRow:
    return ActivityRow(
        id=r["id"],
        uuid=r["uuid"],
        occurred_on=r["occurred_on"],
        recorded_at=r["recorded_at"],
        rule_code=r["rule_code"],
        rule_version=r["rule_version"],
        rule_name=r["rule_name"],
        rule_xp=r["rule_xp"],
        discipline_id=r["discipline_id"],
        discipline_uuid=r["discipline_uuid"],
        discipline_name=r["discipline_name"],
        title=r["title"],
        notes=r["notes"],
        duration_min=r["duration_min"],
        xp_awarded=r["xp_awarded"],
        capped=bool(r["capped"]),
        reversed_at=r["reversed_at"],
        reversal_reason=r["reversal_reason"],
    )


def activity_by_uuid(conn: sqlite3.Connection, activity_uuid: str) -> ActivityRow | None:
    row = conn.execute(_ACTIVITY_SQL + " WHERE a.uuid = ?", (activity_uuid,)).fetchone()
    return _activity(row) if row else None


def list_activities(conn: sqlite3.Connection, limit: int) -> list[ActivityRow]:
    return [_activity(r) for r in conn.execute(_ACTIVITY_SQL + " ORDER BY a.id DESC LIMIT ?", (limit,))]


def insert_activity(
    conn: sqlite3.Connection,
    *,
    activity_uuid: str,
    occurred_on: str,
    recorded_at: str,
    rule: RewardRule,
    discipline_id: int | None,
    title: str,
    notes: str,
    duration_min: int | None,
    xp_awarded: int,
    capped: bool,
) -> int:
    cur = conn.execute(
        "INSERT INTO activity (uuid, occurred_on, recorded_at, rule_code, rule_version, discipline_id, title, "
        "notes, duration_min, xp_awarded, capped) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            activity_uuid, occurred_on, recorded_at, rule.code, rule.version, discipline_id, title, notes,
            duration_min, xp_awarded, int(capped),
        ),
    )
    return int(cur.lastrowid or 0)


def mark_reversed(conn: sqlite3.Connection, activity_id: int, at: str, reason: str) -> None:
    conn.execute(
        "UPDATE activity SET reversed_at = ?, reversal_reason = ? WHERE id = ?", (at, reason, activity_id)
    )


def manual_xp_on_day(conn: sqlite3.Connection, day: str) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(xp_awarded), 0) FROM activity WHERE occurred_on = ? AND reversed_at IS NULL", (day,)
    ).fetchone()
    return int(row[0])


def has_rewarded_activity(
    conn: sqlite3.Connection, *, day: str | None = None, discipline_id: int | None = None
) -> bool:
    sql = "SELECT 1 FROM activity WHERE reversed_at IS NULL AND xp_awarded > 0"
    params: list[object] = []
    if day is not None:
        sql += " AND occurred_on = ?"
        params.append(day)
    if discipline_id is not None:
        sql += " AND discipline_id = ?"
        params.append(discipline_id)
    return conn.execute(sql + " LIMIT 1", params).fetchone() is not None


# ------------------------------------------------------------------ históricos (append-only)
def insert_xp(
    conn: sqlite3.Connection,
    *,
    op_id: str,
    amount: int,
    discipline_id: int | None,
    source_type: str,
    source_ref: str,
    rule_code: str | None,
    rule_version: int | None,
    reason: str,
) -> bool:
    cur = conn.execute(
        "INSERT INTO xp_ledger (op_id, created_at, amount, discipline_id, source_type, source_ref, rule_code, "
        "rule_version, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(op_id) DO NOTHING",
        (op_id, iso_now(), amount, discipline_id, source_type, source_ref, rule_code, rule_version, reason),
    )
    return cur.rowcount == 1


def insert_attribute(
    conn: sqlite3.Connection,
    *,
    op_id: str,
    attribute: str,
    points: int,
    source_type: str,
    source_ref: str,
    rule_code: str | None,
    rule_version: int | None,
    reason: str,
) -> bool:
    cur = conn.execute(
        "INSERT INTO attribute_ledger (op_id, created_at, attribute, points, source_type, source_ref, rule_code, "
        "rule_version, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(op_id) DO NOTHING",
        (op_id, iso_now(), attribute, points, source_type, source_ref, rule_code, rule_version, reason),
    )
    return cur.rowcount == 1


def total_xp(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COALESCE(SUM(amount), 0) FROM xp_ledger").fetchone()[0])


def xp_by_discipline(conn: sqlite3.Connection) -> dict[int, int]:
    return {
        r[0]: int(r[1])
        for r in conn.execute(
            "SELECT discipline_id, SUM(amount) FROM xp_ledger WHERE discipline_id IS NOT NULL GROUP BY discipline_id"
        )
    }


def discipline_xp(conn: sqlite3.Connection, discipline_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM xp_ledger WHERE discipline_id = ?", (discipline_id,)
    ).fetchone()
    return int(row[0])


def attribute_points(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        r[0]: int(r[1])
        for r in conn.execute("SELECT attribute, SUM(points) FROM attribute_ledger GROUP BY attribute")
    }


def attribute_nets(conn: sqlite3.Connection, source_type: str, source_ref: str) -> dict[str, int]:
    return {
        r[0]: int(r[1])
        for r in conn.execute(
            "SELECT attribute, SUM(points) FROM attribute_ledger WHERE source_type = ? AND source_ref = ? "
            "GROUP BY attribute",
            (source_type, source_ref),
        )
    }


def attribute_row_count(conn: sqlite3.Connection, source_type: str, source_ref: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM attribute_ledger WHERE source_type = ? AND source_ref = ?", (source_type, source_ref)
    ).fetchone()
    return int(row[0])


def list_xp_entries(conn: sqlite3.Connection, limit: int) -> list[XpEntry]:
    return [
        XpEntry(r["id"], r["created_at"], r["amount"], r["discipline_name"], r["source_type"], r["reason"])
        for r in conn.execute(
            "SELECT x.id, x.created_at, x.amount, d.name AS discipline_name, x.source_type, x.reason "
            "FROM xp_ledger x LEFT JOIN discipline d ON d.id = x.discipline_id ORDER BY x.id DESC LIMIT ?",
            (limit,),
        )
    ]


# ------------------------------------------------------------------ rank
def current_rank(conn: sqlite3.Connection) -> str | None:
    row = conn.execute("SELECT rank FROM rank_history ORDER BY id DESC LIMIT 1").fetchone()
    return row[0] if row else None


def insert_rank(conn: sqlite3.Connection, rank: str, source: str, criteria: object) -> None:
    conn.execute(
        "INSERT INTO rank_history (rank, achieved_at, source, criteria) VALUES (?, ?, ?, ?)",
        (rank, iso_now(), source, json.dumps(criteria, ensure_ascii=False)),
    )
