"""Formato de um laboratório (conteúdo que vem com o app, não fica no banco)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AnswerItem:
    prompt: str
    accepted: tuple[str, ...]  # a primeira é a mostrada como resposta certa
    explanation: str


@dataclass(frozen=True)
class PyCase:
    stdin: str
    expected: str


@dataclass(frozen=True)
class Lab:
    key: str
    discipline: str  # código da disciplina (catalog.slugify)
    title: str
    kind: str  # sql | python | answer | guided
    minutes: int
    scenario: str
    task: str
    skill: str | None = None  # código "disciplina.chave" de uma habilidade do conteúdo inicial
    hints: tuple[str, ...] = ()
    # sql
    setup_sql: str = ""
    solution_sql: str = ""
    check_sql: str = ""  # se houver: roda o seu script e compara o resultado desta consulta
    ordered: bool = False
    # python
    starter: str = ""
    solution_py: str = ""
    cases: tuple[PyCase, ...] = ()
    # answer
    items: tuple[AnswerItem, ...] = ()
    # guided
    checklist: tuple[str, ...] = ()
    report_hint: str = ""


def A(prompt: str, accepted: str | tuple[str, ...], explanation: str) -> AnswerItem:  # noqa: N802
    return AnswerItem(prompt, (accepted,) if isinstance(accepted, str) else accepted, explanation)


def C(stdin: str, expected: str) -> PyCase:  # noqa: N802
    return PyCase(stdin, expected)
