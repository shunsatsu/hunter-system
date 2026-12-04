"""Laboratórios (v0.5.0): tipos, correção de respostas e revisão espaçada. Puro (sem banco, sem Qt).

Tipos:
    sql     — a consulta roda num banco de teste em memória; o resultado é comparado com o da solução;
    python  — o código roda num processo separado, com tempo limite; a saída é comparada com casos de teste;
    answer  — respostas exatas (cálculos, comandos, prever a saída de um código);
    guided  — roteiro com checklist + relatório (autodeclarado, como registrar uma atividade).

Revisão espaçada: aprovado → volta em 3, 7, 14, 30 e 60 dias; reprovado → volta no dia seguinte e o
ciclo recomeça. O estado é recalculado do histórico de tentativas (nada fica guardado como "caixa").
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

LAB_KINDS: tuple[str, ...] = ("sql", "python", "answer", "guided")
AUTO_KINDS: tuple[str, ...] = ("sql", "python", "answer")
LAB_INTERVALS: tuple[int, ...] = (3, 7, 14, 30, 60)
RETRY_DAYS = 1
ANSWER_PASS_RATIO = 0.8
REPORT_MIN_CHARS = 80
MAX_SUBMISSION_CHARS = 20_000


@dataclass(frozen=True)
class LabSchedule:
    box: int  # 0 = nunca aprovado (ou reprovado na última tentativa)
    last_on: date
    last_passed: bool
    due: date
    ever_passed: bool


def schedule(attempts: Iterable[tuple[date, bool]]) -> LabSchedule | None:
    """Estado de revisão a partir das tentativas em ordem cronológica."""
    box = 0
    last: date | None = None
    last_passed = False
    ever = False
    for day, passed in attempts:
        if passed:
            box = min(box + 1, len(LAB_INTERVALS))
            ever = True
        else:
            box = 0
        last, last_passed = day, passed
    if last is None:
        return None
    due = last + timedelta(days=LAB_INTERVALS[box - 1] if box else RETRY_DAYS)
    return LabSchedule(box=box, last_on=last, last_passed=last_passed, due=due, ever_passed=ever)


def is_due(s: LabSchedule | None, today: date) -> bool:
    """Vencido = já feito e chegou a data. Nunca feito não conta como revisão vencida."""
    return s is not None and s.due <= today


def status(s: LabSchedule | None, today: date) -> str:
    if s is None:
        return "new"
    if s.due <= today:
        return "due"
    return "passed" if s.last_passed else "failed"


# ---------------------------------------------------------------- respostas exatas
_SPACES = re.compile(r"\s+")


def normalize_answer(text: str) -> str:
    """Compara sem diferenciar maiúsculas, acentos, espaços extras, aspas e ponto final."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = text.strip().strip("`'\"").rstrip(".").strip()
    text = _SPACES.sub(" ", text.casefold())
    text = re.sub(r"\s*([,=|;])\s*", r"\1", text)  # "a , b" == "a,b"; "x = 1" == "x=1"
    return text


def answer_correct(given: str, accepted: Iterable[str]) -> bool:
    g = normalize_answer(given)
    return bool(g) and any(g == normalize_answer(a) for a in accepted)


def answers_passed(correct: int, total: int) -> bool:
    return total > 0 and correct / total >= ANSWER_PASS_RATIO - 1e-9


# ---------------------------------------------------------------- laboratório guiado
def guided_passed(checked: int, total_items: int, report: str) -> bool:
    return total_items > 0 and checked == total_items and len(report.strip()) >= REPORT_MIN_CHARS


# ---------------------------------------------------------------- saída de programas
def normalize_output(text: str) -> str:
    """Ignora espaços no fim das linhas e linhas vazias no fim (diferença comum e irrelevante)."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)
