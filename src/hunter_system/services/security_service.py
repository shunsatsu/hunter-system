"""Segurança avançada (Fase 7): integridade, teste de adulteração em cópias, auditoria,
backups verificados/exportados, recuperação e revisão de permissões.

Nada aqui altera dados do usuário, com duas exceções explícitas e auditadas: gravar arquivos de
exportação na pasta que você escolher e registrar eventos de auditoria do próprio uso destas
ferramentas. Restaurar continua sendo o fluxo de restauração normal (com backup de segurança).
"""

from __future__ import annotations

import ctypes
import json
import logging
import os
import shutil
import sqlite3
import sys
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from hunter_system import __version__
from hunter_system.bootstrap.paths import AppPaths
from hunter_system.clock import iso_now, parse_iso, utc_now
from hunter_system.domain import ai as ai_rules
from hunter_system.persistence import audit
from hunter_system.persistence import backup as backups
from hunter_system.persistence import integrity, tamper_drill
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import latest_version
from hunter_system.services.progression_service import ProgressionError

log = logging.getLogger(__name__)

OK, WARNING, ERROR = integrity.OK, integrity.WARNING, integrity.ERROR
BACKUP_STALE = timedelta(days=7)


@dataclass(frozen=True)
class BackupCheck:
    path: Path
    info: backups.BackupInfo | None
    ok: bool
    detail: str


@dataclass(frozen=True)
class ReviewItem:
    code: str
    status: str
    title: str
    detail: str
    action: str | None = None  # "revoke_consent", "remove_key"
    arg: str | None = None


@dataclass(frozen=True)
class AuditPage:
    entries: tuple[audit.AuditEntry, ...]
    total: int
    chain_ok: bool


def _is_admin() -> bool:
    if sys.platform != "win32":
        return hasattr(os, "geteuid") and os.geteuid() == 0
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _sha256(path: Path) -> str:
    return integrity._sha256(path)


def _unique(folder: Path, name: str) -> Path:
    target = folder / name
    stem, suffix, n = target.stem, target.suffix, 2
    while target.exists():
        target = folder / f"{stem}-{n}{suffix}"
        n += 1
    return target


class SecurityService:
    def __init__(self, paths: AppPaths, gateway: DatabaseGateway, ai=None,  # noqa: ANN001 — AIService opcional
                 *, is_admin: Callable[[], bool] = _is_admin) -> None:
        self._paths = paths
        self._gateway = gateway
        self._ai = ai
        self._is_admin = is_admin

    # ------------------------------------------------------------------ integridade
    def check_integrity(self) -> Future[integrity.IntegrityReport]:
        def work(conn: sqlite3.Connection) -> integrity.IntegrityReport:
            report = integrity.run_checks(conn, self._paths.attachments)
            if report.by_code("database").status != ERROR:
                with transaction(conn):
                    audit.append_event(conn, event_type="security.integrity_checked", origin="user", payload={
                        "status": report.status, "failed": [c.code for c in report.checks if c.status == ERROR]})
            return report

        return self._gateway.submit(work)

    def tamper_drill(self) -> Future[tamper_drill.DrillReport]:
        def work(conn: sqlite3.Connection) -> tamper_drill.DrillReport:
            report = tamper_drill.run_drill(conn, self._paths.cache, self._paths.attachments)
            with transaction(conn):
                audit.append_event(conn, event_type="security.drill_run", origin="user", payload={
                    "results": {r.code: ("n/a" if not r.applicable else "detected" if r.detected else "missed")
                                for r in report.results},
                    "copies_removed": report.copies_removed})
            return report

        return self._gateway.submit(work)

    # ------------------------------------------------------------------ auditoria
    def audit_page(self, query: str = "", limit: int = 300) -> Future[AuditPage]:
        query = query.strip().lower()

        def work(conn: sqlite3.Connection) -> AuditPage:
            total = audit.count_events(conn)
            entries = audit.find_events(conn, query, limit) if query else audit.recent_events(conn, limit)
            return AuditPage(tuple(entries), total, not audit.verify_chain(conn))

        return self._gateway.submit(work)

    def export_audit(self, target: Path) -> Future[Path]:
        """Exporta toda a auditoria em JSON (com o resultado da verificação da cadeia)."""

        def work(conn: sqlite3.Connection) -> Path:
            problems = audit.verify_chain(conn)
            entries = list(reversed(audit.recent_events(conn, audit.count_events(conn))))
            data = {
                "format": 1, "app_version": __version__, "exported_at": iso_now(), "chain_ok": not problems,
                "problems": problems,
                "events": [{"id": e.id, "uuid": e.uuid, "occurred_at": e.occurred_at, "event_type": e.event_type,
                            "origin": e.origin, "payload": e.payload, "prev_hash": e.prev_hash, "hash": e.hash}
                           for e in entries],
            }
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".partial")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, target)
            with transaction(conn):
                audit.append_event(conn, event_type="audit.exported", origin="user",
                                   payload={"events": len(entries), "chain_ok": not problems})
            return target

        return self._gateway.submit(work)

    # ------------------------------------------------------------------ backups
    def verify_backups(self) -> Future[list[BackupCheck]]:
        def work(conn: sqlite3.Connection) -> list[BackupCheck]:
            results = []
            for item in backups.list_backups(self._paths):
                try:
                    info = backups.validate_backup(item.path, max_schema_version=latest_version())
                    results.append(BackupCheck(item.path, info, True, "Íntegro (SHA-256, zip e banco conferidos)."))
                except backups.InvalidBackupError as exc:
                    results.append(BackupCheck(item.path, item.info, False, str(exc)))
            with transaction(conn):
                audit.append_event(conn, event_type="backup.verified", origin="user", payload={
                    "total": len(results), "invalid": sum(1 for r in results if not r.ok)})
            return results

        return self._gateway.submit(work)

    def latest_valid_backup(self) -> Future[backups.BackupInfo | None]:
        def work(_conn: sqlite3.Connection) -> backups.BackupInfo | None:
            for item in backups.list_backups(self._paths):
                try:
                    return backups.validate_backup(item.path, max_schema_version=latest_version())
                except backups.InvalidBackupError:
                    continue
            return None

        return self._gateway.submit(work)

    def export_backup(self, source: Path, folder: Path) -> Future[Path]:
        """Copia um backup para outra pasta (ex.: pendrive) e confere a cópia byte a byte (SHA-256)."""

        def work(conn: sqlite3.Connection) -> Path:
            src = source.resolve()
            if src.parent != self._paths.backups.resolve() or src.suffix != ".zip":
                raise ProgressionError("Escolha um backup da lista do SYSTEM.")
            backups.validate_backup(src, max_schema_version=latest_version())
            if not folder.is_dir():
                raise ProgressionError("Pasta de destino não encontrada.")
            if folder.resolve() == self._paths.backups.resolve():
                raise ProgressionError("Escolha uma pasta diferente da pasta de backups do SYSTEM.")
            target = _unique(folder, src.name)
            tmp = target.with_name(target.name + ".partial")
            shutil.copyfile(src, tmp)
            digest = _sha256(src)
            if _sha256(tmp) != digest:
                tmp.unlink(missing_ok=True)
                raise ProgressionError("A cópia ficou diferente do original; nada foi mantido. Tente outra pasta.")
            os.replace(tmp, target)
            target.with_name(target.name + ".sha256").write_text(f"{digest}  {target.name}\n", encoding="utf-8")
            with transaction(conn):
                audit.append_event(conn, event_type="backup.exported", origin="user",
                                   payload={"backup": src.name, "sha256": digest})
            return target

        return self._gateway.submit(work)

    # ------------------------------------------------------------------ permissões
    def permission_review(self) -> Future[list[ReviewItem]]:
        ai_status = None
        keys: list[str] = []
        if self._ai is not None:
            ai_status = self._ai.config()
            keys = self._ai.stored_keys()

        def work(conn: sqlite3.Connection) -> list[ReviewItem]:
            items: list[ReviewItem] = []
            if self._is_admin():
                items.append(ReviewItem("admin", WARNING, "Executando como administrador",
                                        "O SYSTEM não precisa de privilégios elevados. Abra-o normalmente."))
            else:
                items.append(ReviewItem("admin", OK, "Sem privilégios de administrador",
                                        "O app roda só com as permissões do seu usuário."))
            root = self._paths.root.resolve()
            home = Path.home().resolve()
            if "onedrive" in (p.lower() for p in root.parts):
                items.append(ReviewItem("data_location", WARNING, "Dados numa pasta sincronizada",
                                        f"{root} parece estar no OneDrive; a sincronização pode corromper o banco "
                                        "aberto. Prefira a pasta padrão e copie os backups."))
            elif home in root.parents:
                items.append(ReviewItem("data_location", OK, "Dados na sua pasta de usuário",
                                        f"{root} — protegida pelas permissões do Windows do seu usuário."))
            else:
                items.append(ReviewItem("data_location", WARNING, "Dados fora da pasta do usuário",
                                        f"{root} — outros usuários desta máquina podem ter acesso. Confira as "
                                        "permissões da pasta."))
            probe = self._paths.cache / f".probe-{os.getpid()}"
            try:
                probe.write_bytes(b"ok")
                probe.unlink()
                items.append(ReviewItem("data_writable", OK, "Pasta de dados gravável", "Backups e anexos podem ser salvos."))
            except OSError as exc:
                items.append(ReviewItem("data_writable", ERROR, "Pasta de dados sem permissão de escrita",
                                        f"{exc.__class__.__name__}: confira as permissões de {self._paths.root}."))
            items.append(self._backup_item())
            items.append(self._export_item(conn))
            items.extend(self._ai_items(ai_status, keys))
            items.append(ReviewItem("logs", OK, "Logs sem conteúdo pessoal",
                                    f"{self._paths.logs} guarda só eventos técnicos: sem chaves, sem textos da IA."))
            return items

        return self._gateway.submit(work)

    def _backup_item(self) -> ReviewItem:
        last = backups.latest_backup(self._paths)
        if last is None:
            return ReviewItem("backups", WARNING, "Nenhum backup", "Crie um backup na página Backup.")
        age = utc_now() - parse_iso(last.created_at)
        if age > BACKUP_STALE:
            return ReviewItem("backups", WARNING, "Backup antigo", f"O último backup tem {age.days} dias.")
        return ReviewItem("backups", OK, "Backup recente", f"Último backup: {last.path.name}.")

    @staticmethod
    def _export_item(conn: sqlite3.Connection) -> ReviewItem:
        row = conn.execute("SELECT occurred_at FROM audit_log WHERE event_type = 'backup.exported'"
                           " ORDER BY id DESC LIMIT 1").fetchone()
        if row is None:
            return ReviewItem("backup_copy", WARNING, "Nenhuma cópia fora do computador",
                              "Se o disco falhar, os backups locais vão junto. Use \"Copiar para…\" (ex.: pendrive).")
        return ReviewItem("backup_copy", OK, "Cópia externa feita", f"Última cópia: {row[0][:10]}.")

    @staticmethod
    def _ai_items(config: ai_rules.AIConfig | None, keys: list[str]) -> list[ReviewItem]:
        items: list[ReviewItem] = []
        if config is None or not config.enabled:
            items.append(ReviewItem("ai", OK, "IA desligada", "Nenhum dado é enviado a provedores de IA."))
        elif ai_rules.is_local(config.endpoint):
            items.append(ReviewItem("ai", OK, "IA local", f"{config.endpoint}: os pedidos não saem desta máquina."))
        else:
            items.append(ReviewItem("ai", WARNING, "IA externa configurada",
                                    f"{config.endpoint}: o texto dos pedidos sai do seu computador."))
        for host in (config.consented_hosts if config else ()):
            items.append(ReviewItem("ai_consent", WARNING, f"Consentimento de envio: {host}",
                                    "Você autorizou enviar pedidos a este endereço.", "revoke_consent", host))
        for provider in keys:
            items.append(ReviewItem("ai_key", OK, f"Chave salva: {provider}",
                                    "No Gerenciador de Credenciais do Windows (nunca em arquivo).", "remove_key",
                                    provider))
        return items
