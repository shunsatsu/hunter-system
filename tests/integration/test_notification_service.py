import sqlite3
from collections.abc import Iterator

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations import MIGRATIONS
from hunter_system.persistence.migrations.runner import migrate
from hunter_system.services.notification_service import NotificationInput, NotificationService
from hunter_system.services.progression_service import ProgressionError


@pytest.fixture
def svc(app_paths: AppPaths) -> Iterator[NotificationService]:
    conn = open_connection(app_paths.db)
    migrate(conn, migrations=MIGRATIONS)
    conn.close()
    gw = DatabaseGateway(app_paths.db)
    yield NotificationService(gw)
    gw.shutdown()


def test_publish_list_and_mark_read(svc: NotificationService) -> None:
    n = svc.publish(NotificationInput("level_up", "Nível aumentado", ("Nível 2",), origin="progression")).result()
    assert n is not None and n.priority == "important" and n.icon == "▲" and not n.read
    svc.publish(NotificationInput("item_obtained", "Item", ("Moldura",))).result()
    assert svc.unread_count().result() == 2
    history = svc.history().result()
    assert [h.kind for h in history] == ["item_obtained", "level_up"]  # mais recente primeiro
    assert svc.mark_read(n.uuid).result() == 1
    assert svc.mark_read(n.uuid).result() == 0  # idempotente
    assert [h.kind for h in svc.history(unread_only=True).result()] == ["item_obtained"]
    assert svc.mark_all_read().result() == 1
    assert svc.unread_count().result() == 0


def test_dedupe_key_publishes_once(svc: NotificationService) -> None:
    data = NotificationInput("reevaluation_available", "Reavaliação", dedupe_key="reeval:D")
    assert svc.publish(data).result() is not None
    assert svc.publish(data).result() is None
    assert len(svc.history().result()) == 1


def test_validation(svc: NotificationService) -> None:
    with pytest.raises(ProgressionError):
        svc.publish(NotificationInput("system", "   ")).result()
    with pytest.raises(ProgressionError):
        svc.publish(NotificationInput("system", "x", origin="internet")).result()
    with pytest.raises(ValueError):
        svc.publish(NotificationInput("system", "x", priority="urgent")).result()
    long = svc.publish(NotificationInput("system", "x", tuple(str(i) for i in range(50)))).result()
    assert long is not None and len(long.lines) == 12


def test_triggers_block_delete_and_edits(svc: NotificationService, app_paths: AppPaths) -> None:
    n = svc.publish(NotificationInput("system", "Teste")).result()
    conn = open_connection(app_paths.db)
    try:
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("DELETE FROM notification")
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("UPDATE notification SET title = 'outro' WHERE uuid = ?", (n.uuid,))
        conn.execute("UPDATE notification SET read_at = '2026-01-01T00:00:00Z' WHERE uuid = ?", (n.uuid,))
        with pytest.raises(sqlite3.DatabaseError):  # lida uma única vez
            conn.execute("UPDATE notification SET read_at = '2026-02-01T00:00:00Z' WHERE uuid = ?", (n.uuid,))
    finally:
        conn.close()
