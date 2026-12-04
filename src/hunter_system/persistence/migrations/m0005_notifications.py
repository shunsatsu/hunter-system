"""Migração 5: notificações do Sistema (Fase 5).

Cada notificação guarda identificador, tipo, prioridade, conteúdo, data, estado de leitura,
origem e configuração visual (ícone e cor). Nada é apagado: o único UPDATE aceito marca a
notificação como lida (uma vez). `dedupe_key` evita repetir o mesmo aviso (ex.: "Reavaliação
disponível para o Rank D" aparece uma única vez).
"""

from __future__ import annotations

import sqlite3

from hunter_system.domain import notifications as rules
from hunter_system.persistence.migrations.base import Migration

_PRIORITIES = ", ".join(f"'{p}'" for p in rules.PRIORITIES)
_ORIGINS = ", ".join(f"'{o}'" for o in rules.ORIGINS)

SQL = f"""
CREATE TABLE notification (
    id          INTEGER PRIMARY KEY,
    uuid        TEXT    NOT NULL UNIQUE,
    kind        TEXT    NOT NULL CHECK (length(kind) BETWEEN 1 AND 40),
    priority    TEXT    NOT NULL CHECK (priority IN ({_PRIORITIES})),
    title       TEXT    NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 120),
    lines       TEXT    NOT NULL CHECK (json_valid(lines) AND length(lines) <= 8000),
    origin      TEXT    NOT NULL CHECK (origin IN ({_ORIGINS})),
    visual      TEXT    NOT NULL CHECK (json_valid(visual)),
    dedupe_key  TEXT    UNIQUE,
    created_at  TEXT    NOT NULL,
    read_at     TEXT
) STRICT;
CREATE INDEX notification_created ON notification (created_at DESC);
CREATE INDEX notification_unread ON notification (read_at) WHERE read_at IS NULL;
"""


def up(conn: sqlite3.Connection) -> None:
    conn.executescript(SQL)
    conn.executescript(
        """
        CREATE TRIGGER notification_no_delete BEFORE DELETE ON notification
        BEGIN SELECT RAISE(ABORT, 'notifications are never deleted'); END;
        CREATE TRIGGER notification_read_only BEFORE UPDATE ON notification
        WHEN OLD.read_at IS NOT NULL
          OR NEW.read_at IS NULL
          OR NEW.uuid IS NOT OLD.uuid OR NEW.kind IS NOT OLD.kind OR NEW.priority IS NOT OLD.priority
          OR NEW.title IS NOT OLD.title OR NEW.lines IS NOT OLD.lines OR NEW.origin IS NOT OLD.origin
          OR NEW.visual IS NOT OLD.visual OR NEW.dedupe_key IS NOT OLD.dedupe_key
          OR NEW.created_at IS NOT OLD.created_at
        BEGIN SELECT RAISE(ABORT, 'only marking as read is allowed'); END;
        """
    )


MIGRATION = Migration(version=5, name="notifications", up=up)
