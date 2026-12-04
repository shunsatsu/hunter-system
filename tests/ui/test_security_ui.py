"""Fase 7 na interface: página Segurança (diálogos substituídos pelos ganchos da janela)."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from hunter_system.domain import ai as ai_rules
from hunter_system.ui.main_window import MainWindow

pytestmark = pytest.mark.ui


def _wait(window: MainWindow, qtbot, action) -> list:  # noqa: ANN001
    with qtbot.waitSignal(window.security_finished, timeout=20_000) as blocker:
        action()
    return blocker.args


def test_integrity_check_and_drill(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    page = window.security_page
    window.show_page("security")  # carrega auditoria e permissões
    qtbot.waitUntil(lambda: page.review.rowCount() > 0 and not page._busy, timeout=10_000)
    assert _wait(window, qtbot, page.check_btn.click) == [True]
    qtbot.waitUntil(lambda: page.checks.rowCount() == 7, timeout=10_000)
    assert "íntegro" in page.integrity_state.text().lower()
    page.checks.selectRow(4)
    assert "Sem detalhes" in page.check_detail.toPlainText()

    monkeypatch.setattr(window, "_confirm", lambda title, text: True)
    assert _wait(window, qtbot, page.drill_btn.click) == [True]
    assert page.checks.rowCount() == 6
    assert "detectados" in page.integrity_state.text() and "sim" in page.integrity_state.text()
    texts = [page.checks.item(r, 2).text() for r in range(6)]
    assert not any(t.startswith("NÃO") for t in texts)


def test_drill_needs_confirmation(window: MainWindow, monkeypatch: pytest.MonkeyPatch) -> None:
    called = []
    monkeypatch.setattr(window, "_confirm", lambda title, text: False)
    monkeypatch.setattr(window.services.security, "tamper_drill", lambda: called.append(1))
    window.security_page.drill_btn.click()
    assert called == []


def test_audit_view_and_export(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:  # noqa: ANN001
    page = window.security_page
    assert _wait(window, qtbot, lambda: window.security.load_audit()) == [True]
    assert page.audit.rowCount() >= 1 and "Cadeia íntegra" in page.audit_state.text()
    page.audit_query.setText("database")
    assert _wait(window, qtbot, page.audit_search_btn.click) == [True]
    assert all("database" in page.audit.item(r, 1).text() for r in range(page.audit.rowCount()))

    target = tmp_path / "auditoria.json"
    monkeypatch.setattr(window, "_pick_save_file", lambda title, default, flt: target)
    assert _wait(window, qtbot, page.audit_export_btn.click) == [True]
    assert json.loads(target.read_text(encoding="utf-8"))["chain_ok"] is True


def test_backups_verify_copy_and_recover(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch,  # noqa: ANN001
                                         tmp_path: Path) -> None:
    window.services.system.create_backup().result()
    page = window.security_page
    assert _wait(window, qtbot, page.verify_btn.click) == [True]
    assert page.backups.rowCount() == 2 and not page.export_btn.isEnabled()  # automático + manual
    page.backups.selectRow(0)
    assert page.export_btn.isEnabled()
    folder = tmp_path / "pendrive"
    folder.mkdir()
    monkeypatch.setattr(window, "_pick_folder", lambda title: folder)
    assert _wait(window, qtbot, page.export_btn.click) == [True]
    assert len(list(folder.glob("*.zip"))) == 1 and len(list(folder.glob("*.sha256"))) == 1

    restores = []
    monkeypatch.setattr(window, "_confirm", lambda title, text: True)
    monkeypatch.setattr(window.backup, "run_restore", lambda path, then_startup: restores.append(path))
    assert _wait(window, qtbot, page.recover_btn.click) == [True]
    assert len(restores) == 1 and restores[0].suffix == ".zip"


def test_permission_review_and_revoke(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    ai = window.services.ai
    ai.save_config(replace(ai_rules.preset("openai_compat"), endpoint="https://api.example.invalid/v1", model="m")).result()
    ai.set_consent(True).result()
    page = window.security_page
    assert _wait(window, qtbot, page.review_btn.click) == [True]
    row = next(r for r in range(page.review.rowCount()) if "Consentimento" in page.review.item(r, 1).text())
    page.review.selectRow(row)
    assert page.action_btn.isEnabled() and page.action_btn.text() == "Revogar consentimento"
    monkeypatch.setattr(window, "_confirm", lambda title, text: True)
    assert _wait(window, qtbot, page.action_btn.click) == [True]
    assert ai_rules.needs_consent(ai.config())
    assert not any("Consentimento" in page.review.item(r, 1).text() for r in range(page.review.rowCount()))
