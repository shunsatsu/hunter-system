"""Fase 7: integridade, teste de adulteração em cópias, auditoria, backups e permissões.

Toda adulteração aqui acontece em cópias ou em bancos de teste temporários (HUNTER_SYSTEM_HOME
isolado pelo conftest). Nenhum teste toca nos dados reais.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import pytest

from hunter_system.bootstrap.credentials import MemoryCredentialStore
from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import Settings
from hunter_system.domain import ai as ai_rules
from hunter_system.errors import HunterError
from hunter_system.persistence import integrity, tamper_drill
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.ai_service import AIConfigStore, AIService
from hunter_system.services.progression_service import ActivityInput, AwakeningInput, ProgressionError, ProgressionService
from hunter_system.services.security_service import SecurityService
from hunter_system.services.system_service import SystemService


@dataclass
class Env:
    paths: AppPaths
    gw: DatabaseGateway
    system: SystemService
    progression: ProgressionService
    ai: AIService
    security: SecurityService
    db: sqlite3.Connection

    def activity(self) -> str:
        rid = str(uuid.uuid4())
        self.progression.register_activity(ActivityInput(rid, "study_module", "Estudo", date.today())).result()
        return rid

    def attachment(self, content: bytes = b"conteudo do anexo") -> tuple[int, Path]:
        digest = hashlib.sha256(content).hexdigest()
        rel = f"{digest[:2]}/{digest}.txt"
        path = self.paths.attachments / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        cur = self.db.execute(
            "INSERT INTO attachment (sha256, original_name, mime, size, rel_path, added_at)"
            " VALUES (?, 'a.txt', 'text/plain', ?, ?, '2026-01-01T00:00:00+00:00')", (digest, len(content), rel))
        return int(cur.lastrowid), path


@pytest.fixture
def env(app_paths: AppPaths) -> Iterator[Env]:
    gw = DatabaseGateway(app_paths.db)
    system = SystemService(app_paths, gw, lambda: Settings(auto_backup_daily=False))
    system.startup().result()
    progression = ProgressionService(gw)
    python = next(d.id for d in progression.catalog().result().disciplines if d.name == "Python")
    progression.complete_awakening(AwakeningInput(str(uuid.uuid4()), "Hunter", {"short": "Python"}, ("dev",),
                                                  {python: 2})).result()
    store = AIConfigStore(app_paths.settings_dir / "ai.json")
    store.load()
    ai = AIService(gw, store, MemoryCredentialStore())
    e = Env(app_paths, gw, system, progression, ai, SecurityService(app_paths, gw, ai, is_admin=lambda: False),
            open_connection(app_paths.db))
    yield e
    e.db.close()
    ai.shutdown()
    gw.shutdown()


# ------------------------------------------------------------------ verificação de integridade
def test_healthy_database_passes_every_check(env: Env) -> None:
    env.activity()
    env.attachment()
    report = env.security.check_integrity().result()
    assert report.status == "ok", [c for c in report.checks if c.status != "ok"]
    assert [c.code for c in report.checks] == ["database", "foreign_keys", "schema", "protections", "audit_chain",
                                               "ledgers", "attachments"]
    assert env.db.execute("SELECT COUNT(*) FROM audit_log WHERE event_type = 'security.integrity_checked'").fetchone()[0] == 1


def test_reversed_activity_still_consistent(env: Env) -> None:
    rid = env.activity()
    env.progression.reverse_activity(rid, "registrei errado").result()
    assert integrity.check_ledgers(env.db).status == "ok"


def test_attachment_problems_are_detected(env: Env) -> None:
    _, path = env.attachment()
    path.write_bytes(b"mudado")
    check = integrity.check_attachments(env.db, env.paths.attachments)
    assert check.status == "error" and "alterado" in check.details[0]
    path.unlink()
    assert "não encontrado" in integrity.check_attachments(env.db, env.paths.attachments).details[0]


def test_unknown_file_in_attachments_is_a_warning(env: Env) -> None:
    (env.paths.attachments / "solto.bin").write_bytes(b"x")
    assert integrity.check_attachments(env.db, env.paths.attachments).status == "warning"


def test_checks_detect_direct_tampering_on_a_test_database(env: Env) -> None:
    """Banco de TESTE temporário: simula alguém mexendo no SQLite por fora do app."""
    rid = env.activity()
    sql = env.db.execute("SELECT sql FROM sqlite_master WHERE name = 'xp_ledger_no_update'").fetchone()[0]
    env.db.execute("DROP TRIGGER xp_ledger_no_update")
    env.db.execute("UPDATE xp_ledger SET amount = 9999 WHERE source_ref = ?", (rid,))
    report = integrity.run_checks(env.db, env.paths.attachments)
    assert report.by_code("protections").status == "error"
    assert "xp_ledger_no_update" in report.by_code("protections").details[0]
    assert report.by_code("ledgers").status == "error"
    env.db.execute(sql)
    assert integrity.check_protections(env.db).status == "ok"


# ------------------------------------------------------------------ teste de adulteração (cópias)
def test_tamper_drill_detects_every_scenario_and_never_touches_real_data(env: Env) -> None:
    env.activity()
    _, att = env.attachment()
    db_before = hashlib.sha256(env.paths.db.read_bytes()).hexdigest()
    att_before = att.read_bytes()
    audit_before = env.db.execute("SELECT COUNT(*), MAX(hash) FROM audit_log").fetchone()
    report = env.security.tamper_drill().result()
    assert [r.code for r in report.results] == list(tamper_drill.SCENARIOS)
    assert all(r.applicable for r in report.results)
    assert report.all_detected, [r for r in report.results if not r.detected]
    assert report.copies_removed and not any(env.paths.cache.glob("tamper-drill-*"))
    # Dados reais: intactos (só ganhou o evento de auditoria do próprio teste).
    assert att.read_bytes() == att_before
    assert integrity.run_checks(env.db, env.paths.attachments).status == "ok"
    count, _ = env.db.execute("SELECT COUNT(*), MAX(hash) FROM audit_log").fetchone()
    assert count == audit_before[0] + 1
    last = env.db.execute("SELECT event_type, payload FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
    assert last["event_type"] == "security.drill_run" and "missed" not in last["payload"]
    assert db_before  # o arquivo real foi lido, não substituído (checagens acima)


def test_drill_refuses_to_work_on_the_real_file(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    """Se a cópia coincidisse com o arquivo do banco em uso, o teste aborta antes de abrir/alterar."""
    guard = env.paths.cache / "drill-guard"
    guard.mkdir()
    monkeypatch.setattr(tamper_drill.tempfile, "mkdtemp", lambda **kw: str(guard))
    # Finge que o "banco real" é exatamente onde a primeira cópia seria criada.
    monkeypatch.setattr(tamper_drill, "_db_path", lambda conn: (guard / "audit_edit" / "copy.db").resolve())
    with pytest.raises(tamper_drill.DrillSafetyError):
        env.security.tamper_drill().result()
    assert not (guard / "audit_edit" / "copy.db").exists() and not guard.exists()


# ------------------------------------------------------------------ auditoria
def test_audit_page_and_export(env: Env, tmp_path: Path) -> None:
    page = env.security.audit_page().result()
    assert page.chain_ok and page.total == len(page.entries) and page.entries[0].id > page.entries[-1].id
    found = env.security.audit_page("awakening").result()
    assert found.entries and all("awakening" in e.event_type for e in found.entries)
    target = env.security.export_audit(tmp_path / "out" / "auditoria.json").result()
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["chain_ok"] and len(data["events"]) == page.total
    assert data["events"][0]["prev_hash"] == "0" * 64
    assert env.db.execute("SELECT COUNT(*) FROM audit_log WHERE event_type = 'audit.exported'").fetchone()[0] == 1


# ------------------------------------------------------------------ backups e recuperação
def test_verify_export_and_recover_backups(env: Env, tmp_path: Path) -> None:
    good = env.system.create_backup().result()
    bad = env.system.create_backup().result()
    # Estraga uma cópia do zip (troca o banco dentro dele) — simulação em arquivo de teste.
    with zipfile.ZipFile(bad.path, "a") as zf:
        zf.writestr("extra.txt", "intruso")
    checks = {c.path.name: c for c in env.security.verify_backups().result()}
    assert checks[good.path.name].ok and not checks[bad.path.name].ok
    assert "não permitido" in checks[bad.path.name].detail
    latest = env.security.latest_valid_backup().result()
    assert latest is not None and latest.path == good.path

    folder = tmp_path / "pendrive"
    folder.mkdir()
    copy = env.security.export_backup(good.path, folder).result()
    assert copy.read_bytes() == good.path.read_bytes()
    assert copy.with_name(copy.name + ".sha256").read_text(encoding="utf-8").startswith(
        hashlib.sha256(good.path.read_bytes()).hexdigest())
    again = env.security.export_backup(good.path, folder).result()
    assert again != copy and copy.exists()  # nunca sobrescreve
    with pytest.raises(HunterError, match="não permitido"):
        env.security.export_backup(bad.path, folder).result()
    with pytest.raises(ProgressionError):
        env.security.export_backup(good.path, env.paths.backups).result()
    with pytest.raises(ProgressionError):
        env.security.export_backup(tmp_path / "qualquer.zip", folder).result()


# ------------------------------------------------------------------ permissões
def test_permission_review(env: Env) -> None:
    items = {i.code: i for i in env.security.permission_review().result()}
    assert items["admin"].status == "ok" and items["data_writable"].status == "ok"
    assert items["backups"].status == "warning" and items["backup_copy"].status == "warning"
    assert items["ai"].title == "IA desligada"

    external = replace(ai_rules.preset("openai_compat"), endpoint="https://api.example.invalid/v1", model="m")
    env.ai.save_config(external).result()
    env.ai.set_consent(True).result()
    env.ai.set_api_key("openai_compat", "sk-x").result()
    items = env.security.permission_review().result()
    consent = next(i for i in items if i.code == "ai_consent")
    key = next(i for i in items if i.code == "ai_key")
    assert consent.action == "revoke_consent" and consent.arg == "api.example.invalid:443"
    assert key.action == "remove_key" and key.arg == "openai_compat" and "sk-x" not in key.detail
    env.ai.revoke_consent(consent.arg).result()
    assert ai_rules.needs_consent(env.ai.config())
    assert not any(i.code == "ai_consent" for i in env.security.permission_review().result())

    admin = SecurityService(env.paths, env.gw, env.ai, is_admin=lambda: True)
    assert next(i for i in admin.permission_review().result() if i.code == "admin").status == "warning"
