"""Ranks e critérios (ADR-0004, decisões D7 e P6).

O rank nunca depende só de XP. Cada critério declara a fase do projeto em que o
dado que ele mede passa a existir; critérios de fases futuras aparecem como
"indisponível por enquanto" — transparentes, mas impossíveis de cumprir ainda.

O rank E é concedido pelo Despertar. Promoções para D ou acima exigem os critérios
cumpridos E aprovação no exame de Reavaliação (Fase 3, decisão L9).
"""

from __future__ import annotations

from dataclasses import dataclass

RANKS: tuple[str, ...] = ("E", "D", "C", "B", "A", "S")
IMPLEMENTED_PHASE = 3


@dataclass(frozen=True)
class RankFacts:
    awakened: bool = False
    skills_unlocked_ev2: int = 0
    projects_or_labs: int = 0
    disciplines_level5: int = 0
    skills_mastered_ev3: int = 0
    dungeons_completed: int = 0
    boss_challenges: int = 0
    mastered_skill_areas: int = 0


@dataclass(frozen=True)
class CriterionDef:
    key: str
    description: str
    required: int
    fact: str
    available_from_phase: int


@dataclass(frozen=True)
class CriterionStatus:
    definition: CriterionDef
    current: int
    met: bool
    available: bool


@dataclass(frozen=True)
class RankEvaluation:
    rank: str
    defined: bool
    criteria: tuple[CriterionStatus, ...]

    @property
    def all_met(self) -> bool:
        return self.defined and all(c.met for c in self.criteria)

    @property
    def blocked_by_future_phase(self) -> bool:
        return any(not c.available for c in self.criteria)


RANK_CRITERIA: dict[str, tuple[CriterionDef, ...]] = {
    "E": (CriterionDef("awakened", "Concluir o Despertar", 1, "awakened", 2),),
    "D": (
        CriterionDef("skills", "Habilidades desbloqueadas com evidência nível 2 ou mais", 5, "skills_unlocked_ev2", 3),
        CriterionDef("projects", "Laboratório ou projeto registrado como evidência (nível 3)", 1, "projects_or_labs", 3),
    ),
    "C": (
        CriterionDef("disciplines", "Disciplinas no nível 5 ou mais", 2, "disciplines_level5", 2),
        CriterionDef("mastered", "Habilidades dominadas (evidência nível 3 ou mais)", 3, "skills_mastered_ev3", 3),
        CriterionDef("dungeon", "Dungeon concluída", 1, "dungeons_completed", 4),
    ),
    "B": (
        CriterionDef("boss", "Boss Challenge concluído", 1, "boss_challenges", 4),
        CriterionDef("mastered", "Habilidades dominadas (evidência nível 3 ou mais)", 10, "skills_mastered_ev3", 3),
        CriterionDef("areas", "Áreas diferentes com habilidades dominadas", 3, "mastered_skill_areas", 3),
    ),
    "A": (),
    "S": (),
}


def next_rank(current: str | None) -> str | None:
    if current is None:
        return RANKS[0]
    index = RANKS.index(current)
    return RANKS[index + 1] if index + 1 < len(RANKS) else None


def evaluate(rank: str, facts: RankFacts) -> RankEvaluation:
    if rank not in RANK_CRITERIA:
        raise ValueError(f"Rank desconhecido: {rank!r}")
    definitions = RANK_CRITERIA[rank]
    statuses = []
    for d in definitions:
        value = getattr(facts, d.fact)
        current = int(value) if not isinstance(value, bool) else int(value)
        statuses.append(
            CriterionStatus(
                definition=d,
                current=current,
                met=current >= d.required,
                available=d.available_from_phase <= IMPLEMENTED_PHASE,
            )
        )
    return RankEvaluation(rank=rank, defined=bool(definitions), criteria=tuple(statuses))
