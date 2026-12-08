"""Coleta de lixo só na thread da interface.

O coletor automático do Python roda na thread que estiver alocando memória naquele
instante. Se ele cair na thread do banco (`hunter-db`) ou da IA e destruir um objeto do
Qt criado na thread da interface, o processo trava (falha de segmentação). Isso
apareceu nos testes no Linux, no meio de um `paintEvent`.

Solução: desligar o coletor automático e chamá-lo daqui, por um QTimer, que sempre
roda na thread da interface. A contagem de alocações e os limites continuam os do
Python; só muda QUEM dispara a coleta.
"""

from __future__ import annotations

import gc

from PySide6.QtCore import QObject, QTimer

DEFAULT_INTERVAL_MS = 1000


class MainThreadGC(QObject):
    """Desliga o GC automático e coleta periodicamente na thread da interface."""

    def __init__(self, interval_ms: int = DEFAULT_INTERVAL_MS, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.thresholds = gc.get_threshold()
        self._was_enabled = gc.isenabled()
        gc.disable()
        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self.check)
        self._timer.start()

    def check(self) -> int | None:
        """Coleta a geração que passou do limite (a mais velha vence). Devolve qual coletou."""
        counts = gc.get_count()
        generation = None
        for gen, (count, limit) in enumerate(zip(counts, self.thresholds)):
            if limit and count > limit:
                generation = gen
        if generation is not None:
            gc.collect(generation)
        return generation

    def stop(self) -> None:
        """Para o timer, faz uma coleta final aqui mesmo e devolve o GC ao estado anterior."""
        self._timer.stop()
        gc.collect()
        if self._was_enabled:
            gc.enable()
