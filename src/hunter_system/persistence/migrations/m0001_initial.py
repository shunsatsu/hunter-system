"""Migração 1: tabelas de infraestrutura (controle de esquema, metadados e auditoria).

As tabelas do jogo (personagem, XP, missões…) chegam nas próximas fases, cada uma
com sua própria migração.
"""

from __future__ import annotations

import sqlite3
import uuid

from hunter_system.clock import iso_now
from hunter_system.errors import MigrationError
from hunter_system.persistence.migrations.base import Migration

SQL = """
CREATE TABLE schema_migration (
    version     INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL,
    applied_at  TEXT    NOT NULL,
    app_version TEXT    NOT NULL
) STRICT;

CREATE TABLE app_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
) STRICT;

-- Histórico append-only com hash encadeado (ADR-0007).
CREATE TABLE audit_log (
    id          INTEGER PRIMARY KEY,
    uuid        TEXT    NOT NULL UNIQUE,
    occurred_at TEXT    NOT NULL,
    event_type  TEXT    NOT NULL,
    origin      TEXT    NOT NULL,
    payload     TEXT    NOT NULL CHECK (json_valid(payload)),
    prev_hash   TEXT    NOT NULL,
    hash        TEXT    NOT NULL UNIQUE
) STRICT;

CREATE TRIGGER audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

CREATE TRIGGER audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;
"""

EXPECTED_TABLES = {"schema_migration", "app_meta", "audit_log"}
EXPECTED_TRIGGERS = {"audit_log_no_update", "audit_log_no_delete"}


def up(conn: sqlite3.Connection) -> None:
    conn.executescript(SQL)
    conn.executemany(
        "INSERT INTO app_meta (key, value) VALUES (?, ?)",
        [("installation_id", str(uuid.uuid4())), ("created_at", iso_now())],
    )


def validate(conn: sqlite3.Connection) -> None:
    objects = {
        (r["type"], r["name"])
        for r in conn.execute("SELECT type, name FROM sqlite_schema WHERE type IN ('table','trigger')")
    }
    tables = {name for kind, name in objects if kind == "table"}
    triggers = {name for kind, name in objects if kind == "trigger"}
    missing = (EXPECTED_TABLES - tables) | (EXPECTED_TRIGGERS - triggers)
    if missing:
        raise MigrationError(f"Objetos ausentes após a migração: {sorted(missing)}")


MIGRATION = Migration(version=1, name="initial", up=up, validate=validate)
