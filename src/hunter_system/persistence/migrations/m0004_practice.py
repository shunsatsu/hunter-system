"""Migração 4: prática e gamificação — missões (diárias, principais, secundárias, especiais,
ocultas), Dungeons, Boss Challenges, projetos, anexos, cursos e certificações, conquistas,
títulos, inventário, equipamento e eventos.

Padrões (iguais às migrações anteriores):
- Históricos são append-only: `mission_event`, `mission_step`, desbloqueios de conquistas,
  títulos e itens (triggers bloqueiam UPDATE/DELETE).
- `mission` guarda o estado atual; cada mudança fica em `mission_event`.
- Nada de catálogo, missão, projeto, curso ou anexo é apagado.
- Conquistas, títulos, itens e eventos são catálogos em código (content/practice_seed.py);
  o banco guarda só o que foi obtido, com data.
"""

from __future__ import annotations

import json
import sqlite3

from hunter_system.clock import iso_now
from hunter_system.content.practice_seed import MISSIONS
from hunter_system.domain import missions as rules
from hunter_system.errors import MigrationError
from hunter_system.persistence.migrations.base import Migration

_KINDS = ", ".join(f"'{k}'" for k in rules.KINDS)
_STATES = ", ".join(f"'{s}'" for s in rules.STATES)
_COURSE_KINDS = ", ".join(f"'{k}'" for k in rules.COURSE_KINDS)
_COURSE_STATES = ", ".join(f"'{s}'" for s in rules.COURSE_STATES)
_PROJECT_STATES = ", ".join(f"'{s}'" for s in rules.PROJECT_STATES)
_SLOTS = ", ".join(f"'{s}'" for s in rules.SLOTS)

SQL = f"""
CREATE TABLE mission_template (
    id            INTEGER PRIMARY KEY,
    code          TEXT    NOT NULL UNIQUE,
    kind          TEXT    NOT NULL CHECK (kind IN ({_KINDS})),
    title         TEXT    NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 120),
    description   TEXT    NOT NULL CHECK (length(description) <= 2000),
    context       TEXT    NOT NULL CHECK (length(context) <= 2000),
    objective     TEXT    NOT NULL CHECK (length(objective) <= 2000),
    difficulty    INTEGER NOT NULL CHECK (difficulty BETWEEN 1 AND 5),
    discipline_id INTEGER REFERENCES discipline(id),
    skill_codes   TEXT    NOT NULL CHECK (json_valid(skill_codes)),
    steps         TEXT    NOT NULL CHECK (json_valid(steps)),
    resources     TEXT    NOT NULL CHECK (json_valid(resources)),
    completion    TEXT    NOT NULL CHECK (length(completion) <= 1000),
    reward_rule   TEXT    NOT NULL,
    reward_items  TEXT    NOT NULL CHECK (json_valid(reward_items)),
    requires      TEXT    NOT NULL CHECK (json_valid(requires)),
    unlock        TEXT    NOT NULL CHECK (json_valid(unlock)),
    daily_check   TEXT    NOT NULL CHECK (json_valid(daily_check)),
    origin        TEXT    NOT NULL CHECK (origin IN ('seed', 'user', 'ai')),
    active        INTEGER NOT NULL CHECK (active IN (0, 1)),
    created_at    TEXT    NOT NULL
) STRICT;

-- Uma instância por modelo e ciclo ('' = única; data ISO = diária). Recorrências criam
-- linhas novas e nunca sobrescrevem as anteriores.
CREATE TABLE mission (
    id                INTEGER PRIMARY KEY,
    uuid              TEXT    NOT NULL UNIQUE,
    template_id       INTEGER NOT NULL REFERENCES mission_template(id),
    cycle             TEXT    NOT NULL,
    state             TEXT    NOT NULL CHECK (state IN ({_STATES})),
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL,
    discovered_reason TEXT,
    report            TEXT    CHECK (report IS NULL OR json_valid(report)),
    activity_uuid     TEXT,
    UNIQUE (template_id, cycle)
) STRICT;
CREATE INDEX mission_state ON mission(state);

CREATE TABLE mission_event (
    id         INTEGER PRIMARY KEY,
    mission_id INTEGER NOT NULL REFERENCES mission(id),
    from_state TEXT,
    to_state   TEXT    NOT NULL,
    at         TEXT    NOT NULL,
    note       TEXT    NOT NULL CHECK (length(note) <= 500)
) STRICT;
CREATE INDEX mission_event_mission ON mission_event(mission_id);

CREATE TABLE mission_step (
    mission_id INTEGER NOT NULL REFERENCES mission(id),
    step_no    INTEGER NOT NULL CHECK (step_no >= 0),
    done_at    TEXT    NOT NULL,
    PRIMARY KEY (mission_id, step_no)
) STRICT;

CREATE TABLE project (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    name          TEXT    NOT NULL UNIQUE CHECK (length(trim(name)) BETWEEN 1 AND 120),
    description   TEXT    NOT NULL CHECK (length(description) <= 4000),
    technologies  TEXT    NOT NULL CHECK (length(technologies) <= 500),
    objectives    TEXT    NOT NULL CHECK (length(objectives) <= 2000),
    competencies  TEXT    NOT NULL CHECK (length(competencies) <= 1000),
    repository    TEXT    NOT NULL CHECK (length(repository) <= 500),
    documentation TEXT    NOT NULL CHECK (length(documentation) <= 500),
    state         TEXT    NOT NULL CHECK (state IN ({_PROJECT_STATES})),
    started_on    TEXT,
    finished_on   TEXT,
    created_at    TEXT    NOT NULL,
    updated_at    TEXT    NOT NULL
) STRICT;

CREATE TABLE project_step (
    id         INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES project(id),
    position   INTEGER NOT NULL,
    title      TEXT    NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
    done_at    TEXT
) STRICT;

CREATE TABLE project_skill (
    project_id INTEGER NOT NULL REFERENCES project(id),
    skill_id   INTEGER NOT NULL REFERENCES skill(id),
    PRIMARY KEY (project_id, skill_id)
) STRICT;

-- Anexos (ADR-0005): arquivo copiado para data/attachments, nomeado pelo SHA-256.
CREATE TABLE attachment (
    id            INTEGER PRIMARY KEY,
    sha256        TEXT    NOT NULL UNIQUE CHECK (length(sha256) = 64),
    original_name TEXT    NOT NULL CHECK (length(trim(original_name)) BETWEEN 1 AND 255),
    mime          TEXT    NOT NULL,
    size          INTEGER NOT NULL CHECK (size >= 0),
    rel_path      TEXT    NOT NULL UNIQUE,
    added_at      TEXT    NOT NULL
) STRICT;

CREATE TABLE attachment_link (
    id            INTEGER PRIMARY KEY,
    attachment_id INTEGER NOT NULL REFERENCES attachment(id),
    owner_type    TEXT    NOT NULL CHECK (owner_type IN ('mission', 'project', 'course')),
    owner_uuid    TEXT    NOT NULL,
    added_at      TEXT    NOT NULL,
    UNIQUE (attachment_id, owner_type, owner_uuid)
) STRICT;
CREATE INDEX attachment_link_owner ON attachment_link(owner_type, owner_uuid);

CREATE TABLE course (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    name          TEXT    NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 160),
    institution   TEXT    NOT NULL CHECK (length(institution) <= 160),
    platform      TEXT    NOT NULL CHECK (length(platform) <= 120),
    kind          TEXT    NOT NULL CHECK (kind IN ({_COURSE_KINDS})),
    discipline_id INTEGER REFERENCES discipline(id),
    started_on    TEXT,
    finished_on   TEXT,
    hours         INTEGER CHECK (hours IS NULL OR hours BETWEEN 1 AND 5000),
    state         TEXT    NOT NULL CHECK (state IN ({_COURSE_STATES})),
    link          TEXT    NOT NULL CHECK (length(link) <= 500),
    description   TEXT    NOT NULL CHECK (length(description) <= 2000),
    created_at    TEXT    NOT NULL,
    updated_at    TEXT    NOT NULL
) STRICT;

CREATE TABLE course_skill (
    course_id INTEGER NOT NULL REFERENCES course(id),
    skill_id  INTEGER NOT NULL REFERENCES skill(id),
    PRIMARY KEY (course_id, skill_id)
) STRICT;

CREATE TABLE achievement_unlock (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,
    unlocked_at TEXT NOT NULL,
    facts       TEXT NOT NULL CHECK (json_valid(facts))
) STRICT;

CREATE TABLE title_unlock (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,
    unlocked_at TEXT NOT NULL,
    facts       TEXT NOT NULL CHECK (json_valid(facts))
) STRICT;

CREATE TABLE inventory_item (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,
    obtained_at TEXT NOT NULL,
    source      TEXT NOT NULL CHECK (length(source) BETWEEN 1 AND 200)
) STRICT;

CREATE TABLE loadout (
    slot       TEXT PRIMARY KEY CHECK (slot IN ({_SLOTS})),
    code       TEXT,
    changed_at TEXT NOT NULL
) STRICT;

CREATE TABLE event_instance (
    id           INTEGER PRIMARY KEY,
    uuid         TEXT NOT NULL UNIQUE,
    code         TEXT NOT NULL,
    starts_on    TEXT NOT NULL,
    ends_on      TEXT NOT NULL,
    state        TEXT NOT NULL CHECK (state IN ('active', 'completed', 'expired')),
    completed_at TEXT,
    activity_uuid TEXT,
    UNIQUE (starts_on)
) STRICT;
"""

_APPEND_ONLY = ("mission_event", "mission_step", "achievement_unlock", "title_unlock", "inventory_item")
_NO_DELETE = ("mission_template", "mission", "project", "project_step", "attachment", "attachment_link",
              "course", "event_instance")

DEFAULT_SETTINGS = {
    "practice.daily_count": "3",
    "practice.hidden_enabled": "1",
    "practice.events_frequency": "weekly",
}


def up(conn: sqlite3.Connection) -> None:
    conn.executescript(SQL)
    for table in _APPEND_ONLY:
        conn.executescript(
            f"""
            CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END;
            CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END;
            """
        )
    for table in _NO_DELETE:
        conn.executescript(
            f"""
            CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} cannot be deleted'); END;
            """
        )
    # Missão concluída não volta atrás: só pode ser arquivada.
    conn.executescript(
        """
        CREATE TRIGGER mission_final_state BEFORE UPDATE OF state ON mission
        WHEN OLD.state IN ('completed', 'expired', 'cancelled') AND NEW.state <> 'archived'
        BEGIN SELECT RAISE(ABORT, 'mission is closed'); END;
        CREATE TRIGGER mission_archived BEFORE UPDATE ON mission
        WHEN OLD.state = 'archived'
        BEGIN SELECT RAISE(ABORT, 'mission is archived'); END;
        CREATE TRIGGER event_closed BEFORE UPDATE ON event_instance
        WHEN OLD.state <> 'active'
        BEGIN SELECT RAISE(ABORT, 'event is closed'); END;
        """
    )

    now = iso_now()
    disciplines = {r[0]: r[1] for r in conn.execute("SELECT code, id FROM discipline WHERE code IS NOT NULL")}
    skills = {r[0] for r in conn.execute("SELECT code FROM skill")}
    rules_available = {r[0] for r in conn.execute("SELECT code FROM reward_rule WHERE kind = 'activity'")}
    for m in MISSIONS:
        if m.discipline is not None and m.discipline not in disciplines:
            raise MigrationError(f"Disciplina da missão {m.code} não encontrada: {m.discipline}")
        missing = [s for s in m.skills if s not in skills]
        if missing:
            raise MigrationError(f"Habilidades da missão {m.code} não encontradas: {missing}")
        reward = m.reward or rules.DEFAULT_REWARD[m.kind]
        if reward not in rules_available:
            raise MigrationError(f"Regra de recompensa inexistente: {reward}")
        for spec in (m.requires, m.unlock, m.check):
            rules.parse_criteria([{"fact": f, "min": n} for f, n in spec])
        conn.execute(
            "INSERT INTO mission_template (code, kind, title, description, context, objective, difficulty,"
            " discipline_id, skill_codes, steps, resources, completion, reward_rule, reward_items, requires,"
            " unlock, daily_check, origin, active, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'seed', 1, ?)",
            (
                m.code, m.kind, m.title, m.description, m.context, m.objective, m.difficulty,
                disciplines.get(m.discipline) if m.discipline else None,
                _j(list(m.skills)), _j(list(m.steps)), _j(list(m.resources)), m.completion, reward,
                _j(list(m.items)), _crit(m.requires), _crit(m.unlock), _crit(m.check), now,
            ),
        )
    for key, value in DEFAULT_SETTINGS.items():
        conn.execute("INSERT OR IGNORE INTO progression_setting (key, value) VALUES (?, ?)", (key, value))
    for slot in rules.SLOTS:
        conn.execute("INSERT INTO loadout (slot, code, changed_at) VALUES (?, NULL, ?)", (slot, now))


def _j(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _crit(spec: tuple[tuple[str, int], ...]) -> str:
    return _j([{"fact": f, "min": n} for f, n in spec])


def validate(conn: sqlite3.Connection) -> None:
    templates = conn.execute("SELECT COUNT(*) FROM mission_template").fetchone()[0]
    if templates != len(MISSIONS):
        raise MigrationError(f"Modelos de missão incompletos: {templates}/{len(MISSIONS)}.")
    slots = conn.execute("SELECT COUNT(*) FROM loadout").fetchone()[0]
    if slots != len(rules.SLOTS):
        raise MigrationError("Equipamento incompleto.")


MIGRATION = Migration(version=4, name="practice", up=up, validate=validate)
