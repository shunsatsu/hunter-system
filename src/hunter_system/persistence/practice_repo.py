"""SQL da Fase 4: missões, projetos, anexos, cursos, coleção (conquistas, títulos, itens,
equipamento) e eventos — mais os "fatos" usados pelos critérios verificáveis."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any


# ------------------------------------------------------------------ linhas
@dataclass(frozen=True)
class TemplateRow:
    id: int
    code: str
    kind: str
    title: str
    description: str
    context: str
    objective: str
    difficulty: int
    discipline_id: int | None
    discipline_name: str | None
    skill_codes: tuple[str, ...]
    steps: tuple[str, ...]
    resources: tuple[str, ...]
    completion: str
    reward_rule: str
    reward_items: tuple[str, ...]
    requires: list[dict[str, Any]]
    unlock: list[dict[str, Any]]
    daily_check: list[dict[str, Any]]
    origin: str
    active: bool


@dataclass(frozen=True)
class MissionRow:
    id: int
    uuid: str
    template: TemplateRow
    cycle: str
    state: str
    created_at: str
    updated_at: str
    discovered_reason: str | None
    report: dict[str, Any] | None
    activity_uuid: str | None
    steps_done: frozenset[int]


@dataclass(frozen=True)
class MissionEventRow:
    from_state: str | None
    to_state: str
    at: str
    note: str


@dataclass(frozen=True)
class ProjectRow:
    id: int
    uuid: str
    name: str
    description: str
    technologies: str
    objectives: str
    competencies: str
    repository: str
    documentation: str
    state: str
    started_on: str | None
    finished_on: str | None
    created_at: str


@dataclass(frozen=True)
class ProjectStepRow:
    id: int
    position: int
    title: str
    done_at: str | None


@dataclass(frozen=True)
class AttachmentRow:
    id: int
    sha256: str
    original_name: str
    mime: str
    size: int
    rel_path: str
    added_at: str


@dataclass(frozen=True)
class CourseRow:
    id: int
    uuid: str
    name: str
    institution: str
    platform: str
    kind: str
    discipline_id: int | None
    discipline_name: str | None
    started_on: str | None
    finished_on: str | None
    hours: int | None
    state: str
    link: str
    description: str


@dataclass(frozen=True)
class UnlockRow:
    code: str
    at: str


@dataclass(frozen=True)
class EventRow:
    id: int
    uuid: str
    code: str
    starts_on: str
    ends_on: str
    state: str
    completed_at: str | None
    activity_uuid: str | None


def _loads(text: str | None) -> Any:
    return json.loads(text) if text else None


# ------------------------------------------------------------------ modelos de missão
def _template(r: sqlite3.Row) -> TemplateRow:
    return TemplateRow(
        r["id"], r["code"], r["kind"], r["title"], r["description"], r["context"], r["objective"], r["difficulty"],
        r["discipline_id"], r["discipline_name"], tuple(json.loads(r["skill_codes"])), tuple(json.loads(r["steps"])),
        tuple(json.loads(r["resources"])), r["completion"], r["reward_rule"], tuple(json.loads(r["reward_items"])),
        json.loads(r["requires"]), json.loads(r["unlock"]), json.loads(r["daily_check"]), r["origin"], bool(r["active"]),
    )


_TEMPLATE_SQL = (
    "SELECT t.*, d.name AS discipline_name FROM mission_template t"
    " LEFT JOIN discipline d ON d.id = t.discipline_id"
)


def list_templates(conn: sqlite3.Connection, *, active_only: bool = True) -> list[TemplateRow]:
    sql = _TEMPLATE_SQL + (" WHERE t.active = 1" if active_only else "") + " ORDER BY t.id"
    return [_template(r) for r in conn.execute(sql)]


def get_template(conn: sqlite3.Connection, template_id: int) -> TemplateRow | None:
    r = conn.execute(_TEMPLATE_SQL + " WHERE t.id = ?", (template_id,)).fetchone()
    return _template(r) if r else None


def template_title_taken(conn: sqlite3.Connection, title: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM mission_template WHERE lower(title) = lower(?)", (title.strip(),)
    ).fetchone() is not None


def insert_template(conn: sqlite3.Connection, **v: Any) -> int:
    return conn.execute(
        "INSERT INTO mission_template (code, kind, title, description, context, objective, difficulty,"
        " discipline_id, skill_codes, steps, resources, completion, reward_rule, reward_items, requires,"
        " unlock, daily_check, origin, active, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', '[]', '[]', '[]', ?, 1, ?)",
        (
            v["code"], v["kind"], v["title"], v["description"], v["context"], v["objective"], v["difficulty"],
            v["discipline_id"], json.dumps(v.get("skill_codes", []), ensure_ascii=False),
            json.dumps(v["steps"], ensure_ascii=False), json.dumps(v.get("resources", []), ensure_ascii=False),
            v["completion"], v["reward_rule"], v["origin"], v["created_at"],
        ),
    ).lastrowid


def set_template_active(conn: sqlite3.Connection, template_id: int, active: bool) -> None:
    conn.execute("UPDATE mission_template SET active = ? WHERE id = ?", (int(active), template_id))


# ------------------------------------------------------------------ missões
def _steps_done(conn: sqlite3.Connection, mission_ids: list[int]) -> dict[int, set[int]]:
    done: dict[int, set[int]] = {i: set() for i in mission_ids}
    if not mission_ids:
        return done
    marks = ",".join("?" * len(mission_ids))
    for r in conn.execute(f"SELECT mission_id, step_no FROM mission_step WHERE mission_id IN ({marks})", mission_ids):
        done[r[0]].add(r[1])
    return done


def list_missions(
    conn: sqlite3.Connection, *, kinds: tuple[str, ...] | None = None, states: tuple[str, ...] | None = None,
    limit: int = 500,
) -> list[MissionRow]:
    templates = {t.id: t for t in list_templates(conn, active_only=False)}
    sql = "SELECT m.* FROM mission m JOIN mission_template t ON t.id = m.template_id WHERE 1 = 1"
    args: list[Any] = []
    if kinds:
        sql += f" AND t.kind IN ({','.join('?' * len(kinds))})"
        args += list(kinds)
    if states:
        sql += f" AND m.state IN ({','.join('?' * len(states))})"
        args += list(states)
    sql += " ORDER BY m.id DESC LIMIT ?"
    rows = conn.execute(sql, (*args, limit)).fetchall()
    done = _steps_done(conn, [r["id"] for r in rows])
    return [_mission(r, templates[r["template_id"]], done[r["id"]]) for r in rows]


def _mission(r: sqlite3.Row, t: TemplateRow, done: set[int]) -> MissionRow:
    return MissionRow(
        r["id"], r["uuid"], t, r["cycle"], r["state"], r["created_at"], r["updated_at"], r["discovered_reason"],
        _loads(r["report"]), r["activity_uuid"], frozenset(done),
    )


def mission_by_uuid(conn: sqlite3.Connection, mission_uuid: str) -> MissionRow | None:
    r = conn.execute("SELECT * FROM mission WHERE uuid = ?", (mission_uuid,)).fetchone()
    if r is None:
        return None
    t = get_template(conn, r["template_id"])
    assert t is not None
    return _mission(r, t, _steps_done(conn, [r["id"]])[r["id"]])


def mission_for(conn: sqlite3.Connection, template_id: int, cycle: str) -> MissionRow | None:
    r = conn.execute("SELECT uuid FROM mission WHERE template_id = ? AND cycle = ?", (template_id, cycle)).fetchone()
    return mission_by_uuid(conn, r[0]) if r else None


def insert_mission(
    conn: sqlite3.Connection, *, mission_uuid: str, template_id: int, cycle: str, state: str, at: str,
    discovered_reason: str | None,
) -> bool:
    cur = conn.execute(
        "INSERT INTO mission (uuid, template_id, cycle, state, created_at, updated_at, discovered_reason)"
        " VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(template_id, cycle) DO NOTHING",
        (mission_uuid, template_id, cycle, state, at, at, discovered_reason),
    )
    if cur.rowcount != 1:
        return False
    mission_id = conn.execute("SELECT id FROM mission WHERE uuid = ?", (mission_uuid,)).fetchone()[0]
    insert_mission_event(conn, mission_id, None, state, at, discovered_reason or "")
    return True


def set_mission_state(
    conn: sqlite3.Connection, mission: MissionRow, new_state: str, at: str, note: str, *,
    report: dict[str, Any] | None = None, activity_uuid: str | None = None,
) -> None:
    conn.execute(
        "UPDATE mission SET state = ?, updated_at = ?, report = COALESCE(?, report),"
        " activity_uuid = COALESCE(?, activity_uuid) WHERE id = ?",
        (new_state, at, json.dumps(report, ensure_ascii=False) if report is not None else None, activity_uuid, mission.id),
    )
    insert_mission_event(conn, mission.id, mission.state, new_state, at, note)


def save_report(conn: sqlite3.Connection, mission: MissionRow, report: dict[str, Any], at: str, note: str) -> None:
    """Guarda a tentativa (ex.: Boss não aprovado) sem mudar o estado."""
    conn.execute(
        "UPDATE mission SET report = ?, updated_at = ? WHERE id = ?",
        (json.dumps(report, ensure_ascii=False), at, mission.id),
    )
    insert_mission_event(conn, mission.id, mission.state, mission.state, at, note)


def insert_mission_event(conn: sqlite3.Connection, mission_id: int, from_state: str | None, to_state: str, at: str, note: str) -> None:
    conn.execute(
        "INSERT INTO mission_event (mission_id, from_state, to_state, at, note) VALUES (?, ?, ?, ?, ?)",
        (mission_id, from_state, to_state, at, note[:500]),
    )


def mission_events(conn: sqlite3.Connection, mission_id: int) -> list[MissionEventRow]:
    return [
        MissionEventRow(r[0], r[1], r[2], r[3])
        for r in conn.execute(
            "SELECT from_state, to_state, at, note FROM mission_event WHERE mission_id = ? ORDER BY id", (mission_id,)
        )
    ]


def mark_step(conn: sqlite3.Connection, mission_id: int, step_no: int, at: str) -> bool:
    cur = conn.execute(
        "INSERT INTO mission_step (mission_id, step_no, done_at) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
        (mission_id, step_no, at),
    )
    return cur.rowcount == 1


def completed_counts(conn: sqlite3.Connection) -> tuple[Counter[str], set[str]]:
    """(missões concluídas por tipo, códigos de modelo concluídos) — inclui as arquivadas."""
    by_kind: Counter[str] = Counter()
    codes: set[str] = set()
    for r in conn.execute(
        "SELECT DISTINCT m.id, t.kind, t.code FROM mission m JOIN mission_template t ON t.id = m.template_id"
        " JOIN mission_event e ON e.mission_id = m.id AND e.to_state = 'completed'"
    ):
        by_kind[r[1]] += 1
        codes.add(r[2])
    return by_kind, codes


def completed_missions_between(conn: sqlite3.Connection) -> list[str]:
    """Datas (UTC ISO) de conclusão de missões."""
    return [r[0] for r in conn.execute("SELECT at FROM mission_event WHERE to_state = 'completed'")]


# ------------------------------------------------------------------ projetos
def _project(r: sqlite3.Row) -> ProjectRow:
    return ProjectRow(
        r["id"], r["uuid"], r["name"], r["description"], r["technologies"], r["objectives"], r["competencies"],
        r["repository"], r["documentation"], r["state"], r["started_on"], r["finished_on"], r["created_at"],
    )


def list_projects(conn: sqlite3.Connection) -> list[ProjectRow]:
    return [_project(r) for r in conn.execute("SELECT * FROM project ORDER BY state = 'archived', id DESC")]


def project_by_uuid(conn: sqlite3.Connection, project_uuid: str) -> ProjectRow | None:
    r = conn.execute("SELECT * FROM project WHERE uuid = ?", (project_uuid,)).fetchone()
    return _project(r) if r else None


def project_name_taken(conn: sqlite3.Connection, name: str, exclude_id: int | None = None) -> bool:
    return conn.execute(
        "SELECT 1 FROM project WHERE lower(name) = lower(?) AND id IS NOT ?", (name.strip(), exclude_id)
    ).fetchone() is not None


_PROJECT_FIELDS = ("name", "description", "technologies", "objectives", "competencies", "repository", "documentation")


def insert_project(conn: sqlite3.Connection, project_uuid: str, values: dict[str, str], state: str, started_on: str | None, at: str) -> int:
    return conn.execute(
        "INSERT INTO project (uuid, name, description, technologies, objectives, competencies, repository,"
        " documentation, state, started_on, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (project_uuid, *(values[f] for f in _PROJECT_FIELDS), state, started_on, at, at),
    ).lastrowid


def update_project(conn: sqlite3.Connection, project_id: int, values: dict[str, str], at: str) -> None:
    sets = ", ".join(f"{f} = ?" for f in _PROJECT_FIELDS)
    conn.execute(
        f"UPDATE project SET {sets}, updated_at = ? WHERE id = ?",
        (*(values[f] for f in _PROJECT_FIELDS), at, project_id),
    )


def set_project_state(conn: sqlite3.Connection, project_id: int, state: str, at: str, *, started_on: str | None = None,
                      finished_on: str | None = None) -> None:
    conn.execute(
        "UPDATE project SET state = ?, started_on = COALESCE(started_on, ?), finished_on = COALESCE(?, finished_on),"
        " updated_at = ? WHERE id = ?",
        (state, started_on, finished_on, at, project_id),
    )


def project_steps(conn: sqlite3.Connection, project_id: int) -> list[ProjectStepRow]:
    return [
        ProjectStepRow(r[0], r[1], r[2], r[3])
        for r in conn.execute(
            "SELECT id, position, title, done_at FROM project_step WHERE project_id = ? ORDER BY position, id", (project_id,)
        )
    ]


def insert_project_step(conn: sqlite3.Connection, project_id: int, title: str) -> None:
    pos = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM project_step WHERE project_id = ?", (project_id,)).fetchone()[0]
    conn.execute("INSERT INTO project_step (project_id, position, title) VALUES (?, ?, ?)", (project_id, pos, title))


def set_project_step_done(conn: sqlite3.Connection, step_id: int, project_id: int, done_at: str | None) -> bool:
    cur = conn.execute("UPDATE project_step SET done_at = ? WHERE id = ? AND project_id = ?", (done_at, step_id, project_id))
    return cur.rowcount == 1


def project_skill_ids(conn: sqlite3.Connection, project_id: int) -> list[int]:
    return [r[0] for r in conn.execute("SELECT skill_id FROM project_skill WHERE project_id = ?", (project_id,))]


def set_project_skills(conn: sqlite3.Connection, project_id: int, skill_ids: list[int]) -> None:
    for sid in skill_ids:
        conn.execute("INSERT OR IGNORE INTO project_skill (project_id, skill_id) VALUES (?, ?)", (project_id, sid))


# ------------------------------------------------------------------ anexos
def _attachment(r: sqlite3.Row) -> AttachmentRow:
    return AttachmentRow(r["id"], r["sha256"], r["original_name"], r["mime"], r["size"], r["rel_path"], r["added_at"])


def attachment_by_sha(conn: sqlite3.Connection, sha: str) -> AttachmentRow | None:
    r = conn.execute("SELECT * FROM attachment WHERE sha256 = ?", (sha,)).fetchone()
    return _attachment(r) if r else None


def insert_attachment(conn: sqlite3.Connection, *, sha: str, name: str, mime: str, size: int, rel_path: str, at: str) -> int:
    return conn.execute(
        "INSERT INTO attachment (sha256, original_name, mime, size, rel_path, added_at) VALUES (?, ?, ?, ?, ?, ?)",
        (sha, name, mime, size, rel_path, at),
    ).lastrowid


def link_attachment(conn: sqlite3.Connection, attachment_id: int, owner_type: str, owner_uuid: str, at: str) -> bool:
    cur = conn.execute(
        "INSERT INTO attachment_link (attachment_id, owner_type, owner_uuid, added_at) VALUES (?, ?, ?, ?)"
        " ON CONFLICT DO NOTHING",
        (attachment_id, owner_type, owner_uuid, at),
    )
    return cur.rowcount == 1


def attachments_for(conn: sqlite3.Connection, owner_type: str, owner_uuid: str) -> list[AttachmentRow]:
    return [
        _attachment(r)
        for r in conn.execute(
            "SELECT a.* FROM attachment a JOIN attachment_link l ON l.attachment_id = a.id"
            " WHERE l.owner_type = ? AND l.owner_uuid = ? ORDER BY l.id",
            (owner_type, owner_uuid),
        )
    ]


def list_attachments(conn: sqlite3.Connection) -> list[AttachmentRow]:
    return [_attachment(r) for r in conn.execute("SELECT * FROM attachment ORDER BY id")]


# ------------------------------------------------------------------ cursos
_COURSE_SQL = "SELECT c.*, d.name AS discipline_name FROM course c LEFT JOIN discipline d ON d.id = c.discipline_id"


def _course(r: sqlite3.Row) -> CourseRow:
    return CourseRow(
        r["id"], r["uuid"], r["name"], r["institution"], r["platform"], r["kind"], r["discipline_id"],
        r["discipline_name"], r["started_on"], r["finished_on"], r["hours"], r["state"], r["link"], r["description"],
    )


def list_courses(conn: sqlite3.Connection) -> list[CourseRow]:
    return [_course(r) for r in conn.execute(_COURSE_SQL + " ORDER BY c.id DESC")]


def course_by_uuid(conn: sqlite3.Connection, course_uuid: str) -> CourseRow | None:
    r = conn.execute(_COURSE_SQL + " WHERE c.uuid = ?", (course_uuid,)).fetchone()
    return _course(r) if r else None


_COURSE_FIELDS = ("name", "institution", "platform", "kind", "discipline_id", "started_on", "finished_on", "hours",
                  "state", "link", "description")


def insert_course(conn: sqlite3.Connection, course_uuid: str, values: dict[str, Any], at: str) -> int:
    return conn.execute(
        f"INSERT INTO course (uuid, {', '.join(_COURSE_FIELDS)}, created_at, updated_at)"
        f" VALUES (?, {', '.join('?' * len(_COURSE_FIELDS))}, ?, ?)",
        (course_uuid, *(values[f] for f in _COURSE_FIELDS), at, at),
    ).lastrowid


def update_course(conn: sqlite3.Connection, course_id: int, values: dict[str, Any], at: str) -> None:
    conn.execute(
        f"UPDATE course SET {', '.join(f'{f} = ?' for f in _COURSE_FIELDS)}, updated_at = ? WHERE id = ?",
        (*(values[f] for f in _COURSE_FIELDS), at, course_id),
    )


def course_skill_ids(conn: sqlite3.Connection, course_id: int) -> list[int]:
    return [r[0] for r in conn.execute("SELECT skill_id FROM course_skill WHERE course_id = ?", (course_id,))]


def set_course_skills(conn: sqlite3.Connection, course_id: int, skill_ids: list[int]) -> None:
    for sid in skill_ids:
        conn.execute("INSERT OR IGNORE INTO course_skill (course_id, skill_id) VALUES (?, ?)", (course_id, sid))


# ------------------------------------------------------------------ coleção
def unlocked(conn: sqlite3.Connection, table: str) -> list[UnlockRow]:
    if table not in ("achievement_unlock", "title_unlock"):
        raise ValueError(table)
    return [UnlockRow(r[0], r[1]) for r in conn.execute(f"SELECT code, unlocked_at FROM {table} ORDER BY id")]


def insert_unlock(conn: sqlite3.Connection, table: str, code: str, at: str, facts: dict[str, int]) -> bool:
    if table not in ("achievement_unlock", "title_unlock"):
        raise ValueError(table)
    cur = conn.execute(
        f"INSERT INTO {table} (code, unlocked_at, facts) VALUES (?, ?, ?) ON CONFLICT(code) DO NOTHING",
        (code, at, json.dumps(facts, ensure_ascii=False)),
    )
    return cur.rowcount == 1


def inventory(conn: sqlite3.Connection) -> list[tuple[str, str, str]]:
    return [(r[0], r[1], r[2]) for r in conn.execute("SELECT code, obtained_at, source FROM inventory_item ORDER BY id")]


def insert_item(conn: sqlite3.Connection, code: str, at: str, source: str) -> bool:
    cur = conn.execute(
        "INSERT INTO inventory_item (code, obtained_at, source) VALUES (?, ?, ?) ON CONFLICT(code) DO NOTHING",
        (code, at, source[:200]),
    )
    return cur.rowcount == 1


def loadout(conn: sqlite3.Connection) -> dict[str, str | None]:
    return {r[0]: r[1] for r in conn.execute("SELECT slot, code FROM loadout")}


def set_loadout(conn: sqlite3.Connection, slot: str, code: str | None, at: str) -> None:
    conn.execute("UPDATE loadout SET code = ?, changed_at = ? WHERE slot = ?", (code, at, slot))


# ------------------------------------------------------------------ eventos
def _event(r: sqlite3.Row) -> EventRow:
    return EventRow(r["id"], r["uuid"], r["code"], r["starts_on"], r["ends_on"], r["state"], r["completed_at"], r["activity_uuid"])


def list_events(conn: sqlite3.Connection, limit: int = 100) -> list[EventRow]:
    return [_event(r) for r in conn.execute("SELECT * FROM event_instance ORDER BY starts_on DESC LIMIT ?", (limit,))]


def event_by_uuid(conn: sqlite3.Connection, event_uuid: str) -> EventRow | None:
    r = conn.execute("SELECT * FROM event_instance WHERE uuid = ?", (event_uuid,)).fetchone()
    return _event(r) if r else None


def insert_event(conn: sqlite3.Connection, *, event_uuid: str, code: str, starts_on: str, ends_on: str) -> bool:
    cur = conn.execute(
        "INSERT INTO event_instance (uuid, code, starts_on, ends_on, state) VALUES (?, ?, ?, ?, 'active')"
        " ON CONFLICT(starts_on) DO NOTHING",
        (event_uuid, code, starts_on, ends_on),
    )
    return cur.rowcount == 1


def close_event(conn: sqlite3.Connection, event_id: int, state: str, at: str | None, activity_uuid: str | None) -> None:
    conn.execute(
        "UPDATE event_instance SET state = ?, completed_at = ?, activity_uuid = ? WHERE id = ?",
        (state, at, activity_uuid, event_id),
    )


# ------------------------------------------------------------------ fatos
def local_day(iso_utc: str) -> date:
    return datetime.fromisoformat(iso_utc).astimezone().date()


def activity_rows(conn: sqlite3.Connection) -> list[tuple[str, str | None, int | None]]:
    """(dia, código da disciplina, id da área) das atividades válidas."""
    return [
        (r[0], r[1], r[2])
        for r in conn.execute(
            "SELECT a.occurred_on, d.code, d.area_id FROM activity a LEFT JOIN discipline d ON d.id = a.discipline_id"
            " WHERE a.reversed_at IS NULL"
        )
    ]


def attempt_days(conn: sqlite3.Connection, kind: str, *, passed_only: bool) -> list[str]:
    sql = "SELECT finished_on FROM attempt WHERE kind = ?" + (" AND passed = 1" if passed_only else "")
    return [r[0] for r in conn.execute(sql, (kind,))]


def studied_days(conn: sqlite3.Connection) -> list[date]:
    return [local_day(r[0]) for r in conn.execute("SELECT at FROM content_event WHERE event = 'studied'")]


def evidence_rows(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    """(dia, tipo) das evidências ativas registradas pelo usuário ou pelo exame (sem as de questionário)."""
    return [
        (r[0], r[1])
        for r in conn.execute("SELECT occurred_on, kind FROM evidence WHERE reversed_at IS NULL AND kind <> 'quiz'")
    ]


def tracks_completed(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM track t WHERE EXISTS (SELECT 1 FROM content c WHERE c.track_id = t.id)"
        " AND NOT EXISTS (SELECT 1 FROM content c WHERE c.track_id = t.id AND NOT EXISTS"
        " (SELECT 1 FROM content_event e WHERE e.content_id = c.id AND e.event = 'studied'))"
    ).fetchone()
    return int(row[0])


def project_counts(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM project WHERE finished_on IS NOT NULL").fetchone()[0])


def course_counts(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """(cursos concluídos, certificações oficiais, certificados/credenciais)."""
    rows = conn.execute("SELECT kind FROM course WHERE state = 'completed'").fetchall()
    kinds = [r[0] for r in rows]
    return len(kinds), kinds.count("official_certification"), sum(1 for k in kinds if k != "free_course")


def events_completed(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM event_instance WHERE state = 'completed'").fetchone()[0])
