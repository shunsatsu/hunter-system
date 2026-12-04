"""Teste de adulteração controlado (modo auditoria, Fase 7).

Prova que as verificações de integridade funcionam **sem tocar nos seus dados**:
1. copia o banco (API de backup do SQLite) para uma pasta temporária, uma cópia por cenário;
2. adultera só a cópia, de um jeito específico;
3. roda a verificação na cópia e confere se a adulteração foi detectada;
4. apaga as cópias.

Garantias: o banco real só é *lido* (como origem da cópia); o caminho de cada cópia é conferido
contra o do banco real antes de abrir; anexos reais nunca são abertos para escrita — o cenário de
anexo usa um arquivo sintético criado dentro da pasta temporária.
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from hunter_system.persistence import integrity
from hunter_system.persistence.integrity import ERROR

SCENARIOS: tuple[str, ...] = (
    "audit_edit", "audit_delete", "protection_removed", "ledger_forged", "attachment_changed", "file_damaged",
)
# Verificação que deve acusar cada cenário.
EXPECTED: dict[str, str] = {
    "audit_edit": "audit_chain",
    "audit_delete": "audit_chain",
    "protection_removed": "protections",
    "ledger_forged": "ledgers",
    "attachment_changed": "attachments",
    "file_damaged": "database",
}


class DrillSafetyError(RuntimeError):
    """A cópia apontaria para o banco real: o teste é abortado sem fazer nada."""


@dataclass(frozen=True)
class DrillResult:
    code: str
    applicable: bool
    detected: bool
    expected_check: str
    detail: str


@dataclass(frozen=True)
class DrillReport:
    results: tuple[DrillResult, ...]
    copies_removed: bool

    @property
    def all_detected(self) -> bool:
        return all(r.detected for r in self.results if r.applicable)


def _db_path(conn: sqlite3.Connection) -> Path | None:
    for row in conn.execute("PRAGMA database_list"):
        if row[1] == "main" and row[2]:
            return Path(row[2]).resolve()
    return None


def _open_copy(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, autocommit=True)
    conn.row_factory = sqlite3.Row
    return conn


def _trigger_sql(conn: sqlite3.Connection, name: str) -> str:
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'trigger' AND name = ?", (name,)).fetchone()
    if row is None:
        raise RuntimeError(f"gatilho {name} não existe")
    return row[0]


def _without_trigger(conn: sqlite3.Connection, name: str, action: Callable[[], None]) -> None:
    """Desliga um gatilho só na cópia, aplica a adulteração e recoloca o gatilho igual ao original."""
    sql = _trigger_sql(conn, name)
    conn.execute(f"DROP TRIGGER {name}")
    action()
    conn.execute(sql)


# ------------------------------------------------------------------ cenários (cada um recebe só a cópia)
def _audit_edit(conn: sqlite3.Connection, _case: Path) -> str | None:
    first = conn.execute("SELECT MIN(id) FROM audit_log").fetchone()[0]
    if first is None:
        return None
    _without_trigger(conn, "audit_log_no_update", lambda: conn.execute(
        "UPDATE audit_log SET payload = '{\"adulterado\":true}' WHERE id = ?", (first,)))
    return "Conteúdo do primeiro registro de auditoria trocado (gatilho recolocado depois)."


def _audit_delete(conn: sqlite3.Connection, _case: Path) -> str | None:
    if conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] < 2:
        return None
    first = conn.execute("SELECT MIN(id) FROM audit_log").fetchone()[0]
    _without_trigger(conn, "audit_log_no_delete", lambda: conn.execute("DELETE FROM audit_log WHERE id = ?", (first,)))
    return "Primeiro registro de auditoria apagado (gatilho recolocado depois)."


def _protection_removed(conn: sqlite3.Connection, _case: Path) -> str | None:
    conn.execute("DROP TRIGGER xp_ledger_no_delete")
    return "Proteção 'xp_ledger_no_delete' removida."


def _ledger_forged(conn: sqlite3.Connection, _case: Path) -> str | None:
    row = conn.execute("SELECT uuid FROM activity ORDER BY id LIMIT 1").fetchone()
    ref = row[0] if row else str(uuid.uuid4())
    conn.execute(
        "INSERT INTO xp_ledger (op_id, created_at, amount, discipline_id, source_type, source_ref, rule_code,"
        " rule_version, reason) VALUES (?, '2000-01-01T00:00:00+00:00', 5000, NULL, 'activity', ?, NULL, NULL,"
        " 'forjado')", (f"drill:{uuid.uuid4()}", ref))
    return "Lançamento de 5000 XP inserido direto no ledger, sem atividade correspondente."


def _attachment_changed(conn: sqlite3.Connection, case: Path) -> str | None:
    folder = case / "attachments"
    content = b"arquivo sintetico do teste de adulteracao"
    rel = "drill/drill.bin"
    (folder / "drill").mkdir(parents=True)
    (folder / rel).write_bytes(content)
    cur = conn.execute(
        "INSERT INTO attachment (sha256, original_name, mime, size, rel_path, added_at)"
        " VALUES (?, 'drill.bin', 'application/octet-stream', ?, ?, '2000-01-01T00:00:00+00:00')",
        (hashlib.sha256(content).hexdigest(), len(content), rel))
    baseline = integrity.check_attachments(conn, folder, only_ids={int(cur.lastrowid)})
    if baseline.status != "ok":
        raise RuntimeError("anexo sintético não passou na verificação antes da adulteração")
    (folder / rel).write_bytes(content[:-1] + b"X")
    case.joinpath("attachment_id").write_text(str(cur.lastrowid), encoding="utf-8")
    return "Um byte de um anexo sintético foi alterado depois de registrado."


def _file_damaged(conn: sqlite3.Connection, case: Path) -> str | None:
    page_size = conn.execute("PRAGMA page_size").fetchone()[0]
    root = conn.execute("SELECT rootpage FROM sqlite_master WHERE type = 'table' AND name = 'audit_log'").fetchone()[0]
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()
    offset = (root - 1) * page_size + (100 if root == 1 else 0)
    with (case / "copy.db").open("r+b") as f:
        f.seek(offset)
        f.write(bytes([0xDE, 0xAD, 0xBE, 0xEF]) * 16)  # cabeçalho da página-raiz da auditoria vira lixo
    return "O cabeçalho de uma página do arquivo do banco foi sobrescrito (corrupção simulada)."


_ACTIONS: dict[str, Callable[[sqlite3.Connection, Path], str | None]] = {
    "audit_edit": _audit_edit,
    "audit_delete": _audit_delete,
    "protection_removed": _protection_removed,
    "ledger_forged": _ledger_forged,
    "attachment_changed": _attachment_changed,
    "file_damaged": _file_damaged,
}


def _detect(code: str, case: Path, attachments_dir: Path) -> tuple[bool, str]:
    expected = EXPECTED[code]
    try:
        conn = _open_copy(case / "copy.db")
        try:
            if code == "attachment_changed":
                att_id = int((case / "attachment_id").read_text(encoding="utf-8"))
                check = integrity.check_attachments(conn, case / "attachments", only_ids={att_id})
                return check.status == ERROR, check.summary
            report = integrity.run_checks(conn, attachments_dir)
        finally:
            conn.close()
    except sqlite3.DatabaseError as exc:
        # Abrir/ler a cópia já falhou: a corrupção foi percebida pelo SQLite.
        return expected == "database", f"O SQLite recusou o arquivo: {exc}"
    check = report.by_code(expected) if any(c.code == expected for c in report.checks) else None
    if check is None:
        return False, "verificação esperada não rodou"
    return check.status == ERROR, check.summary


def run_drill(source: sqlite3.Connection, workdir: Path, attachments_dir: Path) -> DrillReport:
    """Roda todos os cenários em cópias. `source` só é lido."""
    real = _db_path(source)
    workdir.mkdir(parents=True, exist_ok=True)
    results: list[DrillResult] = []
    tmp = Path(tempfile.mkdtemp(dir=workdir, prefix="tamper-drill-"))
    try:
        for code in SCENARIOS:
            case = tmp / code
            case.mkdir()
            copy_path = (case / "copy.db").resolve()
            if real is not None and copy_path == real:
                raise DrillSafetyError("A cópia apontaria para o banco real; teste abortado.")
            dest = sqlite3.connect(copy_path)
            try:
                source.backup(dest)
            finally:
                dest.close()
            conn = _open_copy(copy_path)
            try:
                if real is not None and _db_path(conn) == real:
                    raise DrillSafetyError("A cópia apontaria para o banco real; teste abortado.")
                detail = _ACTIONS[code](conn, case)
            finally:
                try:
                    conn.close()
                except sqlite3.Error:
                    pass
            if detail is None:
                results.append(DrillResult(code, False, False, EXPECTED[code], "Não aplicável a este banco (dados insuficientes)."))
                continue
            detected, summary = _detect(code, case, attachments_dir)
            results.append(DrillResult(code, True, detected, EXPECTED[code], f"{detail} → {summary}"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return DrillReport(tuple(results), not tmp.exists())
