"""Ponte entre a thread do banco e a thread da interface.

`call_async(future, on_ok, on_error)` agenda os callbacks para rodarem na thread da
interface quando o Future terminar. Widgets só podem ser tocados nessa thread.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import Future
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal

log = logging.getLogger(__name__)

OnOk = Callable[[Any], None]
OnError = Callable[[BaseException], None]


class _Bridge(QObject):
    done = Signal(object, object, object)  # future, on_ok, on_error

    def __init__(self) -> None:
        super().__init__()
        self.done.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    @staticmethod
    def _deliver(future: Future[Any], on_ok: OnOk, on_error: OnError | None) -> None:
        try:
            result = future.result()
        except BaseException as exc:  # noqa: BLE001 - repassado ao tratador
            if on_error is None:
                log.error("Operação em segundo plano falhou", exc_info=exc)
            else:
                on_error(exc)
            return
        on_ok(result)


_bridge: _Bridge | None = None


def call_async(future: Future[Any], on_ok: OnOk, on_error: OnError | None = None) -> None:
    global _bridge
    if _bridge is None:
        _bridge = _Bridge()  # criado na thread da interface na primeira chamada
    bridge = _bridge
    future.add_done_callback(lambda f: bridge.done.emit(f, on_ok, on_error))
