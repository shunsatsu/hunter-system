from __future__ import annotations

from collections.abc import Iterator

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import SettingsStore
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.progression_service import ProgressionService
from hunter_system.services.system_service import SystemService
from hunter_system.ui.main_window import MainWindow


class Messages:
    """Captura as mensagens do Sistema em vez de abrir diálogos."""

    def __init__(self) -> None:
        self.items: list[tuple[str, list[str]]] = []

    def __call__(self, title: str, lines: list[str]) -> None:
        self.items.append((title, lines))

    @property
    def last(self) -> tuple[str, list[str]]:
        return self.items[-1]


@pytest.fixture
def messages() -> Messages:
    return Messages()


@pytest.fixture
def window(qtbot, app_paths: AppPaths, monkeypatch: pytest.MonkeyPatch, messages: Messages) -> Iterator[MainWindow]:
    store = SettingsStore(app_paths.settings_file)
    store.load()
    gw = DatabaseGateway(app_paths.db)
    win = MainWindow(
        SystemService(app_paths, gw, lambda: store.current), ProgressionService(gw), store, app_paths
    )
    win.offer_awakening_on_startup = False
    # Nenhum diálogo modal pode abrir durante os testes.
    monkeypatch.setattr(win, "_show_info", lambda text: None)
    monkeypatch.setattr(win, "_show_error", lambda text: pytest.fail(f"erro exibido: {text}"))
    monkeypatch.setattr(win, "_show_system_message", messages)
    qtbot.addWidget(win)
    win.show()
    with qtbot.waitSignal(win.startup_finished, timeout=10_000) as blocker:
        win.start()
    assert blocker.args == [True]
    yield win
    gw.shutdown()
