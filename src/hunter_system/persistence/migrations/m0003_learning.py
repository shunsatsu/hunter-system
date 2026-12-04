"""Migração 3: aprendizagem — habilidades, evidências, trilhas, conteúdos, perguntas,
tentativas (questionário, revisão, exame), lacunas registradas e Reavaliação.

Padrões (iguais aos da migração 2):
- Históricos são append-only (triggers bloqueiam UPDATE/DELETE).
- `evidence` e `gap_note` só aceitam uma única alteração: o estorno/fechamento.
- `reevaluation` só aceita uma única alteração: o registro do resultado.
- Nada de catálogo é apagado (habilidades, perguntas, trilhas, conteúdos).
"""

from __future__ import annotations

import json
import random
import sqlite3
import uuid

from hunter_system.clock import iso_now
from hunter_system.content.skills_seed import SEED
from hunter_system.domain import skills as skill_rules
from hunter_system.domain.attributes import validate_attribute_map
from hunter_system.errors import MigrationError
from hunter_system.persistence.migrations.base import Migration

SQL = """
CREATE TABLE skill (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    discipline_id INTEGER NOT NULL REFERENCES discipline(id),
    code          TEXT    NOT NULL UNIQUE,
    name          TEXT    NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 80),
    category      TEXT    NOT NULL CHECK (length(trim(category)) BETWEEN 1 AND 60),
    difficulty    INTEGER NOT NULL CHECK (difficulty BETWEEN 1 AND 5),
    description   TEXT    NOT NULL CHECK (length(description) <= 2000),
    challenge     TEXT    NOT NULL CHECK (length(challenge) <= 2000),
    sort_order    INTEGER NOT NULL,
    is_custom     INTEGER NOT NULL CHECK (is_custom IN (0, 1)),
    created_at    TEXT    NOT NULL,
    UNIQUE (discipline_id, name)
) STRICT;
CREATE INDEX skill_discipline ON skill(discipline_id);

-- Basta cumprir UM grupo inteiro (caminhos alternativos, decisão L4).
CREATE TABLE skill_prerequisite (
    skill_id    INTEGER NOT NULL REFERENCES skill(id),
    group_no    INTEGER NOT NULL CHECK (group_no >= 1),
    requires_id INTEGER NOT NULL REFERENCES skill(id),
    PRIMARY KEY (skill_id, group_no, requires_id),
    CHECK (skill_id <> requires_id)
) STRICT;

CREATE TABLE evidence (
    id              INTEGER PRIMARY KEY,
    uuid            TEXT    NOT NULL UNIQUE,
    skill_id        INTEGER NOT NULL REFERENCES skill(id),
    kind            TEXT    NOT NULL CHECK (kind IN ('quiz', 'exercise', 'lab', 'project')),
    level           INTEGER NOT NULL CHECK (level BETWEEN 1 AND 3),
    source          TEXT    NOT NULL CHECK (source IN ('user', 'system', 'reevaluation')),
    source_ref      TEXT    NOT NULL,
    description     TEXT    NOT NULL CHECK (length(trim(description)) BETWEEN 1 AND 2000),
    link            TEXT    NOT NULL CHECK (length(link) <= 500),
    occurred_on     TEXT    NOT NULL,
    recorded_at     TEXT    NOT NULL,
    reversed_at     TEXT,
    reversal_reason TEXT,
    CHECK ((kind = 'quiz' AND level = 1) OR (kind = 'exercise' AND level = 2) OR (kind IN ('lab', 'project') AND level = 3)),
    CHECK ((reversed_at IS NULL) = (reversal_reason IS NULL))
) STRICT;
CREATE INDEX evidence_skill ON evidence(skill_id);

CREATE TABLE track (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    name          TEXT    NOT NULL UNIQUE CHECK (length(trim(name)) BETWEEN 1 AND 80),
    description   TEXT    NOT NULL CHECK (length(description) <= 2000),
    discipline_id INTEGER REFERENCES discipline(id),
    is_custom     INTEGER NOT NULL CHECK (is_custom IN (0, 1)),
    created_at    TEXT    NOT NULL
) STRICT;

CREATE TABLE content (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    track_id      INTEGER REFERENCES track(id),
    discipline_id INTEGER NOT NULL REFERENCES discipline(id),
    skill_id      INTEGER REFERENCES skill(id),
    title         TEXT    NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
    kind          TEXT    NOT NULL CHECK (kind IN ('lesson', 'reading', 'video', 'exercise', 'other')),
    link          TEXT    NOT NULL CHECK (length(link) <= 500),
    position      INTEGER NOT NULL,
    is_custom     INTEGER NOT NULL CHECK (is_custom IN (0, 1)),
    created_at    TEXT    NOT NULL
) STRICT;
CREATE INDEX content_track ON content(track_id, position);
CREATE INDEX content_skill ON content(skill_id);

CREATE TABLE content_event (
    id         INTEGER PRIMARY KEY,
    content_id INTEGER NOT NULL REFERENCES content(id),
    event      TEXT    NOT NULL CHECK (event IN ('started', 'studied')),
    at         TEXT    NOT NULL,
    UNIQUE (content_id, event)
) STRICT;

CREATE TABLE question (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    skill_id      INTEGER NOT NULL REFERENCES skill(id),
    prompt        TEXT    NOT NULL CHECK (length(trim(prompt)) BETWEEN 1 AND 1000),
    options       TEXT    NOT NULL CHECK (json_valid(options) AND json_array_length(options) BETWEEN 2 AND 6),
    correct_index INTEGER NOT NULL CHECK (correct_index >= 0 AND correct_index < json_array_length(options)),
    explanation   TEXT    NOT NULL CHECK (length(explanation) <= 2000),
    is_custom     INTEGER NOT NULL CHECK (is_custom IN (0, 1)),
    created_at    TEXT    NOT NULL
) STRICT;
CREATE INDEX question_skill ON question(skill_id);

CREATE TABLE attempt (
    id          INTEGER PRIMARY KEY,
    uuid        TEXT    NOT NULL UNIQUE,
    kind        TEXT    NOT NULL CHECK (kind IN ('quiz', 'review', 'exam')),
    skill_id    INTEGER REFERENCES skill(id),
    finished_at TEXT    NOT NULL,
    finished_on TEXT    NOT NULL,
    total       INTEGER NOT NULL CHECK (total >= 1),
    correct     INTEGER NOT NULL CHECK (correct BETWEEN 0 AND total),
    passed      INTEGER NOT NULL CHECK (passed IN (0, 1)),
    CHECK ((kind = 'quiz') = (skill_id IS NOT NULL))
) STRICT;
CREATE INDEX attempt_skill ON attempt(skill_id);

CREATE TABLE answer (
    id           INTEGER PRIMARY KEY,
    attempt_id   INTEGER NOT NULL REFERENCES attempt(id),
    question_id  INTEGER NOT NULL REFERENCES question(id),
    chosen_index INTEGER NOT NULL CHECK (chosen_index >= 0),
    correct      INTEGER NOT NULL CHECK (correct IN (0, 1)),
    answered_on  TEXT    NOT NULL,
    UNIQUE (attempt_id, question_id)
) STRICT;
CREATE INDEX answer_question ON answer(question_id, id);

CREATE TABLE gap_note (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    discipline_id INTEGER REFERENCES discipline(id),
    skill_id      INTEGER REFERENCES skill(id),
    text          TEXT    NOT NULL CHECK (length(trim(text)) BETWEEN 1 AND 500),
    created_at    TEXT    NOT NULL,
    closed_at     TEXT,
    close_reason  TEXT,
    CHECK ((closed_at IS NULL) = (close_reason IS NULL))
) STRICT;

CREATE TABLE reevaluation (
    id               INTEGER PRIMARY KEY,
    uuid             TEXT    NOT NULL UNIQUE,
    target_rank      TEXT    NOT NULL CHECK (target_rank IN ('D', 'C', 'B', 'A', 'S')),
    started_at       TEXT    NOT NULL,
    plan             TEXT    NOT NULL CHECK (json_valid(plan)),
    finished_at      TEXT,
    theory_correct   INTEGER,
    theory_total     INTEGER,
    challenges_done  INTEGER,
    challenges_total INTEGER,
    passed           INTEGER CHECK (passed IS NULL OR passed IN (0, 1)),
    result           TEXT    CHECK (result IS NULL OR json_valid(result)),
    CHECK ((finished_at IS NULL) = (passed IS NULL))
) STRICT;

CREATE TRIGGER evidence_immutable BEFORE UPDATE ON evidence
WHEN OLD.reversed_at IS NOT NULL
  OR NEW.id IS NOT OLD.id OR NEW.uuid IS NOT OLD.uuid OR NEW.skill_id IS NOT OLD.skill_id
  OR NEW.kind IS NOT OLD.kind OR NEW.level IS NOT OLD.level OR NEW.source IS NOT OLD.source
  OR NEW.source_ref IS NOT OLD.source_ref OR NEW.description IS NOT OLD.description OR NEW.link IS NOT OLD.link
  OR NEW.occurred_on IS NOT OLD.occurred_on OR NEW.recorded_at IS NOT OLD.recorded_at
BEGIN
    SELECT RAISE(ABORT, 'evidence is immutable except for a single reversal');
END;

CREATE TRIGGER gap_note_immutable BEFORE UPDATE ON gap_note
WHEN OLD.closed_at IS NOT NULL
  OR NEW.id IS NOT OLD.id OR NEW.uuid IS NOT OLD.uuid OR NEW.discipline_id IS NOT OLD.discipline_id
  OR NEW.skill_id IS NOT OLD.skill_id OR NEW.text IS NOT OLD.text OR NEW.created_at IS NOT OLD.created_at
BEGIN
    SELECT RAISE(ABORT, 'gap_note is immutable except for closing it once');
END;

CREATE TRIGGER reevaluation_immutable BEFORE UPDATE ON reevaluation
WHEN OLD.finished_at IS NOT NULL
  OR NEW.id IS NOT OLD.id OR NEW.uuid IS NOT OLD.uuid OR NEW.target_rank IS NOT OLD.target_rank
  OR NEW.started_at IS NOT OLD.started_at OR NEW.plan IS NOT OLD.plan
BEGIN
    SELECT RAISE(ABORT, 'reevaluation is immutable once finished');
END;
"""

_APPEND_ONLY = ("skill_prerequisite", "content_event", "attempt", "answer")
_NO_DELETE = ("skill", "evidence", "track", "content", "question", "gap_note", "reevaluation")

BONUS_RULES: tuple[tuple[str, str, dict[str, int]], ...] = (
    ("skill_unlocked", "Habilidade desbloqueada", {"technical": 3}),
    ("skill_mastered", "Habilidade dominada", {"knowledge": 3, "problem_solving": 3}),
)


def shuffled_options(code: str, index: int, correct: str, wrong: tuple[str, ...]) -> tuple[list[str], int]:
    """Embaralha as opções de forma determinística (mesma ordem em toda instalação)."""
    options = [correct, *wrong]
    random.Random(f"{code}:{index}").shuffle(options)
    return options, options.index(correct)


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

    now = iso_now()
    order = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM reward_rule").fetchone()[0]
    for code, name, attrs in BONUS_RULES:
        validate_attribute_map(attrs)
        conn.execute(
            "INSERT INTO reward_rule VALUES (?, 1, ?, 'bonus', 0, ?, ?, 1, ?)", (code, name, json.dumps(attrs), order, now)
        )
        order += 1

    for disc_code, skills in SEED.items():
        row = conn.execute("SELECT id, name FROM discipline WHERE code = ?", (disc_code,)).fetchone()
        if row is None:
            raise MigrationError(f"Disciplina do conteúdo inicial não encontrada: {disc_code}")
        discipline_id, discipline_name = row[0], row[1]
        ids: dict[str, int] = {}
        for pos, s in enumerate(skills):
            code = f"{disc_code}.{s.key}"
            ids[s.key] = conn.execute(
                "INSERT INTO skill (uuid, discipline_id, code, name, category, difficulty, description, challenge,"
                " sort_order, is_custom, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                (str(uuid.uuid4()), discipline_id, code, s.name, s.category, s.difficulty, s.description, s.challenge, pos, now),
            ).lastrowid
            for qi, q in enumerate(s.questions):
                options, correct = shuffled_options(code, qi, q.correct, q.wrong)
                conn.execute(
                    "INSERT INTO question (uuid, skill_id, prompt, options, correct_index, explanation, is_custom, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                    (str(uuid.uuid4()), ids[s.key], q.prompt, json.dumps(options, ensure_ascii=False), correct, q.explanation, now),
                )
        requires: dict[int, list[int]] = {}
        for s in skills:
            requires[ids[s.key]] = []
            for group_no, group in enumerate(s.prereqs, start=1):
                for key in group:
                    conn.execute(
                        "INSERT INTO skill_prerequisite (skill_id, group_no, requires_id) VALUES (?, ?, ?)",
                        (ids[s.key], group_no, ids[key]),
                    )
                    requires[ids[s.key]].append(ids[key])
        skill_rules.topological_order(requires)  # falha se o conteúdo tiver ciclo

        track_id = conn.execute(
            "INSERT INTO track (uuid, name, description, discipline_id, is_custom, created_at) VALUES (?, ?, ?, ?, 0, ?)",
            (
                str(uuid.uuid4()),
                f"Fundamentos de {discipline_name}",
                f"Trilha inicial de {discipline_name}: um conteúdo por habilidade, na ordem dos pré-requisitos.",
                discipline_id,
                now,
            ),
        ).lastrowid
        by_id = {ids[s.key]: s for s in skills}
        for pos, skill_id in enumerate(skill_rules.topological_order(requires)):
            conn.execute(
                "INSERT INTO content (uuid, track_id, discipline_id, skill_id, title, kind, link, position, is_custom, created_at)"
                " VALUES (?, ?, ?, ?, ?, 'lesson', '', ?, 0, ?)",
                (str(uuid.uuid4()), track_id, discipline_id, skill_id, by_id[skill_id].name, pos, now),
            )


def validate(conn: sqlite3.Connection) -> None:
    expected_skills = sum(len(s) for s in SEED.values())
    expected_questions = sum(len(k.questions) for s in SEED.values() for k in s)
    skills = conn.execute("SELECT COUNT(*) FROM skill").fetchone()[0]
    questions = conn.execute("SELECT COUNT(*) FROM question").fetchone()[0]
    tracks = conn.execute("SELECT COUNT(*) FROM track").fetchone()[0]
    if skills != expected_skills or questions != expected_questions or tracks != len(SEED):
        raise MigrationError(
            f"Conteúdo inicial incompleto: {skills}/{expected_skills} habilidades, "
            f"{questions}/{expected_questions} perguntas, {tracks}/{len(SEED)} trilhas."
        )


MIGRATION = Migration(version=3, name="learning", up=up, validate=validate)
