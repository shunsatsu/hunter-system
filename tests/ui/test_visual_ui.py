"""Fase 5 na interface: notificações (modos, histórico, sino), área central, avisos, atalhos e painel."""

from __future__ import annotations

from dataclasses import replace

import pytest
from PySide6.QtCore import Qt

from hunter_system.ui.main_window import MainWindow
from hunter_system.ui.widgets.notifications import MAX_TOASTS, Motion, Presentation, SystemOverlay, ToastHost

pytestmark = pytest.mark.ui


def _set_mode(window: MainWindow, **changes) -> None:  # noqa: ANN003
    window._store._current = replace(window._store.current, **changes)


def _unread(window: MainWindow) -> int:
    return window.services.notifications.unread_count().result()


def test_notify_routes_by_priority_and_records_history(window: MainWindow, qtbot, messages) -> None:
    window.notify("level_up", "Nível aumentado", ["Nível 2"], origin="progression")
    window.notify("achievement_unlocked", "Conquista", ["Primeiro passo"])
    window.notify("item_obtained", "Item obtido", ["Moldura"])
    assert messages.kinds == ["level_up", "achievement_unlocked"]  # baixa prioridade: só histórico
    qtbot.waitUntil(lambda: _unread(window) == 3, timeout=5000)
    qtbot.waitUntil(lambda: "(3)" in window.bell.text(), timeout=5000)
    qtbot.waitUntil(lambda: window.dashboard.today["unread"][0].text() == "3", timeout=5000)


def test_repeated_notification_is_ignored(window: MainWindow, qtbot, messages) -> None:
    for _ in range(3):
        window.notify("result", "Mesmo aviso", ["x"])
    assert len(messages.items) == 1
    qtbot.waitUntil(lambda: _unread(window) == 1, timeout=5000)


def test_modes_important_and_silent(window: MainWindow, qtbot, messages) -> None:
    _set_mode(window, notifications_mode="important")
    window.notify("achievement_unlocked", "Conquista A")
    window.notify("skill_unlocked", "Desbloqueada")
    assert messages.kinds == ["skill_unlocked"]
    _set_mode(window, notifications_mode="silent")
    window.notify("boss_cleared", "Boss")
    assert messages.kinds == ["skill_unlocked"]
    assert "Boss" in window.statusBar().currentMessage()  # a ação nunca fica sem resposta
    qtbot.waitUntil(lambda: _unread(window) == 3, timeout=5000)


def test_dedupe_key_shows_only_once(window: MainWindow, qtbot, messages) -> None:
    window.notify("reevaluation_available", "Reavaliação", ["D"], dedupe_key="reeval:D")
    qtbot.waitUntil(lambda: len(messages.items) == 1, timeout=5000)
    window.notifications._recent.clear()  # simula outra sessão
    window.notify("reevaluation_available", "Reavaliação", ["D"], dedupe_key="reeval:D")
    qtbot.wait(300)
    assert len(messages.items) == 1


def test_notifications_page_mark_read(window: MainWindow, qtbot) -> None:
    window.notify("item_obtained", "Item 1")
    window.notify("item_obtained", "Item 2")
    qtbot.waitUntil(lambda: _unread(window) == 2, timeout=5000)
    window.show_page("notifications")
    page = window.notifications_page
    qtbot.waitUntil(lambda: page.table.rowCount() == 2, timeout=5000)
    page.table.selectRow(0)
    assert page.mark_btn.isEnabled()
    page.mark_btn.click()
    qtbot.waitUntil(lambda: _unread(window) == 1, timeout=5000)
    page.only_unread.setChecked(True)
    qtbot.waitUntil(lambda: page.table.rowCount() == 1, timeout=5000)
    page.mark_all_btn.click()
    qtbot.waitUntil(lambda: page.table.rowCount() == 0 and _unread(window) == 0, timeout=5000)
    qtbot.waitUntil(lambda: "(" not in window.bell.text(), timeout=5000)


def test_shortcuts_and_grouped_navigation(window: MainWindow, qtbot) -> None:
    window.show_page("settings")
    qtbot.keyClick(window, Qt.Key.Key_1, Qt.KeyboardModifier.ControlModifier)
    assert window.current_page_key() == "dashboard"
    qtbot.keyClick(window, Qt.Key.Key_N, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert window.current_page_key() == "notifications"
    header = window.nav.item(0)
    assert not header.flags() & Qt.ItemFlag.ItemIsSelectable
    window.bell.click()
    assert window.current_page_key() == "notifications"


def test_overlay_queue_and_dismiss(qtbot) -> None:
    from PySide6.QtWidgets import QWidget

    host = QWidget()
    host.resize(900, 600)
    qtbot.addWidget(host)
    host.show()
    overlay = SystemOverlay(host)
    still = Motion(animate=False, reduce_effects=False)
    overlay.present(Presentation("▲", "Nível aumentado", ("Nível 2",), "#facc15", 60), still)
    overlay.present(Presentation("★", "Conquista", ("A",), "#facc15", 60), still)
    assert overlay.isVisible() and overlay.current.title == "Nível aumentado" and overlay.pending() == 1
    assert overlay.title.text() == "NÍVEL AUMENTADO"
    qtbot.keyClick(overlay, Qt.Key.Key_Escape)
    assert overlay.current.title == "Conquista" and overlay.pending() == 0
    overlay.dismiss()
    assert overlay.current is None and not overlay.isVisible()
    # Some sozinho depois do tempo.
    overlay.present(Presentation("●", "Rápido", (), "#22d3ee", 0.2), still)
    qtbot.waitUntil(lambda: overlay.current is None, timeout=3000)


def test_toasts_stack_and_expire(qtbot) -> None:
    from PySide6.QtWidgets import QWidget

    host = QWidget()
    host.resize(900, 600)
    qtbot.addWidget(host)
    host.show()
    toasts = ToastHost(host)
    still = Motion(animate=False)
    for i in range(MAX_TOASTS + 2):
        toasts.push(Presentation("●", f"Aviso {i}", ("x",), "#22d3ee", 0.3), still)
    assert len(toasts.toasts) == MAX_TOASTS
    tops = [t.y() for t in toasts.toasts]
    assert tops == sorted(tops) and len(set(tops)) == MAX_TOASTS  # empilhados sem sobreposição
    qtbot.waitUntil(lambda: not toasts.toasts, timeout=5000)


def test_real_presentation_through_window(window: MainWindow, qtbot, monkeypatch) -> None:
    # Desfaz o gancho da fixture: usa a área central e os avisos de verdade, sem animação.
    monkeypatch.undo()
    _set_mode(window, animations_enabled=False)
    window.notify("rank_up", "Rank alcançado", ["Rank D"])
    assert window.overlay.isVisible() and window.overlay.current.title == "Rank alcançado"
    window.notify("achievement_unlocked", "Conquista nova", ["x"])
    assert len(window.toasts.toasts) == 1
    window.overlay.clear()
    window.toasts.clear()


def test_accent_comes_from_settings_not_from_profile_theme(window: MainWindow) -> None:
    """v0.6.0: a cor do app é escolhida em Configurações; o tema da coleção não muda mais a cor."""
    from PySide6.QtWidgets import QApplication

    from hunter_system.services.practice_service import Profile
    from hunter_system.ui.theme import current_tokens

    window._on_profile(Profile("Aprendiz", None, None, "#f59e0b"))
    assert window.character_page.title_text() == "Aprendiz"
    assert window.dashboard.status.title_value.text() == "Aprendiz"
    assert current_tokens().accent != "#f59e0b"
    window.save_settings(replace(window._store.current, accent_color="custom", custom_color="#f59e0b"))
    assert current_tokens().accent == "#f59e0b"
    assert "#f59e0b" in QApplication.instance().styleSheet()
    window.save_settings(replace(window._store.current, accent_color="verde"))
    assert current_tokens().accent != "#f59e0b"
