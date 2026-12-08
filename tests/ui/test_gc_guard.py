"""O GC só roda na thread da interface (ui/gc_guard.py)."""

from __future__ import annotations

import gc
import threading

from hunter_system.ui.gc_guard import MainThreadGC


class _Cycle:
    """Objeto em ciclo de referências: só o GC consegue liberar. Anota em qual thread morreu."""

    def __init__(self, seen: list[str]) -> None:
        self.me = self
        self.seen = seen

    def __del__(self) -> None:
        self.seen.append(threading.current_thread().name)


def test_guard_disables_automatic_gc_and_restores_state(qtbot) -> None:
    gc.enable()
    try:
        guard = MainThreadGC(interval_ms=50)
        assert not gc.isenabled()
        guard.stop()
        assert gc.isenabled()
    finally:
        gc.disable()  # estado usado pela suíte (tests/conftest.py)


def test_check_collects_on_the_ui_thread(qtbot) -> None:
    guard = MainThreadGC(interval_ms=60_000)
    try:
        guard.thresholds = (1, 0, 0)  # qualquer alocação já passa do limite da geração 0
        seen: list[str] = []
        _Cycle(seen)
        assert seen == []  # GC automático desligado: o ciclo ainda está vivo
        assert guard.check() == 0  # coleta da geração jovem, chamada daqui (thread principal)
        assert seen == [threading.main_thread().name]
    finally:
        guard.stop()


def test_check_does_nothing_below_thresholds(qtbot) -> None:
    guard = MainThreadGC(interval_ms=60_000)
    try:
        guard.thresholds = (10**9, 10**9, 10**9)
        assert guard.check() is None
    finally:
        guard.stop()


def test_timer_runs_check_by_itself(qtbot) -> None:
    guard = MainThreadGC(interval_ms=10)
    try:
        calls: list[int | None] = []
        original = guard.check
        guard._timer.timeout.disconnect(original)
        guard._timer.timeout.connect(lambda: calls.append(original()))
        qtbot.waitUntil(lambda: len(calls) >= 2, timeout=2000)
    finally:
        guard.stop()
