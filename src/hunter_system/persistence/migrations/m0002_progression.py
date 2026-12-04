"""Migração 2: personagem, Despertar, catálogo, regras de recompensa e históricos de progressão.

Históricos (xp_ledger, attribute_ledger, rank_history) são append-only.
`activity` é imutável, exceto para marcar o estorno uma única vez.
"""

from __future__ import annotations

import json
import sqlite3
import uuid

from hunter_system.clock import iso_now
from hunter_system.content.catalog import AREAS, slugify
from hunter_system.domain.attributes import validate_attribute_map
from hunter_system.domain.levels import DISCIPLINE_CURVE_V1, GENERAL_CURVE_V1
from hunter_system.errors import MigrationError
from hunter_system.persistence.migrations.base import Migration

SQL = """
CREATE TABLE area (
    id         INTEGER PRIMARY KEY,
    code       TEXT    NOT NULL UNIQUE,
    name       TEXT    NOT NULL,
    sort_order INTEGER NOT NULL
) STRICT;

CREATE TABLE discipline (
    id         INTEGER PRIMARY KEY,
    uuid       TEXT    NOT NULL UNIQUE,
    area_id    INTEGER NOT NULL REFERENCES area(id),
    code       TEXT    NOT NULL UNIQUE,
    name       TEXT    NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 60),
    is_custom  INTEGER NOT NULL CHECK (is_custom IN (0, 1)),
    created_at TEXT    NOT NULL,
    UNIQUE (area_id, name)
) STRICT;

CREATE TABLE character (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    name        TEXT    NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 40),
    created_at  TEXT    NOT NULL,
    awakened_at TEXT    NOT NULL
) STRICT;

CREATE TABLE awakening_session (
    id             INTEGER PRIMARY KEY,
    uuid           TEXT    NOT NULL UNIQUE,
    completed_at   TEXT    NOT NULL,
    character_name TEXT    NOT NULL,
    technologies   TEXT    NOT NULL,
    courses        TEXT    NOT NULL,
    projects       TEXT    NOT NULL,
    weekly_hours   INTEGER NOT NULL CHECK (weekly_hours BETWEEN 0 AND 168),
    weekly_days    INTEGER NOT NULL CHECK (weekly_days BETWEEN 0 AND 7)
) STRICT;

CREATE TABLE awakening_interest (
    session_id INTEGER NOT NULL REFERENCES awakening_session(id),
    area_id    INTEGER NOT NULL REFERENCES area(id),
    PRIMARY KEY (session_id, area_id)
) STRICT;

-- Autoavaliação = evidência nível 0. Nunca altera nível, XP ou atributos (decisão P5).
CREATE TABLE self_assessment (
    session_id    INTEGER NOT NULL REFERENCES awakening_session(id),
    discipline_id INTEGER NOT NULL REFERENCES discipline(id),
    level         INTEGER NOT NULL CHECK (level BETWEEN 0 AND 4),
    PRIMARY KEY (session_id, discipline_id)
) STRICT;

CREATE TABLE character_goal (
    id         INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES awakening_session(id),
    horizon    TEXT    NOT NULL CHECK (horizon IN ('short', 'medium', 'long')),
    text       TEXT    NOT NULL CHECK (length(trim(text)) BETWEEN 1 AND 300)
) STRICT;

CREATE TABLE reward_rule (
    code       TEXT    NOT NULL,
    version    INTEGER NOT NULL CHECK (version >= 1),
    name       TEXT    NOT NULL,
    kind       TEXT    NOT NULL CHECK (kind IN ('activity', 'bonus')),
    xp         INTEGER NOT NULL CHECK (xp >= 0),
    attributes TEXT    NOT NULL CHECK (json_valid(attributes)),
    sort_order INTEGER NOT NULL,
    active     INTEGER NOT NULL CHECK (active IN (0, 1)),
    created_at TEXT    NOT NULL,
    PRIMARY KEY (code, version)
) STRICT;
CREATE UNIQUE INDEX reward_rule_one_active ON reward_rule(code) WHERE active = 1;

CREATE TABLE level_curve (
    scope      TEXT    NOT NULL CHECK (scope IN ('general', 'discipline')),
    version    INTEGER NOT NULL CHECK (version >= 1),
    base       REAL    NOT NULL CHECK (base > 0),
    exponent   REAL    NOT NULL CHECK (exponent > 0),
    active     INTEGER NOT NULL CHECK (active IN (0, 1)),
    created_at TEXT    NOT NULL,
    PRIMARY KEY (scope, version)
) STRICT;
CREATE UNIQUE INDEX level_curve_one_active ON level_curve(scope) WHERE active = 1;

CREATE TABLE progression_setting (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
) STRICT;

CREATE TABLE activity (
    id              INTEGER PRIMARY KEY,
    uuid            TEXT    NOT NULL UNIQUE,
    occurred_on     TEXT    NOT NULL,
    recorded_at     TEXT    NOT NULL,
    rule_code       TEXT    NOT NULL,
    rule_version    INTEGER NOT NULL,
    discipline_id   INTEGER REFERENCES discipline(id),
    title           TEXT    NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
    notes           TEXT    NOT NULL CHECK (length(notes) <= 2000),
    duration_min    INTEGER CHECK (duration_min IS NULL OR duration_min BETWEEN 1 AND 1440),
    xp_awarded      INTEGER NOT NULL CHECK (xp_awarded >= 0),
    capped          INTEGER NOT NULL CHECK (capped IN (0, 1)),
    reversed_at     TEXT,
    reversal_reason TEXT,
    FOREIGN KEY (rule_code, rule_version) REFERENCES reward_rule(code, version),
    CHECK ((reversed_at IS NULL) = (reversal_reason IS NULL))
) STRICT;
CREATE INDEX activity_day ON activity(occurred_on);
CREATE INDEX activity_discipline ON activity(discipline_id);

CREATE TRIGGER activity_immutable BEFORE UPDATE ON activity
WHEN OLD.reversed_at IS NOT NULL
  OR NEW.id IS NOT OLD.id OR NEW.uuid IS NOT OLD.uuid OR NEW.occurred_on IS NOT OLD.occurred_on
  OR NEW.recorded_at IS NOT OLD.recorded_at OR NEW.rule_code IS NOT OLD.rule_code
  OR NEW.rule_version IS NOT OLD.rule_version OR NEW.discipline_id IS NOT OLD.discipline_id
  OR NEW.title IS NOT OLD.title OR NEW.notes IS NOT OLD.notes OR NEW.duration_min IS NOT OLD.duration_min
  OR NEW.xp_awarded IS NOT OLD.xp_awarded OR NEW.capped IS NOT OLD.capped
BEGIN
    SELECT RAISE(ABORT, 'activity is immutable except for a single reversal');
END;
CREATE TRIGGER activity_no_delete BEFORE DELETE ON activity
BEGIN
    SELECT RAISE(ABORT, 'activity cannot be deleted');
END;

CREATE TABLE xp_ledger (
    id            INTEGER PRIMARY KEY,
    op_id         TEXT    NOT NULL UNIQUE,
    created_at    TEXT    NOT NULL,
    amount        INTEGER NOT NULL CHECK (amount <> 0),
    discipline_id INTEGER REFERENCES discipline(id),
    source_type   TEXT    NOT NULL,
    source_ref    TEXT    NOT NULL,
    rule_code     TEXT,
    rule_version  INTEGER,
    reason        TEXT    NOT NULL
) STRICT;
CREATE INDEX xp_ledger_discipline ON xp_ledger(discipline_id);

CREATE TABLE attribute_ledger (
    id           INTEGER PRIMARY KEY,
    op_id        TEXT    NOT NULL UNIQUE,
    created_at   TEXT    NOT NULL,
    attribute    TEXT    NOT NULL CHECK (attribute IN (
                     'knowledge', 'logic', 'problem_solving', 'self_discipline', 'adaptability', 'technical')),
    points       INTEGER NOT NULL CHECK (points <> 0),
    source_type  TEXT    NOT NULL,
    source_ref   TEXT    NOT NULL,
    rule_code    TEXT,
    rule_version INTEGER,
    reason       TEXT    NOT NULL
) STRICT;
CREATE INDEX attribute_ledger_source ON attribute_ledger(source_type, source_ref);

CREATE TABLE rank_history (
    id          INTEGER PRIMARY KEY,
    rank        TEXT    NOT NULL CHECK (rank IN ('E', 'D', 'C', 'B', 'A', 'S')),
    achieved_at TEXT    NOT NULL,
    source      TEXT    NOT NULL,
    criteria    TEXT    NOT NULL CHECK (json_valid(criteria))
) STRICT;
"""

_APPEND_ONLY = ("xp_ledger", "attribute_ledger", "rank_history")

ACTIVITY_RULES: tuple[tuple[str, str, int, dict[str, int]], ...] = (
    ("simple", "Atividade simples", 25, {"knowledge": 1}),
    ("study_module", "Módulo de estudo", 50, {"knowledge": 2}),
    ("exercise", "Exercício ou laboratório", 100, {"technical": 2, "problem_solving": 2}),
    ("assessment", "Avaliação relevante", 150, {"knowledge": 3, "logic": 3}),
    ("project", "Projeto ou desafio complexo", 250, {"technical": 5, "problem_solving": 5}),
)
BONUS_RULES: tuple[tuple[str, str, dict[str, int]], ...] = (
    ("daily_streak", "Dia com atividade", {"self_discipline": 3}),
    ("new_discipline", "Primeira atividade numa disciplina", {"adaptability": 5}),
)
DAILY_CAP_DEFAULT = 500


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

    now = iso_now()
    for order, (code, name, disciplines) in enumerate(AREAS):
        area_id = conn.execute(
            "INSERT INTO area (code, name, sort_order) VALUES (?, ?, ?)", (code, name, order)
        ).lastrowid
        for d in disciplines:
            conn.execute(
                "INSERT INTO discipline (uuid, area_id, code, name, is_custom, created_at) VALUES (?, ?, ?, ?, 0, ?)",
                (str(uuid.uuid4()), area_id, slugify(d), d, now),
            )

    order = 0
    for code, name, xp, attrs in ACTIVITY_RULES:
        validate_attribute_map(attrs)
        conn.execute(
            "INSERT INTO reward_rule VALUES (?, 1, ?, 'activity', ?, ?, ?, 1, ?)",
            (code, name, xp, json.dumps(attrs), order, now),
        )
        order += 1
    for code, name, attrs in BONUS_RULES:
        validate_attribute_map(attrs)
        conn.execute(
            "INSERT INTO reward_rule VALUES (?, 1, ?, 'bonus', 0, ?, ?, 1, ?)",
            (code, name, json.dumps(attrs), order, now),
        )
        order += 1

    for scope, curve in (("general", GENERAL_CURVE_V1), ("discipline", DISCIPLINE_CURVE_V1)):
        conn.execute(
            "INSERT INTO level_curve VALUES (?, 1, ?, ?, 1, ?)", (scope, curve.base, curve.exponent, now)
        )
    conn.execute(
        "INSERT INTO progression_setting (key, value) VALUES ('daily_manual_xp_cap', ?)",
        (str(DAILY_CAP_DEFAULT),),
    )


def validate(conn: sqlite3.Connection) -> None:
    disciplines = conn.execute("SELECT COUNT(*) FROM discipline").fetchone()[0]
    expected = sum(len(d) for _, _, d in AREAS)
    if disciplines != expected:
        raise MigrationError(f"Catálogo incompleto: {disciplines} de {expected} disciplinas.")
    rules = conn.execute("SELECT COUNT(*) FROM reward_rule WHERE active = 1").fetchone()[0]
    if rules != len(ACTIVITY_RULES) + len(BONUS_RULES):
        raise MigrationError("Regras de recompensa incompletas.")
    curves = conn.execute("SELECT COUNT(*) FROM level_curve WHERE active = 1").fetchone()[0]
    if curves != 2:
        raise MigrationError("Curvas de nível incompletas.")


MIGRATION = Migration(version=2, name="progression", up=up, validate=validate)
