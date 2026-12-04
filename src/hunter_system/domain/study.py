"""Revisões espaçadas (Leitner, L6), estados de conteúdo e lacunas (L7). Puro.

Leitner: cada pergunta tem uma "caixa" de 1 a 5. Acertar sobe uma caixa; errar
volta para a caixa 1. A próxima revisão é a data da última resposta + o intervalo
da caixa. A caixa é recalculada a partir do histórico de respostas (nada fica
guardado como estado editável).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

BOX_INTERVALS: tuple[int, ...] = (1, 3, 7, 14, 30)
QUIZ_PASS_RATIO = 0.7
QUIZ_SIZE = 5
REVIEW_SESSION_SIZE = 10
REVIEW_MIN_FOR_XP = 5
OVERDUE_GAP_DAYS = 7
WRONG_GAP_WINDOW = 3
WRONG_GAP_COUNT = 2
SELF_ASSESS_HIGH = 3
LOW_SCORE_RATIO = 0.6


# --------------------------------------------------------------------- Leitner
@dataclass(frozen=True)
class CardState:
    box: int
    last_answered: date
    due: date


def card_state(answers: Iterable[tuple[date, bool]]) -> CardState | None:
    """Estado da pergunta a partir das respostas em ordem cronológica."""
    box = 0
    last: date | None = None
    for day, correct in answers:
        box = min(box + 1, len(BOX_INTERVALS)) if correct else 1
        last = day
    if last is None:
        return None
    return CardState(box=box, last_answered=last, due=last + timedelta(days=BOX_INTERVALS[box - 1]))


def is_due(card: CardState, today: date) -> bool:
    return card.due <= today


def days_overdue(card: CardState, today: date) -> int:
    return max(0, (today - card.due).days)


# --------------------------------------------------------------------- conteúdo
CONTENT_STATES: tuple[str, ...] = ("not_started", "started", "studied", "reviewed", "assessed")


def content_state(*, started: bool, studied: bool, reviewed_after_study: bool, skill_quiz_passed: bool) -> str:
    """Iniciado → estudado → revisado → avaliado.

    "Avaliado" exige o questionário da habilidade aprovado; "revisado", uma revisão
    das perguntas da habilidade depois de o conteúdo ter sido estudado.
    """
    if studied and skill_quiz_passed:
        return "assessed"
    if studied and reviewed_after_study:
        return "reviewed"
    if studied:
        return "studied"
    if started:
        return "started"
    return "not_started"


# --------------------------------------------------------------------- questionário
def quiz_passed(correct: int, total: int) -> bool:
    return total > 0 and correct / total >= QUIZ_PASS_RATIO - 1e-9


def score_percent(correct: int, total: int) -> int:
    return round(100 * correct / total) if total else 0


# --------------------------------------------------------------------- lacunas
@dataclass(frozen=True)
class Gap:
    kind: str  # wrong_answers | overdue | self_assessment | manual
    skill_id: int | None
    discipline_id: int | None
    reason: str
    manual_uuid: str | None = None


def wrong_answer_gap(recent: Sequence[bool]) -> bool:
    """Pergunta errada 2+ vezes nas últimas 3 respostas (mais recentes no fim)."""
    window = list(recent)[-WRONG_GAP_WINDOW:]
    return sum(1 for ok in window if not ok) >= WRONG_GAP_COUNT


def overdue_gap(card: CardState, today: date) -> bool:
    return days_overdue(card, today) > OVERDUE_GAP_DAYS


def self_assessment_gap(self_level: int | None, quiz_ratio: float | None) -> bool:
    """Autoavaliação alta (3–4) mas o último questionário ficou abaixo de 60%."""
    return (
        self_level is not None and self_level >= SELF_ASSESS_HIGH and quiz_ratio is not None and quiz_ratio < LOW_SCORE_RATIO
    )
