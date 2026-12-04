"""Migração 7: laboratórios (v0.5.0).

`lab_attempt` guarda cada tentativa de laboratório: o que foi enviado (consulta, código, respostas ou
relatório), o resultado da correção e a data. É append-only: a revisão espaçada é recalculada do
histórico, e o XP passa pelo caminho normal (`activity`/`xp_ledger`), com identificadores
determinísticos — o mesmo laboratório nunca rende a 1ª aprovação duas vezes.
O conteúdo dos laboratórios (enunciados, soluções) vem com o app, não fica no banco.
"""

from __future__ import annotations

import sqlite3

from hunter_system.domain import labs as rules
from hunter_system.persistence.migrations.base import Migration

_KINDS = ", ".join(f"'{k}'" for k in rules.LAB_KINDS)

SQL = f"""
CREATE TABLE lab_attempt (
    id            INTEGER PRIMARY KEY,
    uuid          TEXT    NOT NULL UNIQUE,
    lab_key       TEXT    NOT NULL CHECK (length(lab_key) BETWEEN 1 AND 120),
    kind          TEXT    NOT NULL CHECK (kind IN ({_KINDS})),
    discipline_id INTEGER REFERENCES discipline (id),
    skill_id      INTEGER REFERENCES skill (id),
    passed        INTEGER NOT NULL CHECK (passed IN (0, 1)),
    score         INTEGER NOT NULL CHECK (score >= 0),
    total         INTEGER NOT NULL CHECK (total >= 1 AND score <= total),
    submission    TEXT    NOT NULL CHECK (json_valid(submission)),
    feedback      TEXT    NOT NULL CHECK (json_valid(feedback)),
    finished_on   TEXT    NOT NULL,
    finished_at   TEXT    NOT NULL
) STRICT;
CREATE INDEX lab_attempt_key ON lab_attempt (lab_key, finished_at);
"""


def up(conn: sqlite3.Connection) -> None:
    conn.executescript(SQL)
    conn.executescript(
        """
        CREATE TRIGGER lab_attempt_no_update BEFORE UPDATE ON lab_attempt
        BEGIN SELECT RAISE(ABORT, 'lab_attempt is append-only'); END;
        CREATE TRIGGER lab_attempt_no_delete BEFORE DELETE ON lab_attempt
        BEGIN SELECT RAISE(ABORT, 'lab_attempt is append-only'); END;
        """
    )


MIGRATION = Migration(version=7, name="labs", up=up)
