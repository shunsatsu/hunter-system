"""v0.8.0: janelas do Sistema no estilo A3 (STATUS, MISSÃO DIÁRIA, PORTAIS) e zoom da interface."""

import uuid

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from hunter_system.services.progression_service import ActivityInput, Catalog, CharacterOverview
from hunter_system.ui.main_window import MainWindow
from hunter_system.ui.theme import ui_scale
from hunter_system.ui.widgets.rpg import ATTRIBUTE_ICONS, RpgWindow
from tests.ui.test_progression_ui import _awaken

pytestmark = pytest.mark.ui


def _activity(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    def ask(rules, catalog: Catalog, overview: CharacterOverview) -> ActivityInput:
        python = next(d.id for d in catalog.disciplines if d.name == "Python")
        return ActivityInput(request_id=str(uuid.uuid4()), rule_code="exercise", title="Lista de exercícios",
                             occurred_on=overview.today, discipline_id=python)

    monkeypatch.setattr(window, "_ask_activity", ask)
    with qtbot.waitSignal(window.activity_finished, timeout=10_000):
        window.register_activity()


def test_dashboard_is_rpg_windows_without_brackets(window: MainWindow, qtbot, monkeypatch) -> None:
    _awaken(window, qtbot, monkeypatch)
    _activity(window, qtbot, monkeypatch)
    d = window.dashboard
    status = d.status
    qtbot.waitUntil(lambda: status.level_number.level() == 2, timeout=5000)
    assert status.rank_hex.rank() == "E"
    assert status.name_value.text() == "KAEL"
    assert status.focus_value.text() == "Python"  # disciplina com mais XP
    assert "XP" in status.xp_bar.text()
    # os 7 atributos com ícone e sigla; o ganho de hoje aparece como +N
    assert set(status.attr_rows) == set(ATTRIBUTE_ICONS)
    assert {r.icon.abbr for r in status.attr_rows.values()} == {"INT", "CON", "LÓG", "RES", "DIS", "ADA", "TÉC"}
    assert any(r.delta.text().startswith("+") for r in status.attr_rows.values())
    assert len(status.slots) == 4
    # missões diárias com [x/y] e recompensas, sequência de dias
    qtbot.waitUntil(lambda: bool(d.quest_texts()), timeout=5000)
    assert all("[" in q and "/" in q for q in d.quest_texts())
    qtbot.waitUntil(lambda: any("Sequência: 1" in r for r in d.reward_texts()), timeout=5000)
    # títulos das janelas: sem colchetes
    titles = [w.title.text() for w in window.findChildren(RpgWindow)]
    assert "STATUS" in titles and "MISSÃO DIÁRIA" in titles and "PORTAIS" in titles
    assert not any("[" in x or "]" in x for x in titles)
    # Painel e Personagem não têm a moldura grande por fora; as outras páginas têm
    window.show_page("dashboard")
    assert window.frame._bare
    window.show_page("missions")
    assert not window.frame._bare


def test_character_page_uses_status_window(window: MainWindow, qtbot, monkeypatch) -> None:
    _awaken(window, qtbot, monkeypatch)
    page = window.character_page
    qtbot.waitUntil(lambda: page.rank_value() == "E", timeout=5000)
    assert page.status.details is not None and "XP total" in page.status.details.text()
    assert page.attribute_value("intelligence") == "10"


def test_portals_list_dungeons_and_enter(window: MainWindow, qtbot, monkeypatch) -> None:
    _awaken(window, qtbot, monkeypatch)
    d = window.dashboard
    qtbot.waitUntil(lambda: bool(d.gate_titles()), timeout=5000)
    assert all(t.startswith(("Dungeon:", "Boss:", "Laboratório:")) for t in d.gate_titles())
    first = d._dungeons[0]
    window.dashboard.mission_requested.emit(first.key)
    assert window.current_page_key() == "dungeons"


def test_zoom_shortcuts_wheel_and_settings(window: MainWindow, qtbot) -> None:
    assert window._store.current.font_scale == 100
    hex_w = window.dashboard.status.rank_hex.sizeHint().width()
    assert window.zoom(1) == 110
    assert window._store.current.font_scale == 110  # salvo
    assert ui_scale() == pytest.approx(1.1)
    assert window.settings_page.font_scale.value() == 110
    assert window.dashboard.status.rank_hex.sizeHint().width() > hex_w
    # Ctrl + roda do mouse
    target = window.dashboard.status
    event = QWheelEvent(QPointF(10, 10), QPointF(target.mapToGlobal(QPoint(10, 10))), QPoint(0, 0), QPoint(0, 120),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier, Qt.ScrollPhase.NoScrollPhase,
                        False)
    QApplication.sendEvent(target, event)
    assert window._store.current.font_scale == 120
    # limites e volta a 100%
    for _ in range(20):
        window.zoom(1)
    assert window._store.current.font_scale == 170
    assert window.zoom(0) == 100
    assert ui_scale() == pytest.approx(1.0)
