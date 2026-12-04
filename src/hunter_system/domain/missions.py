"""Regras puras da Fase 4: ciclo de vida das missões, critérios verificáveis e rubrica de Boss.

Critérios são dados, não código: uma lista de {"fact": nome, "min": n} (todos obrigatórios),
avaliada contra um dicionário de fatos calculado do banco. Assim missões ocultas, especiais,
conquistas, títulos e eventos usam a mesma regra — e o motivo do desbloqueio pode ser
explicado ao usuário.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

# ------------------------------------------------------------------ tipos e estados
KINDS: tuple[str, ...] = ("daily", "main", "side", "special", "hidden", "dungeon", "boss")
USER_KINDS: tuple[str, ...] = ("daily", "main", "side")  # criáveis pelo usuário

STATES: tuple[str, ...] = ("available", "accepted", "in_progress", "completed", "expired", "cancelled", "archived")
OPEN_STATES = frozenset({"available", "accepted", "in_progress"})
FINAL_STATES = frozenset({"completed", "expired", "cancelled"})

_TRANSITIONS: dict[str, frozenset[str]] = {
    "available": frozenset({"accepted", "cancelled", "expired"}),
    "accepted": frozenset({"in_progress", "completed", "cancelled", "expired"}),
    "in_progress": frozenset({"completed", "cancelled", "expired"}),
    "completed": frozenset({"archived"}),
    "expired": frozenset({"archived"}),
    "cancelled": frozenset({"archived"}),
    "archived": frozenset(),
}

# Regra de recompensa (tabela reward_rule) padrão por tipo de missão.
DEFAULT_REWARD: dict[str, str] = {
    "daily": "simple",
    "side": "exercise",
    "main": "project",
    "special": "project",
    "hidden": "exercise",
    "dungeon": "exercise",
    "boss": "project",
}

# Tipos que exigem relatório (evidência) para concluir.
REPORT_KINDS = frozenset({"main", "special", "dungeon", "boss"})
REPORT_MIN_CHARS = 20


def can_transition(current: str, target: str) -> bool:
    return target in _TRANSITIONS.get(current, frozenset())


def check_transition(current: str, target: str) -> None:
    if not can_transition(current, target):
        raise ValueError(f"Transição inválida: {current} → {target}.")


# ------------------------------------------------------------------ critérios
@dataclass(frozen=True)
class CriterionCheck:
    fact: str
    required: int
    current: int

    @property
    def met(self) -> bool:
        return self.current >= self.required


def parse_criteria(spec: object) -> tuple[tuple[str, int], ...]:
    """Valida a especificação [{"fact": str, "min": int}, ...]."""
    if spec is None:
        return ()
    if not isinstance(spec, Sequence) or isinstance(spec, (str, bytes)):
        raise ValueError("Critérios devem ser uma lista.")
    out: list[tuple[str, int]] = []
    for item in spec:
        if not isinstance(item, Mapping):
            raise ValueError("Cada critério deve ser um objeto.")
        fact, minimum = item.get("fact"), item.get("min", 1)
        if not isinstance(fact, str) or not fact or type(minimum) is not int or minimum < 0:
            raise ValueError(f"Critério inválido: {item!r}")
        out.append((fact, minimum))
    return tuple(out)


def evaluate(spec: object, facts: Mapping[str, int]) -> tuple[CriterionCheck, ...]:
    return tuple(CriterionCheck(f, n, int(facts.get(f, 0))) for f, n in parse_criteria(spec))


def criteria_met(spec: object, facts: Mapping[str, int]) -> bool:
    return all(c.met for c in evaluate(spec, facts))


# Descrições legíveis dos fatos (o resto cai no próprio nome).
FACT_LABELS: dict[str, str] = {
    "awakened": "Despertar concluído",
    "rank_level": "Rank (E=1, D=2, C=3, B=4, A=5, S=6)",
    "missions_completed": "Missões concluídas",
    "missions:daily": "Missões diárias concluídas",
    "missions:main": "Missões principais concluídas",
    "missions:side": "Missões secundárias concluídas",
    "dungeons": "Dungeons concluídas",
    "bosses": "Boss Challenges vencidos",
    "projects_completed": "Projetos concluídos",
    "courses_completed": "Cursos concluídos",
    "certs_official": "Certificações oficiais registradas",
    "certs_any": "Certificados e credenciais registrados",
    "quizzes_passed": "Questionários aprovados",
    "skills_unlocked": "Habilidades desbloqueadas",
    "skills_mastered": "Habilidades dominadas",
    "tracks_completed": "Trilhas concluídas",
    "events_completed": "Eventos concluídos",
    "study_days": "Dias diferentes com atividade",
    "areas_active": "Áreas com atividade",
    "disciplines_active": "Disciplinas com atividade",
    "labs": "Laboratórios e projetos registrados como evidência",
    "reviews": "Revisões concluídas",
    "activities": "Atividades registradas",
    "contents_studied": "Conteúdos estudados",
    "evidences": "Evidências registradas",
}
_PREFIX_LABELS = {
    "unlocked": "Habilidades desbloqueadas em {}",
    "mastered": "Habilidades dominadas em {}",
    "activities": "Atividades em {}",
    "title": "Título obtido: {}",
}


def fact_label(fact: str, names: Mapping[str, str] | None = None) -> str:
    if fact in FACT_LABELS:
        return FACT_LABELS[fact]
    prefix, _, rest = fact.partition(":")
    if prefix in _PREFIX_LABELS and rest:
        return _PREFIX_LABELS[prefix].format((names or {}).get(rest, rest))
    return fact


def describe(spec: object, facts: Mapping[str, int], names: Mapping[str, str] | None = None) -> list[str]:
    """Linhas "Rótulo: atual/necessário" para explicar critérios ao usuário."""
    return [
        f"{fact_label(c.fact, names)}: {min(c.current, c.required)}/{c.required}" + (" ✓" if c.met else "")
        for c in evaluate(spec, facts)
    ]


# ------------------------------------------------------------------ missões diárias
def pick_daily(codes: Sequence[str], day: date, count: int) -> list[str]:
    """Escolha determinística (mesmo dia → mesmas missões), sem repetir dentro do dia."""
    if count <= 0 or not codes:
        return []
    ranked = sorted(codes, key=lambda c: hashlib.sha256(f"{day.isoformat()}:{c}".encode()).hexdigest())
    return ranked[: min(count, len(ranked))]


# ------------------------------------------------------------------ eventos
def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def event_window(day: date, frequency: str) -> tuple[date, date] | None:
    """Janela do evento que contém `day` (semanal: toda semana; quinzenal: semanas ISO pares)."""
    if frequency == "off":
        return None
    start = week_start(day)
    if frequency == "biweekly" and start.isocalendar().week % 2 == 1:
        return None
    if frequency not in ("weekly", "biweekly"):
        raise ValueError("Frequência de eventos inválida.")
    return start, start + timedelta(days=6)


def pick_event(codes: Sequence[str], start: date) -> str | None:
    """Rotação determinística dos temas pela semana."""
    if not codes:
        return None
    index = (start.toordinal() // 7) % len(codes)
    return sorted(codes)[index]


# ------------------------------------------------------------------ rubrica de Boss
RUBRIC_DIMENSIONS: tuple[str, ...] = ("reasoning", "knowledge", "execution", "quality")
RUBRIC_PASS_AVERAGE = 3.0
RUBRIC_MIN_EACH = 2


@dataclass(frozen=True)
class RubricResult:
    scores: dict[str, int]

    @property
    def average(self) -> float:
        return sum(self.scores.values()) / len(self.scores)

    @property
    def passed(self) -> bool:
        return self.average >= RUBRIC_PASS_AVERAGE and min(self.scores.values()) >= RUBRIC_MIN_EACH

    @property
    def strengths(self) -> list[str]:
        return [d for d in RUBRIC_DIMENSIONS if self.scores[d] >= 4]

    @property
    def gaps(self) -> list[str]:
        return [d for d in RUBRIC_DIMENSIONS if self.scores[d] <= 2]


def rubric(scores: Mapping[str, Any]) -> RubricResult:
    clean: dict[str, int] = {}
    for d in RUBRIC_DIMENSIONS:
        v = scores.get(d)
        if type(v) is not int or not 1 <= v <= 5:
            raise ValueError("Cada critério da rubrica deve receber uma nota de 1 a 5.")
        clean[d] = v
    return RubricResult(clean)


# ------------------------------------------------------------------ cursos
COURSE_KINDS: tuple[str, ...] = ("free_course", "completion_certificate", "practical_credential", "official_certification")
COURSE_STATES: tuple[str, ...] = ("planned", "in_progress", "completed", "abandoned")
PROJECT_STATES: tuple[str, ...] = ("planned", "active", "completed", "archived")
RARITIES: tuple[str, ...] = ("common", "rare", "epic", "legendary")
SLOTS: tuple[str, ...] = ("title", "frame", "badge", "theme")
