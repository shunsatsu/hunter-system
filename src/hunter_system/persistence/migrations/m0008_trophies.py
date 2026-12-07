"""Migração 8: troféus por disciplina (v0.7.0).

- `activity_topic`: o tópico do guia de estudo marcado numa atividade (opcional). Fica numa tabela
  própria, append-only, para não mexer nas regras de imutabilidade de `activity`.
- `trophy_unlock`: cada troféu obtido, uma única vez (append-only, código único). Troféu não dá XP;
  a lista de troféus vem com o app (content/trophies.py), não fica no banco.
"""

from __future__ import annotations

import sqlite3

from hunter_system.persistence.migrations.base import Migration

SQL = """
CREATE TABLE activity_topic (
    activity_id INTEGER PRIMARY KEY REFERENCES activity (id),
    topic       TEXT    NOT NULL CHECK (length(topic) BETWEEN 1 AND 120)
) STRICT;
CREATE INDEX activity_topic_topic ON activity_topic (topic);

CREATE TABLE trophy_unlock (
    id          INTEGER PRIMARY KEY,
    code        TEXT    NOT NULL UNIQUE CHECK (length(code) BETWEEN 1 AND 200),
    unlocked_at TEXT    NOT NULL,
    facts       TEXT    NOT NULL CHECK (json_valid(facts))
) STRICT;
"""


def up(conn: sqlite3.Connection) -> None:
    conn.executescript(SQL)
    for table in ("activity_topic", "trophy_unlock"):
        conn.executescript(
            f"""
            CREATE TRIGGER {table}_no_update BEFORE UPDATE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END;
            CREATE TRIGGER {table}_no_delete BEFORE DELETE ON {table}
            BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END;
            """
        )


MIGRATION = Migration(version=8, name="trophies", up=up)
