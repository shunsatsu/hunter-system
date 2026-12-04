"""Notificações do Sistema: publicar, listar, contar e marcar como lidas (Fase 5).

As notificações são derivadas (o fato real já está na auditoria), por isso publicar e marcar
como lida não geram evento de auditoria. Nada é apagado (trigger na migração 0005).
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from concurrent.futures import Future
from dataclasses import dataclass

from hunter_system.clock import iso_now
from hunter_system.domain import notifications as rules
from hunter_system.services.progression_service import ProgressionError
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway

MAX_LINES = 12
HISTORY_LIMIT = 300


@dataclass(frozen=True)
class NotificationInput:
    kind: str
    title: str
    lines: tuple[str, ...] = ()
    priority: str | None = None  # None = prioridade padrão do tipo
    origin: str = "system"
    dedupe_key: str | None = None


@dataclass(frozen=True)
class Notification:
    id: int
    uuid: str
    kind: str
    priority: str
    title: str
    lines: tuple[str, ...]
    origin: str
    icon: str
    accent: str
    created_at: str
    read_at: str | None

    @property
    def read(self) -> bool:
        return self.read_at is not None


def _row(r: sqlite3.Row) -> Notification:
    visual = json.loads(r["visual"])
    return Notification(r["id"], r["uuid"], r["kind"], r["priority"], r["title"], tuple(json.loads(r["lines"])),
                        r["origin"], visual.get("icon", "■"), visual.get("accent", "accent"), r["created_at"],
                        r["read_at"])


def _publish(conn: sqlite3.Connection, data: NotificationInput) -> Notification | None:
    """Grava e devolve a notificação; None se `dedupe_key` já existia (aviso repetido)."""
    definition = rules.kind_def(data.kind)
    priority = rules.check_priority(data.priority or definition.priority)
    if data.origin not in rules.ORIGINS:
        raise ProgressionError("Origem de notificação inválida.")
    title = data.title.strip()[:120]
    if not title:
        raise ProgressionError("Notificação sem título.")
    lines = [str(x)[:500] for x in data.lines[:MAX_LINES]]
    visual = {"icon": definition.icon, "accent": definition.accent}
    with transaction(conn):
        if data.dedupe_key is not None:
            seen = conn.execute("SELECT 1 FROM notification WHERE dedupe_key = ?", (data.dedupe_key,)).fetchone()
            if seen:
                return None
        cur = conn.execute(
            "INSERT INTO notification (uuid, kind, priority, title, lines, origin, visual, dedupe_key, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), data.kind, priority, title, json.dumps(lines, ensure_ascii=False), data.origin,
             json.dumps(visual), data.dedupe_key, iso_now()),
        )
        return _row(conn.execute("SELECT * FROM notification WHERE id = ?", (cur.lastrowid,)).fetchone())


def _list(conn: sqlite3.Connection, unread_only: bool, limit: int) -> list[Notification]:
    where = "WHERE read_at IS NULL" if unread_only else ""
    rows = conn.execute(f"SELECT * FROM notification {where} ORDER BY id DESC LIMIT ?", (min(limit, HISTORY_LIMIT),))
    return [_row(r) for r in rows]


def _mark(conn: sqlite3.Connection, notification_uuid: str | None) -> int:
    with transaction(conn):
        if notification_uuid is None:
            cur = conn.execute("UPDATE notification SET read_at = ? WHERE read_at IS NULL", (iso_now(),))
        else:
            cur = conn.execute("UPDATE notification SET read_at = ? WHERE uuid = ? AND read_at IS NULL",
                               (iso_now(), notification_uuid))
        return cur.rowcount


class NotificationService:
    def __init__(self, gateway: DatabaseGateway) -> None:
        self._gateway = gateway

    def publish(self, data: NotificationInput) -> Future[Notification | None]:
        return self._gateway.submit(lambda c: _publish(c, data))

    def history(self, unread_only: bool = False, limit: int = HISTORY_LIMIT) -> Future[list[Notification]]:
        return self._gateway.submit(lambda c: _list(c, unread_only, limit))

    def unread_count(self) -> Future[int]:
        return self._gateway.submit(
            lambda c: c.execute("SELECT COUNT(*) FROM notification WHERE read_at IS NULL").fetchone()[0])

    def mark_read(self, notification_uuid: str) -> Future[int]:
        return self._gateway.submit(lambda c: _mark(c, notification_uuid))

    def mark_all_read(self) -> Future[int]:
        return self._gateway.submit(lambda c: _mark(c, None))
