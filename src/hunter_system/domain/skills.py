"""Habilidades: estados, pré-requisitos e layout da árvore (decisões L2–L4).

Tudo aqui é puro (sem banco, sem Qt). O estado de uma habilidade é CALCULADO a
partir das evidências e dos pré-requisitos, do mesmo jeito que o nível é calculado
a partir do XP: nada fica guardado como "estado editável".

Níveis de evidência (ADR-0004/0005):
    0  autodeclarado (Despertar)      — nunca conta para habilidade
    1  questionário aprovado          — concedido pelo app
    2  exercício                      — registrado pelo usuário
    3  laboratório ou projeto         — registrado pelo usuário
    4  avaliação prática validada     — Fase 6 (exige validador externo)
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import IntEnum


class SkillState(IntEnum):
    LOCKED = 0
    AVAILABLE = 1
    IN_PROGRESS = 2
    UNLOCKED = 3
    MASTERED = 4

    @property
    def code(self) -> str:
        return self.name.lower()


EVIDENCE_KINDS: dict[str, int] = {"quiz": 1, "exercise": 2, "lab": 3, "project": 3}
USER_EVIDENCE_KINDS: tuple[str, ...] = ("exercise", "lab", "project")
UNLOCK_LEVEL = 2
MASTER_LEVEL = 3
DIFFICULTY_RANGE = (1, 5)


@dataclass(frozen=True)
class SkillFacts:
    """O que se sabe de uma habilidade para calcular o estado."""

    max_evidence_level: int = 0
    quiz_passed: bool = False
    has_study: bool = False  # conteúdo iniciado/estudado ou questionário tentado


def prerequisites_met(groups: Iterable[Iterable[int]], unlocked: set[int]) -> bool:
    """Basta UM grupo inteiro cumprido (caminhos alternativos, L4). Sem grupos: livre."""
    groups = [list(g) for g in groups]
    if not groups:
        return True
    return any(all(s in unlocked for s in g) for g in groups)


def own_state(facts: SkillFacts) -> SkillState:
    """Estado pelo que a própria habilidade tem, ignorando pré-requisitos."""
    if facts.max_evidence_level >= MASTER_LEVEL and facts.quiz_passed:
        return SkillState.MASTERED
    if facts.max_evidence_level >= UNLOCK_LEVEL:
        return SkillState.UNLOCKED
    if facts.max_evidence_level >= 1 or facts.quiz_passed or facts.has_study:
        return SkillState.IN_PROGRESS
    return SkillState.AVAILABLE


def compute_states(
    prerequisites: Mapping[int, list[list[int]]], facts: Mapping[int, SkillFacts]
) -> dict[int, SkillState]:
    """Calcula o estado de todas as habilidades.

    Uma habilidade só conta como "desbloqueada" para liberar outras se ela mesma
    não estiver bloqueada — por isso o cálculo segue a ordem topológica.
    """
    ids = set(prerequisites) | set(facts)
    order = topological_order({i: [s for g in prerequisites.get(i, []) for s in g] for i in ids})
    states: dict[int, SkillState] = {}
    unlocked: set[int] = set()
    for skill_id in order:
        if not prerequisites_met(prerequisites.get(skill_id, []), unlocked):
            states[skill_id] = SkillState.LOCKED
            continue
        state = own_state(facts.get(skill_id, SkillFacts()))
        states[skill_id] = state
        if state >= SkillState.UNLOCKED:
            unlocked.add(skill_id)
    return states


def topological_order(requires: Mapping[int, Iterable[int]]) -> list[int]:
    """Ordem em que cada habilidade aparece depois dos seus pré-requisitos.

    Ciclos são recusados (ValueError): a validação de cadastro impede que existam.
    """
    deps = {k: set(v) & set(requires) for k, v in requires.items()}
    order: list[int] = []
    ready = sorted(k for k, v in deps.items() if not v)
    remaining = {k: set(v) for k, v in deps.items() if v}
    while ready:
        node = ready.pop(0)
        order.append(node)
        newly = []
        for k, v in list(remaining.items()):
            v.discard(node)
            if not v:
                newly.append(k)
                del remaining[k]
        ready = sorted(ready + newly)
    if remaining:
        raise ValueError(f"Ciclo de pré-requisitos entre {sorted(remaining)}")
    return order


def would_create_cycle(requires: Mapping[int, Iterable[int]], skill_id: int, new_requirements: Iterable[int]) -> bool:
    graph = {k: set(v) for k, v in requires.items()}
    graph[skill_id] = set(graph.get(skill_id, set())) | set(new_requirements)
    try:
        topological_order(graph)
    except ValueError:
        return True
    return False


def depths(requires: Mapping[int, Iterable[int]]) -> dict[int, int]:
    """Coluna de cada habilidade na árvore: 0 sem pré-requisitos, senão 1 + maior pré-requisito."""
    result: dict[int, int] = {}
    for node in topological_order(requires):
        parents = [p for p in requires.get(node, ()) if p in result]
        result[node] = 1 + max(result[p] for p in parents) if parents else 0
    return result
