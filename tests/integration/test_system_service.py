from collections.abc import Iterator

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import Settings
from hunter_system.errors import DatabaseCorruptError
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.system_service import SystemService


@pytest.fixture
def service(app_paths: AppPaths) -> Iterator[SystemService]:
    gw = DatabaseGateway(app_paths.db)
    yield SystemService(app_paths, gw, lambda: Settings())
    gw.shutdown()


def _event_types(service: SystemService) -> list[str]:
    return [e.event_type for e in reversed(service.recent_events(100).result())]


def test_first_startup_creates_db_and_daily_backup(service: SystemService) -> None:
    report = service.startup().result()
    assert report.created_database
    assert report.auto_backup is not None and report.auto_backup.exists()
    assert _event_types(service) == ["database.created", "backup.created"]


def test_second_startup_does_nothing_new(service: SystemService) -> None:
    service.startup().result()
    report = service.startup().result()
    assert report.applied_migrations == ()
    assert report.auto_backup is None


def test_auto_backup_can_be_disabled(app_paths: AppPaths) -> None:
    gw = DatabaseGateway(app_paths.db)
    try:
        svc = SystemService(app_paths, gw, lambda: Settings(auto_backup_daily=False))
        assert svc.startup().result().auto_backup is None
    finally:
        gw.shutdown()


def test_status_reports_healthy(service: SystemService, app_paths: AppPaths) -> None:
    service.startup().result()
    status = service.status().result()
    assert status.healthy
    assert status.schema_version == status.latest_schema_version
    assert status.audit_events == 2
    assert status.data_dir == app_paths.root
    assert status.last_backup is not None


def test_manual_backup_is_audited(service: SystemService) -> None:
    service.startup().result()
    info = service.create_backup().result()
    assert info.reason == "manual"
    assert _event_types(service)[-1] == "backup.created"


def test_restore_through_service(service: SystemService) -> None:
    service.startup().result()
    backup = service.create_backup().result()  # 3 eventos no momento do backup (o 4º é o próprio registro)
    service.create_backup().result()
    before = service.status().result().audit_events

    report = service.restore(backup.path).result()
    assert report.safety_backup is not None
    types = _event_types(service)
    assert types[-1] == "backup.restored"
    assert len(types) < before + 1
    assert service.status().result().healthy


def test_corrupt_database_blocks_startup(app_paths: AppPaths) -> None:
    app_paths.db.write_bytes(b"corrompido" * 500)
    gw = DatabaseGateway(app_paths.db)
    try:
        svc = SystemService(app_paths, gw, lambda: Settings())
        with pytest.raises(DatabaseCorruptError):
            svc.startup().result()
    finally:
        gw.shutdown()
