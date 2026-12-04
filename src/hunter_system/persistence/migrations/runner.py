"""Executor de migrações versionadas com PRAGMA user_version (ADR-0002).

Para cada migração pendente:
  1. (uma vez, se o banco já existia) cria um backup antes de mudar qualquer coisa;
  2. abre uma transação;
  3. executa a migração;
  4. valida: foreign_key_check + validação própria da migração;
  5. atualiza user_version e registra em schema_migration — na MESMA transação.
Se algo falhar, a transação é desfeita e o banco continua na versão anterior.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from hunter_system import __version__
from hunter_system.clock import iso_now
from hunter_system.errors import IncompatibleDatabaseError, MigrationError
from hunter_system.persistence.db import transaction
from hunter_system.persistence.migrations import MIGRATIONS, Migration

log = logging.getLogger(__name__)

BackupFn = Callable[[int, int], Path | None]


@dataclass(frozen=True)
class MigrationReport:
    from_version: int
    to_version: int
    applied: tuple[int, ...]
    backup: Path | None

    @property
    def created_database(self) -> bool:
        return self.from_version == 0 and bool(self.applied)


def current_version(conn: sqlite3.Connection) -> int:
    return int(conn.execute("PRAGMA user_version").fetchone()[0])


def latest_version(migrations: Sequence[Migration] = MIGRATIONS) -> int:
    return migrations[-1].version if migrations else 0


def _check_sequence(migrations: Sequence[Migration]) -> None:
    expected = list(range(1, len(migrations) + 1))
    actual = [m.version for m in migrations]
    if actual != expected:
        raise ValueError(f"Migrações fora de sequência: {actual} (esperado {expected})")


def _has_user_tables(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name NOT LIKE 'sqlite_%' LIMIT 1"
    ).fetchone()
    return row is not None


def migrate(
    conn: sqlite3.Connection,
    *,
    migrations: Sequence[Migration] = MIGRATIONS,
    backup_fn: BackupFn | None = None,
) -> MigrationReport:
    _check_sequence(migrations)
    current = current_version(conn)
    target = latest_version(migrations)

    if current > target:
        raise IncompatibleDatabaseError(
            f"O banco de dados é da versão {current}, mas este aplicativo só conhece até a "
            f"versão {target}. Atualize o aplicativo; o banco não foi alterado."
        )
    if current == 0 and _has_user_tables(conn):
        raise IncompatibleDatabaseError(
            "O arquivo de banco contém tabelas desconhecidas e não parece ser do SYSTEM. "
            "Nada foi alterado."
        )

    pending = [m for m in migrations if m.version > current]
    if not pending:
        return MigrationReport(current, current, (), None)

    backup: Path | None = None
    if current > 0 and backup_fn is not None:
        backup = backup_fn(current, target)
        log.info("Backup antes da migração %s → %s: %s", current, target, backup)

    applied: list[int] = []
    for m in pending:
        log.info("Aplicando migração %04d (%s)", m.version, m.name)
        try:
            with transaction(conn):
                m.up(conn)
                fk_problems = conn.execute("PRAGMA foreign_key_check").fetchall()
                if fk_problems:
                    raise MigrationError(
                        f"{len(fk_problems)} referência(s) inválida(s) após a migração."
                    )
                if m.validate is not None:
                    m.validate(conn)
                conn.execute(f"PRAGMA user_version = {int(m.version)}")
                conn.execute(
                    "INSERT INTO schema_migration (version, name, applied_at, app_version) "
                    "VALUES (?, ?, ?, ?)",
                    (m.version, m.name, iso_now(), __version__),
                )
        except Exception as exc:
            log.exception("Migração %04d falhou; banco mantido na versão %s", m.version, current_version(conn))
            raise MigrationError(
                f"Falha ao atualizar o banco (migração {m.version} — {m.name}). "
                f"Nenhuma alteração desta etapa foi gravada. Detalhe: {exc}"
            ) from exc
        applied.append(m.version)

    return MigrationReport(current, current_version(conn), tuple(applied), backup)
