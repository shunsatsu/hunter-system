from __future__ import annotations

from collections.abc import Iterator

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import SettingsStore
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services.container import build_services
from hunter_system.ui.main_window import MainWindow


class Messages:
    """Captura as mensagens do Sistema em vez de abrir diálogos."""

    def __init__(self) -> None:
        self.items: list[tuple[str, list[str]]] = []
        self.kinds: list[str] = []

    def __call__(self, title: str, lines: list[str], kind: str = "result") -> None:
        self.items.append((title, lines))
        self.kinds.append(kind)

    @property
    def last(self) -> tuple[str, list[str]]:
        return self.items[-1]

    def find(self, title: str) -> tuple[str, list[str]]:
        """Mensagem mais recente com esse título (notificações da sincronização podem chegar depois)."""
        return next(item for item in reversed(self.items) if item[0] == title)


@pytest.fixture
def messages() -> Messages:
    return Messages()


@pytest.fixture
def window(qtbot, app_paths: AppPaths, monkeypatch: pytest.MonkeyPatch, messages: Messages) -> Iterator[MainWindow]:
    store = SettingsStore(app_paths.settings_file)
    store.load()
    gw = DatabaseGateway(app_paths.db)
    win = MainWindow(build_services(app_paths, gw, lambda: store.current), store, app_paths)
    win.offer_awakening_on_startup = False
    # Nenhum diálogo modal pode abrir durante os testes.
    monkeypatch.setattr(win, "_show_info", lambda text: None)
    monkeypatch.setattr(win, "_show_error", lambda text: pytest.fail(f"erro exibido: {text}"))
    # Área central e avisos discretos são capturados juntos (a prioridade fica em messages.kinds).
    monkeypatch.setattr(win, "_show_system_message", messages)
    monkeypatch.setattr(win, "_show_toast", messages)
    # Tutoriais da primeira visita: registrados em vez de abrir a janela.
    win.shown_tutorials = []
    monkeypatch.setattr(win, "_show_tutorial", win.shown_tutorials.append)
    # Sons: registrados em vez de tocar.
    win.played_sounds = []
    monkeypatch.setattr(win, "_sound_event", lambda name: name and win.played_sounds.append(name))
    win.sound.backend = None
    qtbot.addWidget(win)
    win.show()
    with qtbot.waitSignal(win.startup_finished, timeout=10_000) as blocker:
        win.start()
    assert blocker.args == [True]
    yield win
    win.close()
    win.services.ai.shutdown()
    gw.shutdown()
