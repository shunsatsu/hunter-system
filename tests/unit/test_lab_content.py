"""v0.5.0 — conteúdo dos laboratórios, corretores e revisão espaçada."""

from collections import Counter
from datetime import date, timedelta

import pytest

from hunter_system.content.catalog import AREAS, slugify
from hunter_system.content.labs import LABS, lab_by_key, labs_for
from hunter_system.content.skills_seed import SEED
from hunter_system.domain import labs as rules
from hunter_system.lab_runner import run_code
from hunter_system.services import lab_grader as grader

CODES = {slugify(d) for _, _, ds in AREAS for d in ds}
D = date(2026, 12, 4)


def test_every_discipline_has_a_lab_and_keys_are_unique() -> None:
    assert {lab.discipline for lab in LABS} == CODES
    assert all(labs_for(c) for c in CODES)
    assert max(Counter(lab.key for lab in LABS).values()) == 1
    assert lab_by_key("sql-filtro") is not None and lab_by_key("nada") is None


def test_lab_fields_match_kind() -> None:
    skills = {f"{d}.{s.key}" for d, ss in SEED.items() for s in ss}
    for lab in LABS:
        assert lab.kind in rules.LAB_KINDS and 1 <= len(lab.key) <= 120
        assert lab.skill is None or lab.skill in skills, lab.key
        if lab.kind == "sql":
            assert lab.solution_sql and (lab.setup_sql or lab.check_sql)
        elif lab.kind == "python":
            assert lab.solution_py and lab.cases
        elif lab.kind == "answer":
            assert len(lab.items) >= 3
        else:
            assert len(lab.checklist) >= 3 and lab.report_hint


@pytest.mark.parametrize("lab", [lab for lab in LABS if lab.kind == "sql"], ids=lambda lab: lab.key)
def test_sql_solutions_pass(lab) -> None:
    assert grader.grade_sql(lab, lab.solution_sql).passed


@pytest.mark.parametrize("lab", [lab for lab in LABS if lab.kind == "answer"], ids=lambda lab: lab.key)
def test_answer_solutions_pass_and_blank_fails(lab) -> None:
    assert grader.grade_answers(lab, [i.accepted[0] for i in lab.items]).passed
    assert not grader.grade_answers(lab, ["x"] * len(lab.items)).passed


def test_python_solutions_pass_with_the_real_runner() -> None:
    for lab in (lab for lab in LABS if lab.kind == "python"):
        g = grader.grade_python(lab, lab.solution_py)
        assert g.passed, (lab.key, g.lines)


def test_python_starters_do_not_pass() -> None:
    for lab in (lab for lab in LABS if lab.kind == "python" and lab.starter):
        assert not grader.grade_python(lab, lab.starter).passed, lab.key


def test_runner_reports_errors_and_timeouts() -> None:
    assert run_code("print(input()*2)", "ab\n").stdout.strip() == "abab"
    err = run_code("x = 1 / 0")
    assert "ZeroDivisionError" in err.error and "hunter_system" not in err.error
    assert run_code("while True: pass", timeout=1.0).timed_out


def test_runner_child_works_without_stderr(tmp_path) -> None:  # noqa: ANN001
    """Executável sem console: sys.stderr é None e input() falhava com "lost sys.stderr"."""
    import subprocess
    import sys

    files = [tmp_path / n for n in ("lab.py", "in.txt", "out.txt", "err.txt")]
    files[0].write_text("print(int(input()) * 2)", encoding="utf-8")
    files[1].write_text("21\n", encoding="utf-8")
    child = ("import sys; sys.stderr = None; from hunter_system.lab_runner import run_from_argv; "
             "raise SystemExit(run_from_argv(['x', '--run-lab-code', *sys.argv[1:]]))")
    subprocess.run([sys.executable, "-c", child, *map(str, files)], check=False, timeout=30)
    assert files[2].read_text(encoding="utf-8").strip() == "42", files[3].read_text(encoding="utf-8") if files[3].exists() else ""


def test_sql_grader_explains_mistakes_and_blocks_attach() -> None:
    lab = lab_by_key("sql-filtro")
    assert lab is not None
    g = grader.grade_sql(lab, "SELECT 1")
    assert not g.passed and g.lines
    assert not grader.grade_sql(lab, "SELEC nada").passed
    assert not grader.grade_sql(lab, "ATTACH DATABASE 'x.db' AS x").passed
    with pytest.raises(grader.LabInputError):
        grader.grade_sql(lab, "  ")


def test_schedule_moves_up_on_pass_and_resets_on_fail() -> None:
    assert rules.schedule([]) is None
    s = rules.schedule([(D, True)])
    assert s is not None and s.box == 1 and s.due == D + timedelta(days=3)
    s = rules.schedule([(D, True), (D + timedelta(days=3), True)])
    assert s is not None and s.due == D + timedelta(days=10)
    s = rules.schedule([(D, True), (D + timedelta(days=3), False)])
    assert s is not None and s.box == 0 and s.due == D + timedelta(days=4) and s.ever_passed
    many = rules.schedule([(D, True)] * 10)
    assert many is not None and many.box == len(rules.LAB_INTERVALS)
    assert rules.status(None, D) == "new"
    assert rules.status(rules.schedule([(D, True)]), D) == "passed"
    assert rules.status(rules.schedule([(D, False)]), D) == "failed"
    assert rules.status(rules.schedule([(D, False)]), D + timedelta(days=1)) == "due"


def test_answer_normalization() -> None:
    assert rules.answer_correct("  Ls  -LA ", ("ls -la",))
    assert rules.answer_correct("Autenticação.", ("autenticacao",))
    assert rules.answer_correct("SYN, SYN-ACK, ACK", ("SYN,SYN-ACK,ACK",))
    assert rules.answer_correct("`git status`", ("git status",))
    assert not rules.answer_correct("", ("x",))
    assert not rules.answer_correct("git stat", ("git status",))
