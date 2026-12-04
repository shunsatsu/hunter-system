from collections.abc import Iterator
from pathlib import Path

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import SettingsStore, load_settings
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.system_service import SystemService
from hunter_system.ui.main_window import MainWindow

pytestmark = pytest.mark.ui


@pytest.fixture
def window(qtbot, app_paths: AppPaths, monkeypatch: pytest.MonkeyPatch) -> Iterator[MainWindow]:
    store = SettingsStore(app_paths.settings_file)
    store.load()
    gw = DatabaseGateway(app_paths.db)
    win = MainWindow(SystemService(app_paths, gw, lambda: store.current), store, app_paths)
    # Nenhum diálogo modal pode abrir durante os testes.
    monkeypatch.setattr(win, "_show_info", lambda text: None)
    monkeypatch.setattr(win, "_show_error", lambda text: pytest.fail(f"erro exibido: {text}"))
    qtbot.addWidget(win)
    win.show()
    with qtbot.waitSignal(win.startup_finished, timeout=10_000) as blocker:
        win.start()
    assert blocker.args == [True]
    yield win
    gw.shutdown()


def test_navigation_has_all_sections(window: MainWindow) -> None:
    assert window.page_keys == [
        "dashboard", "character", "missions", "skills", "disciplines", "history", "backup", "settings",
    ]
    window.nav.setCurrentRow(6)
    assert window.stack.currentWidget() is window.backup_page


def test_dashboard_shows_status(window: MainWindow, qtbot) -> None:
    qtbot.waitUntil(lambda: window.dashboard.values["integrity"].text() == "OK", timeout=5000)
    assert "v1" in window.dashboard.values["schema"].text()
    assert window.dashboard.events.count() >= 2


def test_create_backup_adds_row(window: MainWindow, qtbot) -> None:
    qtbot.waitUntil(lambda: window.backup_page.table.rowCount() == 1, timeout=5000)  # backup automático
    with qtbot.waitSignal(window.refreshed, timeout=10_000):
        with qtbot.waitSignal(window.backup_finished, timeout=10_000):
            window.backup_page.create_btn.click()
    assert window.backup_page.table.rowCount() == 2


def test_restore_selected_backup(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    qtbot.waitUntil(lambda: window.backup_page.table.rowCount() == 1, timeout=5000)
    monkeypatch.setattr(window, "_confirm", lambda title, text: True)
    window.backup_page.table.selectRow(0)
    assert window.backup_page.restore_btn.isEnabled()
    with qtbot.waitSignal(window.restore_finished, timeout=10_000) as blocker:
        window.backup_page.restore_btn.click()
    assert blocker.args == [True]
    qtbot.waitUntil(lambda: window.backup_page.table.rowCount() == 2, timeout=5000)  # + backup de segurança


def test_cancelled_restore_does_nothing(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    qtbot.waitUntil(lambda: window.backup_page.table.rowCount() == 1, timeout=5000)
    monkeypatch.setattr(window, "_confirm", lambda title, text: False)
    window.backup_page.table.selectRow(0)
    window.backup_page.restore_btn.click()
    qtbot.wait(300)
    assert window.backup_page.table.rowCount() == 1


def test_settings_are_saved(window: MainWindow, app_paths: AppPaths) -> None:
    page = window.settings_page
    page.reduce_effects.setChecked(True)
    page.retention.setValue(5)
    page.save_btn.click()
    saved, warnings = load_settings(app_paths.settings_file)
    assert saved.reduce_effects is True and saved.backup_retention == 5
    assert warnings == []
    assert window.brand.graphicsEffect() is None
