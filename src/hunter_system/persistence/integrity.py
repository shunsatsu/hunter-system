"""Verificação de integridade completa (Fase 7).

Somente leitura: nenhuma verificação altera o banco ou os anexos. Cada verificação devolve
"ok", "warning" (algo a observar) ou "error" (dado inconsistente ou adulterado).

Limite honesto (ADR-0007): isto detecta alterações acidentais ou feitas por fora do app sem
cuidado. Quem controla o computador pode reescrever tudo de forma coerente.
"""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from hunter_system.persistence import audit
from hunter_system.persistence.migrations.runner import latest_version, migrate

OK, WARNING, ERROR = "ok", "warning", "error"
MAX_DETAILS = 20
_CHUNK = 1024 * 1024


@dataclass(frozen=True)
class Check:
    code: str  # database, foreign_keys, schema, protections, audit_chain, ledgers, attachments
    status: str
    summary: str
    details: tuple[str, ...] = ()


@dataclass(frozen=True)
class IntegrityReport:
    checks: tuple[Check, ...]

    @property
    def status(self) -> str:
        found = {c.status for c in self.checks}
        return ERROR if ERROR in found else WARNING if WARNING in found else OK

    def by_code(self, code: str) -> Check:
        return next(c for c in self.checks if c.code == code)


def _limit(items: list[str]) -> tuple[str, ...]:
    if len(items) > MAX_DETAILS:
        return (*items[:MAX_DETAILS], f"… e mais {len(items) - MAX_DETAILS}.")
    return tuple(items)


@lru_cache(maxsize=1)
def expected_triggers() -> dict[str, str]:
    """Gatilhos de proteção que um banco atualizado deve ter (nome → SQL), de um banco de referência em memória."""
    ref = sqlite3.connect(":memory:", autocommit=True)
    ref.row_factory = sqlite3.Row
    try:
        ref.execute("PRAGMA foreign_keys = ON")
        migrate(ref)
        return {r["name"]: _norm(r["sql"]) for r in ref.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")}
    finally:
        ref.close()


def _norm(sql: str | None) -> str:
    return " ".join((sql or "").split())


# ------------------------------------------------------------------ verificações
def check_database(conn: sqlite3.Connection) -> Check:
    rows = [r[0] for r in conn.execute("PRAGMA integrity_check")]
    if rows == ["ok"]:
        return Check("database", OK, "Estrutura do arquivo do banco íntegra (integrity_check completo).")
    return Check("database", ERROR, "O arquivo do banco tem páginas ou índices danificados.", _limit(rows))


def check_foreign_keys(conn: sqlite3.Connection) -> Check:
    rows = conn.execute("PRAGMA foreign_key_check").fetchall()
    if not rows:
        return Check("foreign_keys", OK, "Todas as referências entre tabelas apontam para registros existentes.")
    details = [f"Tabela {r[0]}, linha {r[1]} → {r[2]} inexistente" for r in rows]
    return Check("foreign_keys", ERROR, f"{len(rows)} referência(s) quebrada(s).", _limit(details))


def check_schema(conn: sqlite3.Connection) -> Check:
    version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    latest = latest_version()
    if version != latest:
        return Check("schema", ERROR, f"Banco na versão {version}; este app espera a versão {latest}.")
    return Check("schema", OK, f"Banco na versão {version} (a mais recente).")


def check_protections(conn: sqlite3.Connection) -> Check:
    """Os gatilhos append-only/imutáveis existem e não foram trocados."""
    expected = expected_triggers()
    actual = {r[0]: _norm(r[1]) for r in conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'")}
    problems = [f"Proteção ausente: {name}" for name in sorted(set(expected) - set(actual))]
    problems += [f"Proteção alterada: {name}" for name in sorted(expected) if name in actual and actual[name] != expected[name]]
    problems += [f"Gatilho desconhecido: {name}" for name in sorted(set(actual) - set(expected))]
    if problems:
        return Check("protections", ERROR, "As proteções contra alteração do histórico foram mexidas.", _limit(problems))
    return Check("protections", OK, f"{len(expected)} proteções de histórico (append-only) presentes e intactas.")


def check_audit_chain(conn: sqlite3.Connection) -> Check:
    problems = audit.verify_chain(conn)
    total = audit.count_events(conn)
    if problems:
        return Check("audit_chain", ERROR, "A cadeia de hashes da auditoria foi quebrada.", _limit(problems))
    return Check("audit_chain", OK, f"Cadeia de auditoria íntegra ({total} registros).")


def check_ledgers(conn: sqlite3.Connection) -> Check:
    """Cada atividade tem exatamente o XP do ledger que diz ter (e zero se estornada)."""
    problems: list[str] = []
    rows = conn.execute(
        "SELECT a.id, a.uuid, a.xp_awarded, a.reversed_at,"
        " COALESCE((SELECT SUM(amount) FROM xp_ledger x WHERE x.source_type = 'activity' AND x.source_ref = a.uuid), 0)"
        "   AS granted,"
        " COALESCE((SELECT SUM(amount) FROM xp_ledger x WHERE x.source_type = 'activity_reversal'"
        "   AND x.source_ref = a.uuid), 0) AS removed"
        " FROM activity a")
    for r in rows:
        if r["granted"] != r["xp_awarded"]:
            problems.append(f"Atividade {r['id']}: registra {r['xp_awarded']} XP, mas o ledger tem {r['granted']}.")
        expected_removed = -r["xp_awarded"] if r["reversed_at"] else 0
        if r["removed"] != expected_removed:
            problems.append(f"Atividade {r['id']}: estorno no ledger ({r['removed']}) não confere.")
    orphans = conn.execute(
        "SELECT COUNT(*) FROM xp_ledger x WHERE x.source_type IN ('activity', 'activity_reversal')"
        " AND NOT EXISTS (SELECT 1 FROM activity a WHERE a.uuid = x.source_ref)").fetchone()[0]
    if orphans:
        problems.append(f"{orphans} lançamento(s) de XP sem atividade correspondente.")
    total = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM xp_ledger").fetchone()[0]
    if total < 0:
        problems.append(f"XP total negativo ({total}).")
    for attribute, points in conn.execute("SELECT attribute, SUM(points) FROM attribute_ledger GROUP BY attribute"):
        if points < 0:
            problems.append(f"Atributo {attribute} com pontos negativos ({points}).")
    if problems:
        return Check("ledgers", ERROR, "XP/atributos não conferem com as atividades.", _limit(problems))
    count = conn.execute("SELECT COUNT(*) FROM activity").fetchone()[0]
    return Check("ledgers", OK, f"XP e atributos conferem com as {count} atividade(s) registradas.")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK):
            h.update(chunk)
    return h.hexdigest()


def check_attachments(conn: sqlite3.Connection, attachments_dir: Path, *, only_ids: set[int] | None = None) -> Check:
    errors: list[str] = []
    rows = conn.execute("SELECT id, sha256, original_name, size, rel_path FROM attachment ORDER BY id").fetchall()
    if only_ids is not None:
        rows = [r for r in rows if r["id"] in only_ids]
    known: set[Path] = set()
    root = attachments_dir.resolve()
    for r in rows:
        path = (attachments_dir / r["rel_path"]).resolve()
        if root not in path.parents:
            errors.append(f"Anexo {r['id']} ({r['original_name']}): caminho fora da pasta de anexos.")
            continue
        known.add(path)
        if not path.is_file():
            errors.append(f"Anexo {r['id']} ({r['original_name']}): arquivo não encontrado.")
        elif path.stat().st_size != r["size"] or _sha256(path) != r["sha256"]:
            errors.append(f"Anexo {r['id']} ({r['original_name']}): conteúdo alterado (SHA-256 não confere).")
    extra = sorted(p for p in attachments_dir.rglob("*") if p.is_file() and p.resolve() not in known) \
        if attachments_dir.exists() and only_ids is None else []
    if errors:
        return Check("attachments", ERROR, "Anexos ausentes ou alterados.", _limit(errors))
    if extra:
        return Check("attachments", WARNING, f"{len(extra)} arquivo(s) na pasta de anexos que o banco não conhece.",
                     _limit([p.name for p in extra]))
    return Check("attachments", OK, f"{len(rows)} anexo(s) presentes e com SHA-256 conferido.")


def run_checks(conn: sqlite3.Connection, attachments_dir: Path) -> IntegrityReport:
    checks = [check_database(conn)]
    if checks[0].status == ERROR:
        # Banco danificado: as demais leituras podem falhar ou enganar.
        return IntegrityReport(tuple(checks))
    for fn in (check_foreign_keys, check_schema, check_protections, check_audit_chain, check_ledgers):
        try:
            checks.append(fn(conn))
        except sqlite3.DatabaseError as exc:
            checks.append(Check(fn.__name__.removeprefix("check_"), ERROR, f"Não foi possível verificar: {exc}"))
    checks.append(check_attachments(conn, attachments_dir))
    return IntegrityReport(tuple(checks))
