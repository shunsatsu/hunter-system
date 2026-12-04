import sqlite3

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.errors import DatabaseCorruptError
from hunter_system.persistence.db import open_connection, quick_check, transaction


def test_required_pragmas_are_active(conn: sqlite3.Connection) -> None:
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    assert conn.autocommit is True


def test_transaction_commits(conn: sqlite3.Connection) -> None:
    with transaction(conn):
        conn.execute("CREATE TABLE t (x INTEGER)")
        conn.execute("INSERT INTO t VALUES (1)")
    assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 1


def test_transaction_rolls_back_on_error(conn: sqlite3.Connection) -> None:
    with transaction(conn):
        conn.execute("CREATE TABLE t (x INTEGER)")
    with pytest.raises(RuntimeError):
        with transaction(conn):
            conn.execute("INSERT INTO t VALUES (1)")
            raise RuntimeError("falha no meio")
    assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 0
    assert not conn.in_transaction


def test_nested_transaction_is_refused(conn: sqlite3.Connection) -> None:
    with transaction(conn):
        with pytest.raises(RuntimeError):
            with transaction(conn):
                pass


def test_garbage_file_is_reported_as_corrupt(app_paths: AppPaths) -> None:
    app_paths.db.write_bytes(b"isto definitivamente nao e um banco sqlite" * 100)
    with pytest.raises(DatabaseCorruptError):
        open_connection(app_paths.db)


def test_quick_check_on_healthy_db(migrated_conn: sqlite3.Connection) -> None:
    assert quick_check(migrated_conn) == []
