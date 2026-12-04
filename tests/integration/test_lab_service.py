"""v0.5.0 — laboratórios: correção, XP só na 1ª aprovação, evidência, revisão espaçada e idempotência."""

import sqlite3
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.content.labs import lab_by_key
from hunter_system.lab_runner import RunOutput
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import migrate
from hunter_system.services.lab_service import LabService, LabSubmission
from hunter_system.services.progression_service import AwakeningInput, ProgressionError, ProgressionService

TODAY = date(2026, 12, 4)


class Clock:
    def __init__(self) -> None:
        self.today = TODAY

    def __call__(self) -> date:
        return self.today


def fake_runner(code: str, stdin: str) -> RunOutput:
    """Executa no próprio processo (os testes do executor real ficam em test_lab_content)."""
    import contextlib
    import io
    import sys

    out = io.StringIO()
    old = sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        with contextlib.redirect_stdout(out):
            exec(code, {"__name__": "__main__"})  # noqa: S102
        return RunOutput(out.getvalue(), "", False)
    except Exception as exc:  # noqa: BLE001
        return RunOutput(out.getvalue(), repr(exc), False)
    finally:
        sys.stdin = old


@dataclass
class Env:
    progression: ProgressionService
    labs: LabService
    clock: Clock
    db: sqlite3.Connection

    def awaken(self) -> None:
        cat = self.progression.catalog().result()
        py = next(d.id for d in cat.disciplines if d.name == "Python")
        self.progression.complete_awakening(AwakeningInput(
            request_id=str(uuid.uuid4()), name="Hunter", goals={"short": "Python"},
            interest_area_codes=("dev",), self_assessment={py: 3},
        )).result()

    def answers(self, key: str, right: bool = True) -> LabSubmission:
        lab = lab_by_key(key)
        assert lab is not None
        given = tuple(i.accepted[0] if right else "???" for i in lab.items)
        return LabSubmission(str(uuid.uuid4()), key, answers=given)

    def xp(self) -> int:
        return repo.total_xp(self.db)

    def evidence(self, code: str) -> list[lrepo.EvidenceRow]:
        skill = next(s for s in lrepo.list_skills(self.db) if s.code == code)
        return [e for e in lrepo.list_evidence(self.db, skill.id) if e.active]


@pytest.fixture
def env(app_paths: AppPaths) -> Iterator[Env]:
    conn = open_connection(app_paths.db)
    migrate(conn)
    conn.close()
    gw = DatabaseGateway(app_paths.db)
    clock = Clock()
    db = open_connection(app_paths.db)
    service = LabService(gw, today=clock, runner=fake_runner)
    yield Env(ProgressionService(gw, today=clock), service, clock, db)
    service.close()
    db.close()
    gw.shutdown()


def test_labs_require_awakening(env: Env) -> None:
    with pytest.raises(ProgressionError):
        env.labs.submit(env.answers("web-fundamentos")).result()


def test_overview_lists_every_lab_as_new(env: Env) -> None:
    env.awaken()
    ov = env.labs.overview().result()
    assert len(ov.labs) >= 81 and ov.due == 0 and ov.passed == 0
    assert all(v.status == "new" and v.discipline_id is not None for v in ov.labs)


def test_first_pass_gives_xp_once_and_failure_gives_nothing(env: Env) -> None:
    env.awaken()
    start = env.xp()
    failed = env.labs.submit(env.answers("web-fundamentos", right=False)).result()
    assert not failed.grade.passed and failed.learning.activity is None and env.xp() == start
    assert failed.next_due == TODAY + timedelta(days=1)

    ok = env.labs.submit(env.answers("web-fundamentos")).result()
    assert ok.grade.passed and ok.first_pass and ok.learning.activity is not None
    gained = env.xp() - start
    assert gained > 0
    again = env.labs.submit(env.answers("web-fundamentos")).result()  # mesmo dia, não vencido
    assert again.grade.passed and not again.first_pass and again.learning.activity is None
    assert env.xp() - start == gained


def test_same_attempt_is_recorded_once(env: Env) -> None:
    env.awaken()
    sub = env.answers("web-fundamentos")
    env.labs.submit(sub).result()
    dup = env.labs.submit(sub).result()
    assert dup.learning.duplicate
    assert env.db.execute("SELECT count(*) FROM lab_attempt").fetchone()[0] == 1


def test_auto_lab_registers_exercise_evidence(env: Env) -> None:
    env.awaken()
    lab = lab_by_key("python-idade")
    assert lab is not None and lab.skill == "python.basics"
    res = env.labs.submit(LabSubmission(str(uuid.uuid4()), lab.key, text=lab.solution_py)).result()
    assert res.grade.passed and res.evidence_skill is not None
    ev = env.evidence("python.basics")
    assert [(e.kind, e.level) for e in ev] == [("exercise", 2)]


def test_locked_skill_gets_no_evidence_but_xp(env: Env) -> None:
    env.awaken()
    lab = lab_by_key("python-vogais")  # python.strings começa bloqueada
    assert lab is not None
    res = env.labs.submit(LabSubmission(str(uuid.uuid4()), lab.key, text=lab.solution_py)).result()
    assert res.grade.passed and res.first_pass and res.evidence_skipped is not None
    assert env.evidence("python.strings") == []


def test_guided_lab_needs_checklist_and_report(env: Env) -> None:
    env.awaken()
    lab = lab_by_key("linux-servico")
    assert lab is not None
    n = len(lab.checklist)
    short = env.labs.submit(LabSubmission(str(uuid.uuid4()), lab.key, text="feito", checked=(True,) * n)).result()
    assert not short.grade.passed
    report = "Instalei o nginx com apt, conferi o status, habilitei no boot e li os logs no journalctl sem erros."
    ok = env.labs.submit(LabSubmission(str(uuid.uuid4()), lab.key, text=report, checked=(True,) * n)).result()
    assert ok.grade.passed and ok.first_pass


def test_spaced_review_gives_small_xp_when_due(env: Env) -> None:
    env.awaken()
    env.labs.submit(env.answers("rest-design")).result()
    env.clock.today = TODAY + timedelta(days=3)
    ov = env.labs.overview().result()
    assert ov.due == 1 and next(v for v in ov.labs if v.lab.key == "rest-design").status == "due"
    before = env.xp()
    res = env.labs.submit(env.answers("rest-design")).result()
    assert res.review and env.xp() > before
    assert res.next_due == env.clock.today + timedelta(days=7)
    assert env.labs.overview().result().due == 0


def test_empty_and_oversized_submissions_are_rejected(env: Env) -> None:
    env.awaken()
    with pytest.raises(ProgressionError):
        env.labs.submit(LabSubmission(str(uuid.uuid4()), "sql-filtro", text="   ")).result()
    with pytest.raises(ProgressionError):
        env.labs.submit(LabSubmission(str(uuid.uuid4()), "sql-filtro", text="x" * 30_000)).result()
    with pytest.raises(ProgressionError):
        env.labs.submit(LabSubmission(str(uuid.uuid4()), "nao-existe", text="x")).result()


def test_attempts_are_append_only(env: Env) -> None:
    env.awaken()
    env.labs.submit(env.answers("web-fundamentos")).result()
    with pytest.raises(sqlite3.DatabaseError):
        env.db.execute("UPDATE lab_attempt SET passed = 0")
    with pytest.raises(sqlite3.DatabaseError):
        env.db.execute("DELETE FROM lab_attempt")
