"""Tutoriais de uso: primeira visita, ligar/desligar, rever e o diálogo passo a passo."""

from __future__ import annotations

import pytest

from hunter_system.bootstrap.settings import load_settings
from hunter_system.content.tutorials import TUTORIALS, tutorial_for
from hunter_system.ui.dialogs.tutorial_dialog import TutorialDialog
from hunter_system.ui.main_window import MainWindow

pytestmark = pytest.mark.ui


def _ready(window: MainWindow, qtbot) -> None:  # noqa: ANN001
    qtbot.waitUntil(lambda: window._tutorials_ready, timeout=10_000)


def test_every_page_has_a_tutorial(window: MainWindow) -> None:
    assert set(window.page_keys) == set(TUTORIALS)
    for tutorial in TUTORIALS.values():
        assert tutorial.title and len(tutorial.steps) >= 2
        assert all(s.title and len(s.text) > 20 for s in tutorial.steps)


def test_first_visit_shows_once_and_is_saved(window: MainWindow, qtbot, app_paths) -> None:  # noqa: ANN001
    _ready(window, qtbot)
    assert window.shown_tutorials == [tutorial_for("dashboard")]
    window.show_page("skills")
    window.show_page("dashboard")
    window.show_page("skills")
    assert window.shown_tutorials == [tutorial_for("dashboard"), tutorial_for("skills")]
    saved, _ = load_settings(app_paths.settings_file)
    assert saved.seen_tutorials() == {"dashboard", "skills"}


def test_disabled_shows_nothing_but_f1_still_works(window: MainWindow, qtbot, app_paths) -> None:  # noqa: ANN001
    _ready(window, qtbot)
    window.set_tutorials_enabled(False)
    assert not window.settings_page.tutorials.isChecked()
    window.show_page("tracks")
    assert tutorial_for("tracks") not in window.shown_tutorials
    window.tutorial_btn.click()
    assert window.shown_tutorials[-1] == tutorial_for("tracks")
    assert load_settings(app_paths.settings_file)[0].tutorials_enabled is False


def test_reset_shows_again_and_settings_save_keeps_seen(window: MainWindow, qtbot, app_paths) -> None:  # noqa: ANN001
    _ready(window, qtbot)
    window.show_page("backup")
    # salvar o formulário de Configurações não pode esquecer o que já foi visto
    window.save_settings(window.settings_page.current())
    assert "backup" in window._store.current.seen_tutorials()
    window.settings_page.tutorials_reset_btn.click()
    assert window._store.current.seen_tutorials() == frozenset()
    window.show_page("history")
    window.show_page("backup")
    assert window.shown_tutorials.count(tutorial_for("backup")) == 2


def test_settings_checkbox_turns_off(window: MainWindow, qtbot) -> None:  # noqa: ANN001
    _ready(window, qtbot)
    window.settings_page.tutorials.setChecked(False)
    window.settings_page.save_btn.click()
    assert window._store.current.tutorials_enabled is False
    window.show_page("collection")
    assert tutorial_for("collection") not in window.shown_tutorials


def test_dialog_steps_and_auto_checkbox(qtbot) -> None:  # noqa: ANN001
    tutorial = tutorial_for("skills")
    changes: list[bool] = []
    d = TutorialDialog(tutorial, True)
    qtbot.addWidget(d)
    d.auto_changed.connect(changes.append)
    assert d.heading.text() == tutorial.steps[0].title
    assert not d.prev_btn.isEnabled()
    for _ in range(len(tutorial.steps) - 1):
        d.next_btn.click()
    assert d.index == len(tutorial.steps) - 1
    assert d.next_btn.text() == "Concluir"
    d.prev_btn.click()
    assert d.index == len(tutorial.steps) - 2
    d.auto.setChecked(False)
    assert changes == [False]
