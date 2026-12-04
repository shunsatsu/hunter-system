import json
import sqlite3
import zipfile
from datetime import timedelta
from pathlib import Path

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.clock import utc_now
from hunter_system.errors import InvalidBackupError
from hunter_system.persistence import audit
from hunter_system.persistence import backup as bk
from hunter_system.persistence.db import open_connection, transaction
from hunter_system.persistence.migrations.runner import latest_version

V = "0.0.test"


def _event(conn: sqlite3.Connection, marker: str) -> None:
    with transaction(conn):
        audit.append_event(conn, event_type="test.marker", origin="test", payload={"m": marker})


def _markers(db: Path) -> list[str]:
    c = sqlite3.connect(db)
    try:
        return [json.loads(r[0])["m"] for r in c.execute("SELECT payload FROM audit_log WHERE event_type='test.marker' ORDER BY id")]
    finally:
        c.close()


def _rewrite_zip(src: Path, dst: Path, changes: dict[str, bytes | None]) -> None:
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for name in zin.namelist():
            if name in changes:
                if changes[name] is not None:
                    zout.writestr(name, changes[name])
            else:
                zout.writestr(name, zin.read(name))
        for name, data in changes.items():
            if name not in zin.namelist() and data is not None:
                zout.writestr(name, data)


def test_create_and_validate(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    (app_paths.attachments / "sub").mkdir()
    (app_paths.attachments / "sub" / "print.png").write_bytes(b"\x89PNG fake")
    _event(migrated_conn, "a")

    info = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    assert info.path.parent == app_paths.backups
    assert info.schema_version == latest_version()
    assert info.attachment_count == 1
    assert info.installation_id

    validated = bk.validate_backup(info.path, max_schema_version=latest_version())
    assert validated.created_at == info.created_at
    with zipfile.ZipFile(info.path) as zf:
        assert set(zf.namelist()) == {"manifest.json", "system.db", "attachments/sub/print.png"}
    assert not list(app_paths.cache.iterdir())  # temporários limpos


def test_invalid_reason(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    with pytest.raises(ValueError):
        bk.create_backup(migrated_conn, app_paths, reason="qualquer", app_version=V)


def test_names_are_unique_within_the_same_second(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    a = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    b = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    assert a.path != b.path and a.path.exists() and b.path.exists()


def test_altered_database_is_detected(migrated_conn: sqlite3.Connection, app_paths: AppPaths, tmp_path: Path) -> None:
    info = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    with zipfile.ZipFile(info.path) as zf:
        db = bytearray(zf.read("system.db"))
    db[-10] ^= 0xFF
    tampered = tmp_path / "tampered.zip"
    _rewrite_zip(info.path, tampered, {"system.db": bytes(db)})
    with pytest.raises(InvalidBackupError, match="alterado"):
        bk.validate_backup(tampered, max_schema_version=latest_version())


def test_missing_and_extra_files_are_detected(migrated_conn: sqlite3.Connection, app_paths: AppPaths, tmp_path: Path) -> None:
    info = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    extra = tmp_path / "extra.zip"
    _rewrite_zip(info.path, extra, {"attachments/intruso.txt": b"x"})
    with pytest.raises(InvalidBackupError):
        bk.validate_backup(extra, max_schema_version=latest_version())


def test_path_traversal_is_refused(migrated_conn: sqlite3.Connection, app_paths: AppPaths, tmp_path: Path) -> None:
    info = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    evil = tmp_path / "evil.zip"
    _rewrite_zip(info.path, evil, {"attachments/../../fora.txt": b"x"})
    with pytest.raises(InvalidBackupError, match="caminho"):
        bk.validate_backup(evil, max_schema_version=latest_version())


def test_not_a_zip(tmp_path: Path) -> None:
    f = tmp_path / "x.zip"
    f.write_bytes(b"nada")
    with pytest.raises(InvalidBackupError):
        bk.validate_backup(f, max_schema_version=1)


def test_newer_schema_is_refused(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    info = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    with pytest.raises(InvalidBackupError, match="mais nova"):
        bk.validate_backup(info.path, max_schema_version=latest_version() - 1)


def test_restore_round_trip(app_paths: AppPaths) -> None:
    conn = open_connection(app_paths.db)
    from hunter_system.persistence.migrations.runner import migrate

    migrate(conn)
    (app_paths.attachments / "antes.txt").write_text("antes", encoding="utf-8")
    _event(conn, "antes")
    info = bk.create_backup(conn, app_paths, reason="manual", app_version=V)

    _event(conn, "depois")
    (app_paths.attachments / "antes.txt").unlink()
    (app_paths.attachments / "depois.txt").write_text("depois", encoding="utf-8")
    conn.close()

    report = bk.restore_backup(info.path, app_paths, max_schema_version=latest_version(), app_version=V)

    assert _markers(app_paths.db) == ["antes"]
    assert (app_paths.attachments / "antes.txt").read_text(encoding="utf-8") == "antes"
    assert not (app_paths.attachments / "depois.txt").exists()
    assert report.safety_backup is not None and report.safety_backup.exists()
    assert report.replaced_files_dir is None
    # O backup de segurança contém o estado que foi substituído.
    with zipfile.ZipFile(report.safety_backup) as zf:
        assert "attachments/depois.txt" in zf.namelist()
    assert not [p for p in app_paths.cache.iterdir()]


def test_restore_over_corrupt_database_keeps_old_files(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    info = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    migrated_conn.close()
    app_paths.db.write_bytes(b"lixo" * 1000)

    report = bk.restore_backup(info.path, app_paths, max_schema_version=latest_version(), app_version=V)
    assert report.safety_backup is None
    assert report.replaced_files_dir is not None
    assert (report.replaced_files_dir / "system.db").read_bytes() == b"lixo" * 1000
    conn = open_connection(app_paths.db)
    conn.close()


def test_invalid_backup_never_touches_current_data(migrated_conn: sqlite3.Connection, app_paths: AppPaths, tmp_path: Path) -> None:
    _event(migrated_conn, "atual")
    migrated_conn.close()
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"nada")
    with pytest.raises(InvalidBackupError):
        bk.restore_backup(bad, app_paths, max_schema_version=latest_version(), app_version=V)
    assert _markers(app_paths.db) == ["atual"]


def test_retention_only_removes_old_automatic_backups(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    manual = bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    autos = [bk.create_backup(migrated_conn, app_paths, reason="auto", app_version=V) for _ in range(4)]
    removed = bk.apply_retention(app_paths, keep=2)
    assert len(removed) == 2
    assert manual.path.exists()
    remaining_autos = [i for i in bk.list_backups(app_paths) if i.info and i.info.reason == "auto"]
    assert len(remaining_autos) == 2
    assert all(p in {a.path for a in autos} for p in removed)


def test_listing_marks_unreadable_files(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    bk.create_backup(migrated_conn, app_paths, reason="manual", app_version=V)
    (app_paths.backups / "estragado.zip").write_bytes(b"???")
    listings = bk.list_backups(app_paths)
    assert len(listings) == 2
    assert sum(1 for i in listings if i.error) == 1


def test_auto_backup_due(migrated_conn: sqlite3.Connection, app_paths: AppPaths) -> None:
    assert bk.auto_backup_due(app_paths)
    bk.create_backup(migrated_conn, app_paths, reason="auto", app_version=V)
    assert not bk.auto_backup_due(app_paths)
    assert bk.auto_backup_due(app_paths, interval=timedelta(seconds=0))
    assert bk.latest_backup(app_paths, reason="auto") is not None
    assert utc_now()  # sanidade
