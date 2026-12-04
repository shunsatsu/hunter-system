"""Laboratórios (v0.5.0): correção, registro e revisão espaçada.

- A correção roda fora da thread do banco (o código Python pode levar alguns segundos).
- Cada tentativa fica em `lab_attempt` (append-only); a revisão é recalculada do histórico.
- 1ª aprovação: XP de "Exercício ou laboratório" (ID determinístico por laboratório) e evidência na
  habilidade ligada (exercício nível 2 quando corrigido pelo app; laboratório nível 3 quando é roteiro
  autodeclarado). Habilidade bloqueada não recebe evidência.
- Revisão vencida e aprovada: XP de atividade simples, uma vez por data de vencimento.
- Reprovar não tira nada: o laboratório volta no dia seguinte.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date

from hunter_system.clock import iso_now
from hunter_system.content.labs import LABS, Lab, lab_by_key
from hunter_system.domain import labs as rules
from hunter_system.domain.skills import EVIDENCE_KINDS, SkillState
from hunter_system.persistence import audit
from hunter_system.persistence import labs_repo
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services import lab_grader as grader
from hunter_system.services import skill_states
from hunter_system.services.learning_service import (
    LearningResult,
    _finish_skill_changes,
    _require_awakened,
    stable_id,
)
from hunter_system.services.progression_service import (
    ActivityInput,
    ActivityResult,
    ProgressionError,
    _local_today,
    award_activity,
)


@dataclass(frozen=True)
class LabSubmission:
    attempt_uuid: str
    lab_key: str
    text: str = ""  # consulta SQL, código Python ou relatório do roteiro
    answers: tuple[str, ...] = ()
    checked: tuple[bool, ...] = ()


@dataclass(frozen=True)
class LabView:
    lab: Lab
    discipline_id: int | None
    discipline_name: str
    area_code: str
    area_name: str
    schedule: rules.LabSchedule | None
    status: str  # new | due | passed | failed
    attempts: int


@dataclass(frozen=True)
class LabOverview:
    labs: tuple[LabView, ...]
    due: int  # revisões vencidas hoje
    passed: int  # laboratórios já aprovados alguma vez


@dataclass(frozen=True)
class LabResult:
    attempt_uuid: str
    lab: Lab
    grade: grader.Grade
    learning: LearningResult
    first_pass: bool = False
    review: bool = False  # revisão vencida aprovada
    next_due: date | None = None
    evidence_skill: str | None = None  # nome da habilidade que recebeu evidência
    evidence_skipped: str | None = None  # nome da habilidade bloqueada


class LabService:
    def __init__(self, gateway: DatabaseGateway, today: Callable[[], date] = _local_today,
                 runner: grader.Runner | None = None) -> None:
        self._gateway = gateway
        self._today = today
        self._runner = runner
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lab-grader")

    def today(self) -> date:
        return self._today()

    def overview(self) -> Future[LabOverview]:
        return self._gateway.submit(lambda c: _overview(c, self._today()))

    def submit(self, data: LabSubmission) -> Future[LabResult]:
        return self._pool.submit(self._submit, data)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    def _submit(self, data: LabSubmission) -> LabResult:
        lab = lab_by_key(data.lab_key)
        if lab is None:
            raise ProgressionError("Laboratório não encontrado.")
        try:
            uuid.UUID(data.attempt_uuid)
        except ValueError as exc:
            raise ProgressionError("Identificador de operação inválido.") from exc
        size = len(data.text) + sum(len(a) for a in data.answers)
        if size > rules.MAX_SUBMISSION_CHARS:
            raise ProgressionError(f"Envio grande demais (máximo {rules.MAX_SUBMISSION_CHARS} caracteres).")
        # confere o Despertar e repetição ANTES de rodar código
        known = self._gateway.submit(lambda c: _precheck(c, data.attempt_uuid)).result()
        if known is not None:
            return self._gateway.submit(lambda c: _duplicate(c, lab, known)).result()
        try:
            grade = _grade(lab, data, self._runner)
        except grader.LabInputError as exc:
            raise ProgressionError(str(exc)) from exc
        today = self._today()
        return self._gateway.submit(lambda c: _record(c, lab, data, grade, today)).result()


# ---------------------------------------------------------------------------- correção
def _grade(lab: Lab, data: LabSubmission, runner: grader.Runner | None) -> grader.Grade:
    if lab.kind == "sql":
        return grader.grade_sql(lab, data.text)
    if lab.kind == "python":
        return grader.grade_python(lab, data.text, runner)
    if lab.kind == "answer":
        return grader.grade_answers(lab, data.answers)
    return grader.grade_guided(lab, data.checked, data.text)


def _submission(lab: Lab, data: LabSubmission) -> dict:
    if lab.kind == "answer":
        return {"answers": list(data.answers)}
    if lab.kind == "guided":
        return {"checked": list(data.checked), "report": data.text}
    return {"text": data.text}


# ---------------------------------------------------------------------------- banco
def _precheck(conn, attempt_uuid: str) -> labs_repo.LabAttemptRow | None:
    _require_awakened(conn)
    return labs_repo.attempt_by_uuid(conn, attempt_uuid)


def _duplicate(conn, lab: Lab, row: labs_repo.LabAttemptRow) -> LabResult:
    grade = grader.Grade(row.passed, row.score, row.total, ("Esta tentativa já foi registrada.",))
    return LabResult(row.uuid, lab, grade, LearningResult(duplicate=True))


def _disciplines(conn) -> dict[str, repo.Discipline]:
    return {d.code: d for d in repo.list_disciplines(conn)}


def _record(conn, lab: Lab, data: LabSubmission, grade: grader.Grade, today: date) -> LabResult:
    origin = "user" if lab.kind == "guided" else "system"
    with transaction(conn):
        _require_awakened(conn)
        if (row := labs_repo.attempt_by_uuid(conn, data.attempt_uuid)) is not None:
            return _duplicate(conn, lab, row)
        disc = _disciplines(conn).get(lab.discipline)
        skill = next((s for s in lrepo.list_skills(conn) if s.code == lab.skill), None) if lab.skill else None
        prior = labs_repo.attempts(conn, lab.key)
        sched_before = rules.schedule((a.finished_on, a.passed) for a in prior)
        before = skill_states.compute_states(conn)
        labs_repo.insert_attempt(
            conn, attempt_uuid=data.attempt_uuid, lab_key=lab.key, kind=lab.kind,
            discipline_id=disc.id if disc else None, skill_id=skill.id if skill else None,
            passed=grade.passed, score=grade.score, total=grade.total, submission=_submission(lab, data),
            feedback={"lines": list(grade.lines)}, finished_on=today.isoformat(), finished_at=iso_now(),
        )
        audit.append_event(conn, event_type="lab.finished", origin=origin, payload={
            "attempt": data.attempt_uuid, "lab": lab.key, "passed": grade.passed, "score": grade.score,
            "total": grade.total,
        })

        activity: ActivityResult | None = None
        first_pass = review = False
        evidence_skill = evidence_skipped = None
        if grade.passed:
            first_id = stable_id("lab-passed", lab.key)
            if repo.activity_by_uuid(conn, first_id) is None:
                first_pass = True
                activity = award_activity(
                    conn, ActivityInput(first_id, "exercise", f"Laboratório aprovado: {lab.title}"[:200], today,
                                        disc.id if disc else None),
                    today, origin=origin,
                )
                if skill is not None:
                    if before.get(skill.id) == SkillState.LOCKED:
                        evidence_skipped = skill.name
                    else:
                        kind = "lab" if lab.kind == "guided" else "exercise"
                        if lrepo.insert_evidence(
                            conn, evidence_uuid=stable_id("lab-evidence", lab.key), skill_id=skill.id, kind=kind,
                            level=EVIDENCE_KINDS[kind], source="user" if lab.kind == "guided" else "system",
                            source_ref=data.attempt_uuid,
                            description=f"Laboratório aprovado: {lab.title} ({grade.score}/{grade.total}).",
                            link="", occurred_on=today.isoformat(), recorded_at=iso_now(),
                        ):
                            audit.append_event(conn, event_type="evidence.registered", origin=origin,
                                               payload={"skill": skill.uuid, "kind": kind, "lab": lab.key})
                            evidence_skill = skill.name
            elif rules.is_due(sched_before, today):
                assert sched_before is not None
                activity = award_activity(
                    conn, ActivityInput(stable_id("lab-review", lab.key, sched_before.due.isoformat()), "simple",
                                        f"Revisão de laboratório: {lab.title}"[:200], today, disc.id if disc else None),
                    today, origin=origin,
                )
                review = not activity.duplicate
        changes, attributes = _finish_skill_changes(conn, before, origin)
        after = rules.schedule([*((a.finished_on, a.passed) for a in prior), (today, grade.passed)])
    return LabResult(
        data.attempt_uuid, lab, grade,
        LearningResult(activity=activity, skill_changes=tuple(changes), attribute_changes=attributes),
        first_pass=first_pass, review=review, next_due=after.due if after else None,
        evidence_skill=evidence_skill, evidence_skipped=evidence_skipped,
    )


def _overview(conn, today: date) -> LabOverview:
    discs = _disciplines(conn)
    history: dict[str, list[tuple[date, bool]]] = defaultdict(list)
    for a in labs_repo.attempts(conn):
        history[a.lab_key].append((a.finished_on, a.passed))
    views = []
    for lab in LABS:
        d = discs.get(lab.discipline)
        s = rules.schedule(history.get(lab.key, ()))
        views.append(LabView(
            lab=lab, discipline_id=d.id if d else None, discipline_name=d.name if d else lab.discipline,
            area_code=d.area_code if d else "", area_name=d.area_name if d else "", schedule=s,
            status=rules.status(s, today), attempts=len(history.get(lab.key, ())),
        ))
    return LabOverview(
        labs=tuple(views),
        due=sum(1 for v in views if v.status == "due"),
        passed=sum(1 for v in views if v.schedule is not None and v.schedule.ever_passed),
    )
