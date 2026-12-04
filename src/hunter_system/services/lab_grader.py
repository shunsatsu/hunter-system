"""Correção dos laboratórios (roda fora da thread do banco). Sem Qt.

- sql: banco SQLite em memória criado do zero a cada correção; ATTACH bloqueado (nada de arquivos);
  limite de operações para consultas que não terminam;
- python: `lab_runner.run_code` (processo separado, tempo limite) para cada caso de teste;
- answer / guided: regras de `domain/labs.py`.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from hunter_system.content.labs.model import Lab
from hunter_system.domain import labs as rules
from hunter_system.lab_runner import RunOutput, run_code

MAX_SQL_STEPS = 2_000  # x 1000 instruções da VM do SQLite
PREVIEW_ROWS = 8

Runner = Callable[[str, str], RunOutput]


@dataclass(frozen=True)
class Grade:
    passed: bool
    score: int
    total: int
    lines: tuple[str, ...]  # explicação do resultado, em ordem
    preview: tuple[tuple[str, ...], ...] = ()  # sql: colunas + primeiras linhas do seu resultado


class LabInputError(ValueError):
    """Envio inválido (vazio, grande demais, formato errado)."""


# ---------------------------------------------------------------------------- SQL
def _deny_attach(action: int, *_args: object) -> int:
    if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _norm(value: object) -> object:
    if isinstance(value, float):
        return round(value, 4)
    return value


def run_sql(setup: str, script: str, check: str = "") -> tuple[list[str], list[tuple]]:
    """Cria o banco, roda o script (ou a consulta) e devolve colunas e linhas."""
    conn = sqlite3.connect(":memory:")
    steps = [0]

    def guard() -> int:
        steps[0] += 1
        return 1 if steps[0] > MAX_SQL_STEPS else 0

    try:
        conn.executescript(setup)
        conn.set_authorizer(_deny_attach)
        conn.set_progress_handler(guard, 1000)
        if check:
            conn.executescript(script)
            cur = conn.execute(check)
        else:
            cur = conn.execute(script.strip().rstrip(";"))
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = [tuple(_norm(v) for v in r) for r in cur.fetchall()]
        return cols, rows
    finally:
        conn.close()


def grade_sql(lab: Lab, query: str) -> Grade:
    if not query.strip():
        raise LabInputError("Escreva a consulta antes de enviar.")
    expected_cols, expected = run_sql(lab.setup_sql, lab.solution_sql, lab.check_sql)
    try:
        cols, rows = run_sql(lab.setup_sql, query, lab.check_sql)
    except sqlite3.OperationalError as exc:
        msg = "A consulta demorou demais e foi interrompida." if "interrupt" in str(exc) else f"Erro do SQL: {exc}"
        return Grade(False, 0, 1, (msg,))
    except (sqlite3.Error, sqlite3.Warning) as exc:
        hint = " Envie um único comando (sem ; no meio)." if "one statement" in str(exc) else ""
        return Grade(False, 0, 1, (f"Erro do SQL: {exc}.{hint}",))
    preview = (tuple(cols), *(tuple("NULL" if v is None else str(v) for v in r) for r in rows[:PREVIEW_ROWS]))
    lines: list[str] = []
    if len(cols) != len(expected_cols):
        lines.append(f"Seu resultado tem {len(cols)} coluna(s); o esperado tem {len(expected_cols)}.")
    if len(rows) != len(expected):
        lines.append(f"Seu resultado tem {len(rows)} linha(s); o esperado tem {len(expected)}.")
    same = rows == expected if lab.ordered else Counter(rows) == Counter(expected)
    if same and len(cols) == len(expected_cols):
        return Grade(True, 1, 1, ("Resultado igual ao esperado.",), preview)
    if not lines:
        if lab.ordered and Counter(rows) == Counter(expected):
            lines.append("As linhas estão certas, mas a ordem não: confira o ORDER BY.")
        else:
            lines.append("Mesma quantidade de linhas e colunas, mas valores diferentes do esperado.")
    return Grade(False, 0, 1, tuple(lines), preview)


# ---------------------------------------------------------------------------- Python
def grade_python(lab: Lab, code: str, runner: Runner | None = None) -> Grade:
    if not code.strip():
        raise LabInputError("Escreva o código antes de enviar.")
    run = runner or (lambda src, stdin: run_code(src, stdin))
    lines: list[str] = []
    ok = 0
    for i, case in enumerate(lab.cases, start=1):
        out = run(code, case.stdin)
        shown_input = case.stdin.strip().replace("\n", " | ") or "(sem entrada)"
        if out.timed_out:
            lines.append(f"Caso {i}: tempo esgotado (laço infinito?). Entrada: {shown_input}")
        elif out.error:
            lines.append(f"Caso {i}: o programa parou com erro. Entrada: {shown_input}\n{out.error}")
        elif rules.normalize_output(out.stdout) == rules.normalize_output(case.expected):
            ok += 1
            lines.append(f"Caso {i}: ok.")
        else:
            got = rules.normalize_output(out.stdout) or "(nada)"
            lines.append(f"Caso {i}: entrada {shown_input}\n  esperado: {rules.normalize_output(case.expected)}"
                         f"\n  obtido:   {got[:400]}")
    return Grade(ok == len(lab.cases), ok, len(lab.cases), tuple(lines))


# ---------------------------------------------------------------------------- respostas
def grade_answers(lab: Lab, answers: Sequence[str]) -> Grade:
    if len(answers) != len(lab.items):
        raise LabInputError("Responda todas as perguntas.")
    if not any(a.strip() for a in answers):
        raise LabInputError("Responda pelo menos uma pergunta.")
    lines: list[str] = []
    ok = 0
    for i, (item, given) in enumerate(zip(lab.items, answers, strict=True), start=1):
        if rules.answer_correct(given, item.accepted):
            ok += 1
            lines.append(f"{i}. ✔ {item.explanation}")
        else:
            lines.append(f"{i}. ✖ Sua resposta: {given.strip() or '(em branco)'} — resposta: {item.accepted[0]}. "
                         f"{item.explanation}")
    return Grade(rules.answers_passed(ok, len(lab.items)), ok, len(lab.items), tuple(lines))


# ---------------------------------------------------------------------------- guiado
def grade_guided(lab: Lab, checked: Sequence[bool], report: str) -> Grade:
    if len(checked) != len(lab.checklist):
        raise LabInputError("Checklist incompleto.")
    done = sum(1 for c in checked if c)
    lines: list[str] = []
    if done < len(lab.checklist):
        lines.append(f"Marque todos os passos do roteiro ({done} de {len(lab.checklist)}).")
    if len(report.strip()) < rules.REPORT_MIN_CHARS:
        lines.append(f"Descreva no relatório o que fez e o resultado (mínimo {rules.REPORT_MIN_CHARS} caracteres).")
    passed = rules.guided_passed(done, len(lab.checklist), report)
    if passed:
        lines.append("Laboratório registrado. É autodeclarado: guarde prints ou anexos como prova, se quiser.")
    return Grade(passed, done, len(lab.checklist), tuple(lines))
