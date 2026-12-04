import sqlite3

import pytest

from hunter_system.persistence import audit
from hunter_system.persistence.db import transaction


def _append(conn: sqlite3.Connection, n: int = 3) -> None:
    with transaction(conn):
        for i in range(n):
            audit.append_event(conn, event_type="test.event", origin="test", payload={"i": i, "texto": "ação"})


def test_append_requires_transaction(migrated_conn: sqlite3.Connection) -> None:
    with pytest.raises(RuntimeError):
        audit.append_event(migrated_conn, event_type="test.event", origin="test")


def test_event_type_and_origin_are_validated(migrated_conn: sqlite3.Connection) -> None:
    with transaction(migrated_conn):
        with pytest.raises(ValueError):
            audit.append_event(migrated_conn, event_type="SemPonto", origin="test")
        with pytest.raises(ValueError):
            audit.append_event(migrated_conn, event_type="test.event", origin="")


def test_chain_links_and_verifies(migrated_conn: sqlite3.Connection) -> None:
    _append(migrated_conn)
    rows = migrated_conn.execute("SELECT prev_hash, hash FROM audit_log ORDER BY id").fetchall()
    assert rows[0]["prev_hash"] == audit.GENESIS_HASH
    for previous, current in zip(rows, rows[1:]):
        assert current["prev_hash"] == previous["hash"]
    assert audit.verify_chain(migrated_conn) == []
    assert audit.count_events(migrated_conn) == 3


def test_update_and_delete_are_blocked(migrated_conn: sqlite3.Connection) -> None:
    _append(migrated_conn, 1)
    with pytest.raises(sqlite3.IntegrityError):
        migrated_conn.execute("UPDATE audit_log SET payload = '{}'")
    with pytest.raises(sqlite3.IntegrityError):
        migrated_conn.execute("DELETE FROM audit_log")


def test_tampering_is_detected(migrated_conn: sqlite3.Connection) -> None:
    _append(migrated_conn)
    # Simula alguém removendo a proteção e editando um registro antigo.
    migrated_conn.execute("DROP TRIGGER audit_log_no_update")
    migrated_conn.execute("UPDATE audit_log SET payload = '{\"i\":999}' WHERE id = 2")
    problems = audit.verify_chain(migrated_conn)
    assert any("Registro 2" in p for p in problems)


def test_recent_events_newest_first(migrated_conn: sqlite3.Connection) -> None:
    _append(migrated_conn)
    events = audit.recent_events(migrated_conn, limit=2)
    assert [e.payload["i"] for e in events] == [2, 1]
