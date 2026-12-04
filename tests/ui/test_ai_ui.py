"""Fase 6 na interface: página do agente de IA (contra o servidor falso local)."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from hunter_system.domain import ai as rules
from hunter_system.ui.dialogs.ai_dialog import AIConfigDialog, AIConfigResult
from hunter_system.ui.main_window import MainWindow

pytestmark = pytest.mark.ui

QUIZ = {"questions": [{"prompt": "Qual é imutável?", "options": ["list", "tuple"], "correct_index": 1,
                       "explanation": "tuple"}]}


def _configure(window: MainWindow, qtbot, monkeypatch, result: AIConfigResult) -> None:  # noqa: ANN001
    monkeypatch.setattr(window, "_ask_ai_config", lambda config, has_key: result)
    with qtbot.waitSignal(window.ai_finished, timeout=10_000) as blocker:
        window.ai.configure()
    assert blocker.args == [True]
    qtbot.waitUntil(lambda: window.ai_page._status is not None and window.ai_page._status.config == window.services.ai.config(),
                    timeout=5000)


@pytest.fixture
def connected(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch, fake) -> MainWindow:  # noqa: ANN001
    config = replace(rules.preset("lmstudio"), endpoint=fake[1], timeout_s=5)
    _configure(window, qtbot, monkeypatch, AIConfigResult(config, None, False, False))
    window._fake = fake[0]
    return window


def test_page_starts_off_and_explains(window: MainWindow, qtbot) -> None:  # noqa: ANN001
    window.show_page("ai")
    page = window.ai_page
    qtbot.waitUntil(lambda: page._status is not None, timeout=5000)
    assert "desligada" in page.state_label.text().lower()
    assert not page.send_btn.isEnabled() and not page.test_btn.isEnabled()
    assert page.skill_combo.count() > 1  # habilidades carregadas para o formulário


def test_explain_shows_labeled_answer(connected: MainWindow, qtbot) -> None:  # noqa: ANN001
    page = connected.ai_page
    assert page.send_btn.isEnabled()
    connected._fake.replies.append("Uma variável guarda um valor.")
    page.task_combo.setCurrentIndex(page.task_combo.findData("explain"))
    page.text.setPlainText("O que é uma variável?")
    with qtbot.waitSignal(connected.ai_finished, timeout=10_000) as blocker:
        page.send_btn.click()
    assert blocker.args == [True]
    assert page.answer.toPlainText() == "Uma variável guarda um valor."
    assert "Gerado por IA" in page.answer_meta.text()
    qtbot.waitUntil(lambda: page._status.used_today == 1, timeout=5000)


def test_quiz_suggestion_import(connected: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    page = connected.ai_page
    connected._fake.replies.append(json.dumps(QUIZ))
    page.task_combo.setCurrentIndex(page.task_combo.findData("quiz"))
    page.skill_combo.setCurrentIndex(1)
    with qtbot.waitSignal(connected.ai_finished, timeout=10_000):
        page.send_btn.click()
    qtbot.waitUntil(lambda: page.suggestions.count() == 1, timeout=5000)
    page.suggestions.setCurrentRow(0)
    assert "SUGESTÃO DA IA" in page.suggestion_view.toPlainText()
    assert page.import_btn.isEnabled()
    monkeypatch.setattr(connected, "_confirm", lambda title, text: True)
    with qtbot.waitSignal(connected.ai_finished, timeout=10_000) as blocker:
        page.import_btn.click()
    assert blocker.args == [True]
    qtbot.waitUntil(lambda: page.suggestions.count() == 0, timeout=5000)


def test_connection_failure_is_explained_not_fatal(window: MainWindow, qtbot, monkeypatch) -> None:  # noqa: ANN001
    config = replace(rules.preset("lmstudio"), endpoint="http://127.0.0.1:9/v1", timeout_s=15)
    _configure(window, qtbot, monkeypatch, AIConfigResult(config, None, False, False))
    with qtbot.waitSignal(window.ai_finished, timeout=30_000) as blocker:
        window.ai_page.test_btn.click()
    assert blocker.args == [False]
    assert "conectar" in window.ai_page.answer.toPlainText()
    assert window.ai_page.test_btn.isEnabled()  # não fica travado


def test_external_endpoint_blocks_until_consent(window: MainWindow, qtbot, monkeypatch) -> None:  # noqa: ANN001
    config = replace(rules.preset("openai_compat"), endpoint="https://api.example.invalid/v1", model="m")
    _configure(window, qtbot, monkeypatch, AIConfigResult(config, "sk-teste", False, False))
    page = window.ai_page
    assert "consentimento" in page.state_label.text().lower() and not page.send_btn.isEnabled()
    qtbot.waitUntil(lambda: page._status.has_key, timeout=5000)
    _configure(window, qtbot, monkeypatch, AIConfigResult(window.services.ai.config(), None, False, True))
    qtbot.waitUntil(lambda: not page._status.needs_consent, timeout=5000)
    assert page.send_btn.isEnabled()


def test_config_dialog(qtbot) -> None:  # noqa: ANN001
    dialog = AIConfigDialog(rules.AIConfig(), has_key=False)
    qtbot.addWidget(dialog)
    assert dialog.validate() is None  # desligada é válida
    dialog.provider.setCurrentIndex(dialog.provider.findData("lmstudio"))
    assert dialog.endpoint.text() == "http://localhost:1234/v1" and dialog.model.text() == "qwen/qwen3-4b-2507"
    assert dialog.consent.isHidden()
    dialog.endpoint.setText("http://api.example.com/v1")
    assert "https" in (dialog.validate() or "")
    dialog.endpoint.setText("https://api.example.com/v1")
    assert not dialog.consent.isHidden()
    dialog.consent.setChecked(True)
    dialog.key.setText("  sk-abc  ")
    result = dialog.result_value()
    assert result.consent and result.key == "sk-abc" and result.config.provider == "lmstudio"
    assert dialog.validate() is None
