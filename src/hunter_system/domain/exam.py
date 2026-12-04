"""Exame de Reavaliação (decisão L9). Puro.

- Teoria: até 10 perguntas sorteadas, distribuídas entre as habilidades envolvidas.
- Prática: até 2 desafios (habilidades desbloqueadas de maior dificuldade).
- Aprovação: teoria ≥ 70% E todos os desafios concluídos (com descrição do que foi feito).
- Reprovação não remove nada. Para tentar de novo, cada habilidade em que houve erro
  precisa ser revisada (questionário ou revisão) depois da tentativa.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

THEORY_SIZE = 10
MIN_QUESTIONS = 5
CHALLENGES = 2
PASS_RATIO = 0.7


@dataclass(frozen=True)
class ExamOutcome:
    theory_correct: int
    theory_total: int
    challenges_done: int
    challenges_total: int

    @property
    def theory_ratio(self) -> float:
        return self.theory_correct / self.theory_total if self.theory_total else 0.0

    @property
    def theory_ok(self) -> bool:
        return self.theory_total > 0 and self.theory_ratio >= PASS_RATIO - 1e-9

    @property
    def challenges_ok(self) -> bool:
        return self.challenges_done >= self.challenges_total

    @property
    def passed(self) -> bool:
        return self.theory_ok and self.challenges_ok


def select_questions(pool: Mapping[int, Sequence[int]], seed: int, size: int = THEORY_SIZE) -> list[int]:
    """Sorteio equilibrado: uma pergunta por habilidade em rodízio, até `size`.

    `pool` mapeia habilidade → ids de perguntas. Determinístico para o mesmo `seed`.
    """
    rng = random.Random(seed)
    queues: list[list[int]] = []
    for skill_id in sorted(pool):
        questions = list(pool[skill_id])
        rng.shuffle(questions)
        if questions:
            queues.append(questions)
    rng.shuffle(queues)
    chosen: list[int] = []
    while queues and len(chosen) < size:
        for q in list(queues):
            if len(chosen) >= size:
                break
            chosen.append(q.pop(0))
            if not q:
                queues.remove(q)
    return chosen


def select_challenges(candidates: Iterable[tuple[int, int]], count: int = CHALLENGES) -> list[int]:
    """Escolhe as habilidades de maior dificuldade. `candidates` = (skill_id, dificuldade)."""
    ordered = sorted(candidates, key=lambda c: (-c[1], c[0]))
    return [skill_id for skill_id, _ in ordered[:count]]


def preparation_met(gap_skills: Iterable[int], reviewed_since: Iterable[int]) -> bool:
    return set(gap_skills) <= set(reviewed_since)
