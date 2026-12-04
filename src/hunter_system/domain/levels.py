"""Curva de nível (ADR-0004, decisão P3).

XP para ir do nível n ao n+1 = arredondar(base × n^expoente).
O nível nunca é guardado: é sempre calculado a partir do XP total do histórico.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class LevelProgress:
    level: int
    total_xp: int
    xp_into_level: int
    xp_for_next: int

    @property
    def fraction(self) -> float:
        return self.xp_into_level / self.xp_for_next if self.xp_for_next else 0.0

    @property
    def xp_remaining(self) -> int:
        return self.xp_for_next - self.xp_into_level


@dataclass(frozen=True)
class LevelCurve:
    base: float
    exponent: float

    def __post_init__(self) -> None:
        if self.base <= 0 or self.exponent <= 0:
            raise ValueError("Base e expoente da curva devem ser positivos.")

    def xp_to_next(self, level: int) -> int:
        """XP necessário para sair de `level` e chegar a `level + 1`."""
        if level < 1:
            raise ValueError("O nível mínimo é 1.")
        # floor(x + 0.5): arredondamento comum, determinístico (round() do Python arredonda .5 para par).
        return max(1, math.floor(self.base * level**self.exponent + 0.5))

    def total_for_level(self, level: int) -> int:
        """XP total acumulado necessário para estar no nível `level`."""
        return sum(self.xp_to_next(n) for n in range(1, level))

    def progress(self, total_xp: int) -> LevelProgress:
        xp = max(0, total_xp)
        level = 1
        remaining = xp
        need = self.xp_to_next(level)
        while remaining >= need:
            remaining -= need
            level += 1
            need = self.xp_to_next(level)
        return LevelProgress(level=level, total_xp=xp, xp_into_level=remaining, xp_for_next=need)


GENERAL_CURVE_V1 = LevelCurve(base=100, exponent=1.5)
DISCIPLINE_CURVE_V1 = LevelCurve(base=50, exponent=1.5)
