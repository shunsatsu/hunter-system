"""Backup, validação e restauração (plano §9).

Formato do backup: um arquivo .zip com
    manifest.json            metadados + SHA-256 de cada arquivo
    system.db                cópia consistente feita pela API de backup do SQLite
    attachments/...          anexos

Regras:
- Nunca copiamos o arquivo .db "a quente": usamos Connection.backup().
- Todo backup passa por integrity_check antes de ser gravado.
- A restauração valida o zip inteiro ANTES de tocar em qualquer dado atual,
  cria um backup de segurança do estado atual e só então troca os arquivos.
- Os dados substituídos nunca são simplesmente apagados: se o backup de segurança
  não puder ser feito (ex.: banco atual danificado), os arquivos antigos são
  guardados em backups\\replaced-<data>\\.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path, PurePosixPath
from typing import IO, Any

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.clock import parse_iso, utc_now
from hunter_system.errors import BackupError, InvalidBackupError
from hunter_system.persistence.db import open_connection

log = logging.getLogger(__name__)

BACKUP_FORMAT = 1
MANIFEST_NAME = "manifest.json"
DB_ENTRY = "system.db"
ATTACHMENTS_PREFIX = "attachments/"
REASONS = frozenset({"manual", "auto", "pre-migration", "pre-restore"})
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_CHUNK = 1024 * 1024


@dataclass(frozen=True)
class BackupInfo:
    path: Path
    created_at: str
    reason: str
    app_version: str
    schema_version: int
    installation_id: str | None
    attachment_count: int
    size_bytes: int


@dataclass(frozen=True)
class BackupListing:
    path: Path
    info: BackupInfo | None
    error: str | None


@dataclass(frozen=True)
class RestoreReport:
    restored: BackupInfo
    safety_backup: Path | None
    replaced_files_dir: Path | None


# --------------------------------------------------------------------------- utilidades
def _sha256_stream(stream: IO[bytes]) -> str:
    h = hashlib.sha256()
    while chunk := stream.read(_CHUNK):
        h.update(chunk)
    return h.hexdigest()


def _sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return _sha256_stream(f)


def _unique_path(folder: Path, stem: str, suffix: str = ".zip") -> Path:
    candidate = folder / f"{stem}{suffix}"
    n = 1
    while candidate.exists():
        candidate = folder / f"{stem}-{n}{suffix}"
        n += 1
    return candidate


def _read_installation_id(conn: sqlite3.Connection) -> str | None:
    try:
        row = conn.execute("SELECT value FROM app_meta WHERE key = 'installation_id'").fetchone()
    except sqlite3.OperationalError:
        return None
    return row[0] if row else None


def _check_safe_name(name: str) -> None:
    p = PurePosixPath(name)
    if (
        not name
        or p.is_absolute()
        or ".." in p.parts
        or "\\" in name
        or ":" in name
        or not (name in (MANIFEST_NAME, DB_ENTRY) or name.startswith(ATTACHMENTS_PREFIX))
    ):
        raise InvalidBackupError(f"O backup contém um caminho não permitido: {name!r}")


def _parse_manifest(raw: bytes) -> dict[str, Any]:
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidBackupError("O manifesto do backup está ilegível.") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != BACKUP_FORMAT:
        raise InvalidBackupError("Formato de backup desconhecido.")
    required = {
        "created_at": str,
        "reason": str,
        "app_version": str,
        "schema_version": int,
        "files": dict,
    }
    for key, typ in required.items():
        if type(manifest.get(key)) is not typ:
            raise InvalidBackupError(f"Manifesto do backup sem o campo '{key}' válido.")
    if manifest["reason"] not in REASONS:
        raise InvalidBackupError("Manifesto do backup com motivo desconhecido.")
    files = manifest["files"]
    if DB_ENTRY not in files:
        raise InvalidBackupError("O backup não contém o banco de dados.")
    for name, digest in files.items():
        _check_safe_name(name)
        if not isinstance(digest, str) or not _SHA256.match(digest):
            raise InvalidBackupError(f"Hash inválido no manifesto para {name!r}.")
    try:
        parse_iso(manifest["created_at"])
    except ValueError as exc:
        raise InvalidBackupError("Data inválida no manifesto do backup.") from exc
    return manifest


def _info(path: Path, manifest: dict[str, Any]) -> BackupInfo:
    return BackupInfo(
        path=path,
        created_at=manifest["created_at"],
        reason=manifest["reason"],
        app_version=manifest["app_version"],
        schema_version=manifest["schema_version"],
        installation_id=manifest.get("installation_id"),
        attachment_count=sum(1 for n in manifest["files"] if n.startswith(ATTACHMENTS_PREFIX)),
        size_bytes=path.stat().st_size,
    )


def _check_database_file(db_file: Path, *, expected_version: int, max_schema_version: int) -> None:
    conn = sqlite3.connect(db_file)
    try:
        integrity = [r[0] for r in conn.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise InvalidBackupError("O banco dentro do backup falhou na verificação de integridade.")
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise InvalidBackupError("O banco dentro do backup tem referências inválidas.")
    except sqlite3.DatabaseError as exc:
        raise InvalidBackupError("O banco dentro do backup está danificado.") from exc
    finally:
        conn.close()
    if version != expected_version:
        raise InvalidBackupError("A versão do banco não confere com o manifesto do backup.")
    if version > max_schema_version:
        raise InvalidBackupError(
            f"Este backup é de uma versão mais nova do SYSTEM (banco v{version}); "
            f"este aplicativo suporta até a v{max_schema_version}."
        )


# --------------------------------------------------------------------------- criação
def create_backup(
    conn: sqlite3.Connection, paths: AppPaths, *, reason: str, app_version: str
) -> BackupInfo:
    if reason not in REASONS:
        raise ValueError(f"Motivo de backup inválido: {reason!r}")
    if conn.in_transaction:
        raise BackupError("Não é possível criar backup no meio de uma transação.")
    paths.ensure()

    now = utc_now()
    final = _unique_path(paths.backups, f"system-{now.astimezone():%Y%m%d-%H%M%S}-{reason}")

    with tempfile.TemporaryDirectory(dir=paths.cache, prefix="backup-") as tmp_str:
        tmp = Path(tmp_str)
        snapshot = tmp / DB_ENTRY
        dest = sqlite3.connect(snapshot)
        try:
            conn.backup(dest)
            integrity = [r[0] for r in dest.execute("PRAGMA integrity_check")]
            if integrity != ["ok"]:
                raise BackupError("O banco atual falhou na verificação de integridade; backup cancelado.")
            schema_version = int(dest.execute("PRAGMA user_version").fetchone()[0])
            installation_id = _read_installation_id(dest)
        finally:
            dest.close()

        attachments = (
            sorted(p for p in paths.attachments.rglob("*") if p.is_file())
            if paths.attachments.exists()
            else []
        )
        files = {DB_ENTRY: _sha256_file(snapshot)}
        for p in attachments:
            files[ATTACHMENTS_PREFIX + p.relative_to(paths.attachments).as_posix()] = _sha256_file(p)

        manifest = {
            "format": BACKUP_FORMAT,
            "created_at": now.isoformat(timespec="seconds"),
            "reason": reason,
            "app_version": app_version,
            "schema_version": schema_version,
            "installation_id": installation_id,
            "files": files,
        }

        partial = tmp / "backup.zip.partial"
        with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(MANIFEST_NAME, json.dumps(manifest, indent=2, ensure_ascii=False))
            zf.write(snapshot, DB_ENTRY)
            for p in attachments:
                zf.write(p, ATTACHMENTS_PREFIX + p.relative_to(paths.attachments).as_posix())
        os.replace(partial, final)

    log.info("Backup criado: %s (%s)", final.name, reason)
    return _info(final, manifest)


# --------------------------------------------------------------------------- validação
def validate_backup(zip_path: Path, *, max_schema_version: int) -> BackupInfo:
    """Confere o backup inteiro sem alterar nada. Levanta InvalidBackupError se houver problema."""
    if not zip_path.is_file():
        raise InvalidBackupError("Arquivo de backup não encontrado.")
    if not zipfile.is_zipfile(zip_path):
        raise InvalidBackupError("O arquivo não é um backup do SYSTEM (zip inválido).")
    try:
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            for name in names:
                _check_safe_name(name)
            if len(names) != len(set(names)):
                raise InvalidBackupError("O backup contém arquivos duplicados.")
            if MANIFEST_NAME not in names:
                raise InvalidBackupError("O backup não tem manifesto.")
            bad = zf.testzip()
            if bad is not None:
                raise InvalidBackupError(f"Arquivo corrompido dentro do backup: {bad}")
            manifest = _parse_manifest(zf.read(MANIFEST_NAME))

            expected = set(manifest["files"]) | {MANIFEST_NAME}
            if set(names) != expected:
                extra = sorted(set(names) - expected)
                missing = sorted(expected - set(names))
                raise InvalidBackupError(
                    f"Conteúdo do backup não confere com o manifesto (faltando: {missing}, sobrando: {extra})."
                )
            for name, digest in manifest["files"].items():
                with zf.open(name) as f:
                    if _sha256_stream(f) != digest:
                        raise InvalidBackupError(f"O arquivo {name!r} foi alterado depois do backup.")

            with tempfile.TemporaryDirectory(prefix="hunter-validate-") as tmp:
                db_file = Path(tmp) / DB_ENTRY
                with zf.open(DB_ENTRY) as src, db_file.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                _check_database_file(
                    db_file,
                    expected_version=manifest["schema_version"],
                    max_schema_version=max_schema_version,
                )
    except zipfile.BadZipFile as exc:
        raise InvalidBackupError("O arquivo de backup está corrompido.") from exc
    return _info(zip_path, manifest)


def read_backup_info(zip_path: Path) -> BackupInfo:
    """Leitura rápida só do manifesto (para listar). Não substitui validate_backup."""
    try:
        with zipfile.ZipFile(zip_path) as zf:
            return _info(zip_path, _parse_manifest(zf.read(MANIFEST_NAME)))
    except KeyError as exc:
        raise InvalidBackupError("O backup não tem manifesto.") from exc
    except (zipfile.BadZipFile, OSError) as exc:
        raise InvalidBackupError("Não foi possível ler o arquivo de backup.") from exc


def list_backups(paths: AppPaths) -> list[BackupListing]:
    if not paths.backups.exists():
        return []
    listings: list[BackupListing] = []
    for zip_path in paths.backups.glob("*.zip"):
        try:
            listings.append(BackupListing(zip_path, read_backup_info(zip_path), None))
        except InvalidBackupError as exc:
            listings.append(BackupListing(zip_path, None, str(exc)))

    def sort_key(item: BackupListing) -> float:
        if item.info is not None:
            return parse_iso(item.info.created_at).timestamp()
        return item.path.stat().st_mtime

    return sorted(listings, key=sort_key, reverse=True)


def latest_backup(paths: AppPaths, reason: str | None = None) -> BackupInfo | None:
    for item in list_backups(paths):
        if item.info is not None and (reason is None or item.info.reason == reason):
            return item.info
    return None


def auto_backup_due(paths: AppPaths, interval: timedelta = timedelta(hours=24)) -> bool:
    last = latest_backup(paths, reason="auto")
    return last is None or utc_now() - parse_iso(last.created_at) >= interval


def apply_retention(paths: AppPaths, keep: int) -> list[Path]:
    """Mantém só os `keep` backups automáticos mais recentes. Nunca remove manuais nem de segurança."""
    if keep < 1:
        raise ValueError("keep deve ser pelo menos 1")
    autos = [i for i in list_backups(paths) if i.info is not None and i.info.reason == "auto"]
    removed: list[Path] = []
    for item in autos[keep:]:
        try:
            item.path.unlink()
            removed.append(item.path)
            log.info("Backup automático antigo removido pela retenção: %s", item.path.name)
        except OSError:
            log.warning("Não foi possível remover %s", item.path, exc_info=True)
    return removed


# --------------------------------------------------------------------------- restauração
def restore_backup(
    zip_path: Path, paths: AppPaths, *, max_schema_version: int, app_version: str
) -> RestoreReport:
    """Substitui banco e anexos pelos do backup.

    PRÉ-CONDIÇÃO: nenhuma conexão com o banco atual pode estar aberta.
    """
    info = validate_backup(zip_path, max_schema_version=max_schema_version)
    paths.ensure()
    stamp = utc_now().astimezone().strftime("%Y%m%d-%H%M%S")

    safety: Path | None = None
    if paths.db.exists():
        try:
            conn = open_connection(paths.db)
            try:
                safety = create_backup(conn, paths, reason="pre-restore", app_version=app_version).path
            finally:
                conn.close()
        except Exception:  # noqa: BLE001 - banco atual pode estar danificado; guardamos os arquivos crus abaixo
            log.warning("Backup de segurança antes da restauração falhou", exc_info=True)

    staging = Path(tempfile.mkdtemp(dir=paths.cache, prefix=f"restore-{stamp}-"))
    new_dir = staging / "new"
    old_dir = staging / "old"
    new_dir.mkdir()
    old_dir.mkdir()

    try:
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():
                if name == MANIFEST_NAME:
                    continue
                _check_safe_name(name)
                target = new_dir.joinpath(*PurePosixPath(name).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(name) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)

        moved: list[tuple[Path, Path]] = []
        placed_db = placed_attachments = False
        try:
            for suffix in ("", "-wal", "-shm"):
                current = Path(f"{paths.db}{suffix}")
                if current.exists():
                    dest = old_dir / current.name
                    os.replace(current, dest)
                    moved.append((current, dest))
            if paths.attachments.exists():
                dest = old_dir / "attachments"
                os.replace(paths.attachments, dest)
                moved.append((paths.attachments, dest))

            os.replace(new_dir / DB_ENTRY, paths.db)
            placed_db = True
            new_attachments = new_dir / "attachments"
            if new_attachments.exists():
                os.replace(new_attachments, paths.attachments)
            else:
                paths.attachments.mkdir(parents=True, exist_ok=True)
            placed_attachments = True
        except OSError as exc:
            _rollback_swap(paths, moved, placed_db=placed_db, placed_attachments=placed_attachments)
            raise BackupError(
                f"Não foi possível trocar os arquivos durante a restauração; os dados atuais foram mantidos. ({exc})"
            ) from exc

        replaced_dir: Path | None = None
        if safety is None and any(old_dir.iterdir()):
            replaced_dir = _unique_path(paths.backups, f"replaced-{stamp}", suffix="")
            os.replace(old_dir, replaced_dir)
            log.warning("Arquivos substituídos preservados em %s", replaced_dir)
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    log.info("Backup restaurado: %s", zip_path.name)
    return RestoreReport(restored=info, safety_backup=safety, replaced_files_dir=replaced_dir)


def _rollback_swap(
    paths: AppPaths, moved: list[tuple[Path, Path]], *, placed_db: bool, placed_attachments: bool
) -> None:
    try:
        if placed_attachments and paths.attachments.exists():
            shutil.rmtree(paths.attachments)
        if placed_db:
            paths.db.unlink(missing_ok=True)
        for original, moved_to in reversed(moved):
            os.replace(moved_to, original)
    except OSError:
        log.critical("Falha ao desfazer a troca de arquivos da restauração", exc_info=True)
