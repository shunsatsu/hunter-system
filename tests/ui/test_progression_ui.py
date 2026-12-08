import uuid
from datetime import date

import pytest
from PySide6.QtWidgets import QDialog

from hunter_system.services.progression_service import (
    ActivityInput,
    AwakeningInput,
    Catalog,
    CharacterOverview,
)
from hunter_system.ui.dialogs.activity_dialog import ActivityDialog
from hunter_system.ui.dialogs.awakening_dialog import AwakeningDialog
from hunter_system.ui.main_window import MainWindow

pytestmark = pytest.mark.ui


def _awakening_input(catalog: Catalog) -> AwakeningInput:
    python = next(d.id for d in catalog.disciplines if d.name == "Python")
    return AwakeningInput(
        request_id=str(uuid.uuid4()),
        name="Kael",
        goals={"short": "Dominar Python"},
        interest_area_codes=("dev",),
        self_assessment={python: 2},
        weekly_hours=8,
        weekly_days=4,
    )


def _awaken(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(window, "_ask_awakening", lambda catalog, name: _awakening_input(catalog))
    with qtbot.waitSignal(window.awakening_finished, timeout=10_000) as blocker:
        window.start_awakening()
    assert blocker.args == [True]
    qtbot.waitUntil(lambda: window._overview is not None and window._overview.awakened, timeout=5000)


def test_character_page_starts_pending(window: MainWindow) -> None:
    assert not window.character_page.pending.isHidden()
    assert window.character_page.content.isHidden()


def test_awakening_flow(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch, messages) -> None:
    _awaken(window, qtbot, monkeypatch)
    title, lines = messages.find("DESPERTAR CONCLUÍDO")
    assert "RANK OBTIDO: E" in lines
    # Fase 5: o Despertar é importante (área central) e o novo rank vira notificação própria, uma única vez.
    assert "awakening_completed" in messages.kinds
    qtbot.waitUntil(lambda: "rank_up" in messages.kinds, timeout=5000)
    page = window.character_page
    assert page.content.isVisible() or not page.content.isHidden()
    assert page.status.name_value.text() == "KAEL"
    assert page.rank_value() == "E"
    assert page.level_value() == 1
    # v0.8.0: o Painel mostra a mesma janela STATUS
    assert window.dashboard.status.rank_hex.rank() == "E"
    assert page.attribute_value("knowledge") == "10"
    qtbot.waitUntil(lambda: "E" in window.reevaluation_page.current.text(), timeout=5000)


def test_register_activity_and_reverse(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch, messages) -> None:
    _awaken(window, qtbot, monkeypatch)

    def ask(rules, catalog: Catalog, overview: CharacterOverview) -> ActivityInput:
        python = next(d.id for d in catalog.disciplines if d.name == "Python")
        return ActivityInput(
            request_id=str(uuid.uuid4()), rule_code="exercise", title="Lista de exercícios",
            occurred_on=overview.today, discipline_id=python,
        )

    monkeypatch.setattr(window, "_ask_activity", ask)
    with qtbot.waitSignal(window.activity_finished, timeout=10_000):
        window.register_activity()
    title, lines = messages.last
    assert title == "NÍVEL AUMENTADO"
    assert lines[0] == "+100 XP — Exercício ou laboratório"
    assert "Nível 1 → 2" in lines

    qtbot.waitUntil(lambda: window.history_page.activities.rowCount() == 1, timeout=5000)
    qtbot.waitUntil(lambda: window.character_page.level_value() == 2, timeout=5000)
    assert window.character_page.attribute_value("technical") == "11"  # 10 + √2

    window.history_page.activities.selectRow(0)
    assert window.history_page.reverse_btn.isEnabled()
    monkeypatch.setattr(window, "_ask_reversal_reason", lambda title: "registrei errado")
    with qtbot.waitSignal(window.reversal_finished, timeout=10_000):
        window.history_page.reverse_btn.click()
    assert messages.last[0] == "ATIVIDADE ESTORNADA"
    qtbot.waitUntil(lambda: window.character_page.level_value() == 1, timeout=5000)
    qtbot.waitUntil(lambda: window.history_page.ledger.rowCount() == 2, timeout=5000)
    status = window.history_page.activities.item(0, 5).text()
    assert status.startswith("Estornada")


def test_disciplines_page_lists_catalog_and_self_assessment(window: MainWindow, qtbot, monkeypatch) -> None:
    _awaken(window, qtbot, monkeypatch)
    table = window.disciplines_page.table
    qtbot.waitUntil(lambda: table.rowCount() > 50, timeout=5000)
    rows = {table.item(r, 1).text(): table.item(r, 5).text() for r in range(table.rowCount())}
    assert rows["Python"].startswith("2")
    window.disciplines_page.only_active.setChecked(True)
    assert table.rowCount() == 0  # ninguém tem XP ainda


def test_daily_cap_setting(window: MainWindow, qtbot) -> None:
    page = window.settings_page
    qtbot.waitUntil(lambda: page.daily_cap.isEnabled(), timeout=5000)
    assert page.daily_cap.value() == 500
    page.daily_cap.setValue(300)
    page.cap_btn.click()
    qtbot.waitUntil(lambda: window._overview is not None and window._overview.daily_cap == 300, timeout=5000)


def test_reevaluation_shows_rank_d_criteria(window: MainWindow, qtbot, monkeypatch) -> None:
    _awaken(window, qtbot, monkeypatch)
    table = window.reevaluation_page.table
    qtbot.waitUntil(lambda: table.rowCount() == 2, timeout=5000)
    statuses = [table.item(r, 3).text() for r in range(2)]
    assert statuses == ["Pendente", "Pendente"]
    assert not window.reevaluation_page.start_btn.isEnabled()
    assert window.reevaluation_page.blockers.text()


# ------------------------------------------------------------------ diálogos isolados
@pytest.fixture
def catalog(window: MainWindow) -> Catalog:
    return window.services.progression.catalog().result()


def test_awakening_dialog_validates_and_collects(qtbot, catalog: Catalog) -> None:
    dlg = AwakeningDialog(catalog)
    qtbot.addWidget(dlg)
    dlg.go_next()
    assert dlg.step == 0 and dlg.error.text()  # nome obrigatório
    dlg.name.setText("Aria")
    dlg.go_next()
    dlg.go_next()
    assert dlg.step == 1 and dlg.error.text()  # objetivo obrigatório
    dlg.goals["long"].setText("Arquiteta de soluções")
    dlg.go_next()
    dlg.go_next()
    assert dlg.step == 2 and dlg.error.text()  # área obrigatória
    dlg.area_checks["data"].setChecked(True)
    dlg.go_next()
    assert dlg.step == 3
    sql_id = next(d.id for d in catalog.disciplines if d.name == "SQL")
    dlg._combos[sql_id].setCurrentIndex(3)
    for _ in range(3):
        dlg.go_next()
    assert dlg.step == 6 and "Aria" in dlg.summary.text()
    dlg.go_next()
    assert dlg.result() == QDialog.DialogCode.Accepted
    data = dlg.result_input()
    assert data.name == "Aria" and data.interest_area_codes == ("data",)
    assert data.self_assessment[sql_id] == 3


def test_activity_dialog_collects(qtbot, catalog: Catalog, window: MainWindow) -> None:
    rules = window.services.progression.activity_rules().result()
    overview = window.services.progression.overview().result()
    dlg = ActivityDialog(rules, catalog, overview)
    qtbot.addWidget(dlg)
    dlg.save_btn.click()
    assert dlg.error.text()  # título obrigatório
    dlg.title.setText("Capítulo 2")
    dlg.discipline.setEditText("disciplina que não existe")
    dlg.save_btn.click()
    assert "lista" in dlg.error.text()
    linux = next(d.id for d in catalog.disciplines if d.name == "Linux")
    dlg.select_discipline(linux)
    dlg.rule.setCurrentIndex(dlg.rule.findData("assessment"))
    dlg.duration.setValue(45)
    dlg.save_btn.click()
    assert dlg.result() == QDialog.DialogCode.Accepted
    data = dlg.result_input()
    assert (data.rule_code, data.discipline_id, data.duration_min) == ("assessment", linux, 45)
    assert data.occurred_on == overview.today and isinstance(data.occurred_on, date)
