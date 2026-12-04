"""Serviço de sistema: inicialização do banco, estado, backup e restauração.

Todos os métodos públicos devolvem um Future: o trabalho roda na thread do banco
(DatabaseGateway) e a interface recebe o resultado sem congelar.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path

from hunter_system import __version__
from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import Settings
from hunter_system.errors import DatabaseCorruptError
from hunter_system.persistence import audit
from hunter_system.persistence import backup as backups
from hunter_system.persistence.db import open_connection, quick_check, transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import (
    MigrationReport,
    current_version,
    latest_version,
    migrate,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class StartupReport:
    created_database: bool
    applied_migrations: tuple[int, ...]
    pre_migration_backup: Path | None
    auto_backup: Path | None
    schema_version: int


@dataclass(frozen=True)
class SystemStatus:
    app_version: str
    schema_version: int
    latest_schema_version: int
    data_dir: Path
    integrity_problems: tuple[str, ...]
    audit_problems: tuple[str, ...]
    audit_events: int
    installation_id: str | None
    last_backup: backups.BackupInfo | None

    @property
    def healthy(self) -> bool:
        return not self.integrity_problems and not self.audit_problems


class SystemService:
    def __init__(
        self,
        paths: AppPaths,
        gateway: DatabaseGateway,
        settings: Callable[[], Settings],
    ) -> None:
        self._paths = paths
        self._gateway = gateway
        self._settings = settings

    # ------------------------------------------------------------------ API
    def startup(self) -> Future[StartupReport]:
        return self._gateway.submit(self._startup)

    def status(self) -> Future[SystemStatus]:
        return self._gateway.submit(self._status)

    def create_backup(self) -> Future[backups.BackupInfo]:
        return self._gateway.submit(lambda conn: self._backup(conn, "manual", origin="user"))

    def list_backups(self) -> Future[list[backups.BackupListing]]:
        return self._gateway.submit(lambda _conn: backups.list_backups(self._paths))

    def recent_events(self, limit: int = 50) -> Future[list[audit.AuditEntry]]:
        return self._gateway.submit(lambda conn: audit.recent_events(conn, limit))

    def restore(self, zip_path: Path) -> Future[backups.RestoreReport]:
        return self._gateway.submit_exclusive(lambda: self._restore(zip_path))

    # ------------------------------------------------------- thread do banco
    def _startup(self, conn: sqlite3.Connection) -> StartupReport:
        problems = quick_check(conn)
        if problems:
            log.error("quick_check falhou: %s", problems[:5])
            raise DatabaseCorruptError(
                "O banco de dados falhou na verificação de integridade. "
                "Restaure um backup para continuar."
            )
        report = self._migrate_and_record(conn, origin="system")

        auto: Path | None = None
        settings = self._settings()
        if settings.auto_backup_daily and backups.auto_backup_due(self._paths):
            auto = self._backup(conn, "auto", origin="system").path
            backups.apply_retention(self._paths, settings.backup_retention)

        return StartupReport(
            created_database=report.created_database,
            applied_migrations=report.applied,
            pre_migration_backup=report.backup,
            auto_backup=auto,
            schema_version=report.to_version,
        )

    def _migrate_and_record(self, conn: sqlite3.Connection, *, origin: str) -> MigrationReport:
        def backup_before_migration(_from: int, _to: int) -> Path:
            return backups.create_backup(
                conn, self._paths, reason="pre-migration", app_version=__version__
            ).path

        report = migrate(conn, backup_fn=backup_before_migration)
        if report.applied:
            with transaction(conn):
                if report.created_database:
                    audit.append_event(
                        conn,
                        event_type="database.created",
                        origin=origin,
                        payload={"schema_version": report.to_version, "app_version": __version__},
                    )
                else:
                    audit.append_event(
                        conn,
                        event_type="database.migrated",
                        origin=origin,
                        payload={
                            "from": report.from_version,
                            "to": report.to_version,
                            "backup": report.backup.name if report.backup else None,
                        },
                    )
        return report

    def _backup(self, conn: sqlite3.Connection, reason: str, *, origin: str) -> backups.BackupInfo:
        info = backups.create_backup(conn, self._paths, reason=reason, app_version=__version__)
        with transaction(conn):
            audit.append_event(
                conn,
                event_type="backup.created",
                origin=origin,
                payload={"file": info.path.name, "reason": reason, "schema_version": info.schema_version},
            )
        return info

    def _status(self, conn: sqlite3.Connection) -> SystemStatus:
        installation = conn.execute(
            "SELECT value FROM app_meta WHERE key = 'installation_id'"
        ).fetchone()
        return SystemStatus(
            app_version=__version__,
            schema_version=current_version(conn),
            latest_schema_version=latest_version(),
            data_dir=self._paths.root,
            integrity_problems=tuple(quick_check(conn)),
            audit_problems=tuple(audit.verify_chain(conn)),
            audit_events=audit.count_events(conn),
            installation_id=installation[0] if installation else None,
            last_backup=backups.latest_backup(self._paths),
        )

    def _restore(self, zip_path: Path) -> backups.RestoreReport:
        report = backups.restore_backup(
            zip_path, self._paths, max_schema_version=latest_version(), app_version=__version__
        )
        conn = open_connection(self._paths.db)
        try:
            self._migrate_and_record(conn, origin="restore")
            with transaction(conn):
                audit.append_event(
                    conn,
                    event_type="backup.restored",
                    origin="user",
                    payload={
                        "file": zip_path.name,
                        "backup_created_at": report.restored.created_at,
                        "safety_backup": report.safety_backup.name if report.safety_backup else None,
                    },
                )
        finally:
            conn.close()
        return report
