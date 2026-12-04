"""Testes do protótipo de compatibilidade (pytest + pytest-qt)."""

from pathlib import Path

from compat_probe import ProbeWindow, db_checks_passed, run_db_checks


def test_db_checks_without_qt(tmp_path: Path) -> None:
    results = run_db_checks(tmp_path)
    assert db_checks_passed(results), results


def test_window_animates_and_db_runs_off_ui_thread(qtbot) -> None:
    win = ProbeWindow()
    qtbot.addWidget(win)
    win.show()
    with qtbot.waitSignal(win.all_done, timeout=10_000):
        win.start()
    assert win.bar.value() == 100
    assert win.db_results is not None
    assert win.db_results.get("ran_off_ui_thread") is True
    assert db_checks_passed(win.db_results), win.db_results
    win.worker.shutdown()
