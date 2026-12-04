import sqlite3
from pathlib import Path

import pytest

from hunter_system.errors import IncompatibleDatabaseError, MigrationError
from hunter_system.persistence.migrations import MIGRATIONS, Migration
from hunter_system.persistence.migrations.runner import current_version, latest_version, migrate


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_schema WHERE type='table'")}


def test_fresh_database_reaches_latest_version(conn: sqlite3.Connection) -> None:
    report = migrate(conn)
    assert report.created_database
    assert report.backup is None
    assert current_version(conn) == latest_version() == report.to_version
    assert {"schema_migration", "app_meta", "audit_log"} <= _tables(conn)
    assert conn.execute("SELECT COUNT(*) FROM schema_migration").fetchone()[0] == len(MIGRATIONS)
    installation = conn.execute("SELECT value FROM app_meta WHERE key='installation_id'").fetchone()
    assert installation is not None and len(installation[0]) == 36


def test_running_again_is_a_no_op(migrated_conn: sqlite3.Connection) -> None:
    report = migrate(migrated_conn)
    assert report.applied == ()
    assert not report.created_database


def test_newer_database_is_refused_and_untouched(conn: sqlite3.Connection) -> None:
    migrate(conn)
    conn.execute("PRAGMA user_version = 99")
    with pytest.raises(IncompatibleDatabaseError):
        migrate(conn)
    assert current_version(conn) == 99


def test_foreign_database_is_refused(conn: sqlite3.Connection) -> None:
    conn.execute("CREATE TABLE coisa_de_outro_app (x)")
    with pytest.raises(IncompatibleDatabaseError):
        migrate(conn)
    assert current_version(conn) == 0
    assert "audit_log" not in _tables(conn)


def test_failed_migration_is_fully_rolled_back(conn: sqlite3.Connection) -> None:
    def bad_up(c: sqlite3.Connection) -> None:
        c.executescript("CREATE TABLE parcial (x INTEGER); INSERT INTO parcial VALUES (1);")
        raise RuntimeError("erro simulado")

    migrations = (*MIGRATIONS, Migration(len(MIGRATIONS) + 1, "quebrada", bad_up))
    with pytest.raises(MigrationError):
        migrate(conn, migrations=migrations)
    # A primeira migração foi aplicada; a quebrada não deixou rastro.
    assert current_version(conn) == len(MIGRATIONS)
    assert "parcial" not in _tables(conn)
    assert not conn.in_transaction


def test_validation_failure_rolls_back(conn: sqlite3.Connection) -> None:
    def up(c: sqlite3.Connection) -> None:
        c.execute("CREATE TABLE nova (x INTEGER)")

    def validate(_c: sqlite3.Connection) -> None:
        raise MigrationError("validação recusou")

    migrations = (*MIGRATIONS, Migration(len(MIGRATIONS) + 1, "invalida", up, validate))
    with pytest.raises(MigrationError):
        migrate(conn, migrations=migrations)
    assert "nova" not in _tables(conn)


def test_backup_runs_only_when_upgrading_an_existing_database(conn: sqlite3.Connection, tmp_path: Path) -> None:
    calls: list[tuple[int, int]] = []

    def backup_fn(cur: int, target: int) -> Path:
        calls.append((cur, target))
        return tmp_path / "fake.zip"

    migrate(conn, backup_fn=backup_fn)
    assert calls == []  # banco novo: nada a proteger

    def up(c: sqlite3.Connection) -> None:
        c.execute("CREATE TABLE extra (x INTEGER)")

    migrations = (*MIGRATIONS, Migration(len(MIGRATIONS) + 1, "extra", up))
    report = migrate(conn, migrations=migrations, backup_fn=backup_fn)
    assert calls == [(len(MIGRATIONS), len(MIGRATIONS) + 1)]
    assert report.backup == tmp_path / "fake.zip"


def test_out_of_sequence_migrations_are_rejected(conn: sqlite3.Connection) -> None:
    gap = (Migration(2, "pulou", lambda c: None),)
    with pytest.raises(ValueError):
        migrate(conn, migrations=gap)
