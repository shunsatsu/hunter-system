"""Exame de Reavaliação (Fase 3, decisão L9).

Fluxo (prompt mestre, seção 9.1):
 1. Verificar pré-requisitos — critérios do próximo rank e preparação após reprovação.
 2. Identificar disciplinas envolvidas — as das habilidades desbloqueadas.
 3. Preparar avaliação — perguntas sorteadas dessas habilidades + desafios práticos.
 4–5. Aplicar teoria e prática — na interface; as respostas são avaliadas aqui.
 6. Registrar desempenho — tentativa (kind="exam") + respostas + evidências dos desafios.
 7. Pontos fortes e lacunas — por habilidade.
 8. Verificar critérios de aprovação — teoria ≥ 70% e todos os desafios concluídos,
    com os critérios do rank ainda cumpridos.
 9. Registrar o resultado — e conceder o rank, se aprovado.

Uma reprovação nunca remove XP, níveis, habilidades nem conquistas.
O exame não rende XP: a recompensa é o rank.
"""

from __future__ import annotations

import random
import sqlite3
import uuid
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import date

from hunter_system.clock import iso_now
from hunter_system.domain import exam, ranks
from hunter_system.domain.skills import SkillState
from hunter_system.persistence import audit
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services import skill_states
from hunter_system.services.learning_service import AnswerFeedback, PlannedQuestion, _clean_link, stable_id
from hunter_system.services.progression_service import ProgressionError, _clean, _criteria_snapshot, _local_today
from hunter_system.services.skill_states import SkillChange


@dataclass(frozen=True)
class Challenge:
    skill_id: int
    skill_name: str
    discipline_name: str
    text: str


@dataclass(frozen=True)
class ExamPlan:
    reevaluation_uuid: str
    target_rank: str
    disciplines: tuple[str, ...]
    questions: tuple[PlannedQuestion, ...]
    challenges: tuple[Challenge, ...]


@dataclass(frozen=True)
class ChallengeAnswer:
    description: str
    link: str = ""


@dataclass(frozen=True)
class ExamSubmission:
    reevaluation_uuid: str
    answers: dict[int, int]
    challenges: dict[int, ChallengeAnswer]


@dataclass(frozen=True)
class ExamResult:
    reevaluation_uuid: str
    target_rank: str
    passed: bool
    outcome: exam.ExamOutcome
    criteria_met: bool
    strengths: tuple[str, ...]
    gaps: tuple[str, ...]
    feedback: tuple[AnswerFeedback, ...] = ()
    rank_granted: str | None = None
    duplicate: bool = False
    skill_changes: tuple[SkillChange, ...] = ()
    attribute_changes: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class PastAttempt:
    uuid: str
    target_rank: str
    started_at: str
    finished_at: str | None
    passed: bool | None
    theory_percent: int | None
    challenges: str | None


@dataclass(frozen=True)
class ReevaluationStatus:
    current: str | None
    target: str | None
    evaluation: ranks.RankEvaluation | None
    can_start: bool
    blockers: tuple[str, ...]
    pending_preparation: tuple[str, ...]
    history: tuple[PastAttempt, ...]
    pass_rule: str = (
        f"Aprovação: teoria com {round(exam.PASS_RATIO * 100)}% ou mais e todos os desafios práticos concluídos."
    )


class ReevaluationService:
    def __init__(self, gateway: DatabaseGateway, today: Callable[[], date] = _local_today, seed: int | None = None) -> None:
        self._gateway = gateway
        self._today = today
        self._rng = random.Random(seed)

    def status(self) -> Future[ReevaluationStatus]:
        return self._gateway.submit(_status)

    def start(self) -> Future[ExamPlan]:
        seed = self._rng.randrange(2**31)
        return self._gateway.submit(lambda c: _start(c, seed))

    def submit(self, data: ExamSubmission) -> Future[ExamResult]:
        return self._gateway.submit(lambda c: _submit(c, data, self._today()))


# ---------------------------------------------------------------------------- status
def _involved(conn: sqlite3.Connection) -> tuple[list[lrepo.SkillRow], dict[int, list[int]]]:
    """Habilidades desbloqueadas (ou dominadas) e as perguntas de cada uma."""
    states = skill_states.compute_states(conn)
    skills = [s for s in lrepo.list_skills(conn) if states[s.id] >= SkillState.UNLOCKED]
    pool: dict[int, list[int]] = defaultdict(list)
    ids = {s.id for s in skills}
    for q in lrepo.list_questions(conn):
        if q.skill_id in ids:
            pool[q.skill_id].append(q.id)
    return skills, dict(pool)


def _pending_preparation(conn: sqlite3.Connection, target: str) -> list[int]:
    last = lrepo.last_finished_reevaluation(conn, target)
    if last is None or last.passed or not last.result:
        return []
    gap_ids = [int(i) for i in last.result.get("gap_skills", [])]
    reviewed = lrepo.skills_answered_since(conn, last.finished_at or last.started_at)
    return [sid for sid in gap_ids if sid not in reviewed]


def _status(conn: sqlite3.Connection) -> ReevaluationStatus:
    current = repo.current_rank(conn)
    target = ranks.next_rank(current)
    evaluation = ranks.evaluate(target, skill_states.rank_facts(conn)) if target else None
    blockers: list[str] = []
    pending: list[str] = []
    if current is None:
        blockers.append("Conclua o Despertar para obter o Rank E.")
    elif target is None:
        blockers.append("Você já está no rank máximo.")
    elif evaluation is None or not evaluation.defined:
        blockers.append(f"Os critérios do Rank {target} ainda não foram definidos.")
    else:
        for c in evaluation.criteria:
            if not c.available:
                blockers.append(f"{c.definition.description}: disponível na Fase {c.definition.available_from_phase}.")
            elif not c.met:
                blockers.append(f"{c.definition.description}: {c.current} de {c.definition.required}.")
        skills, pool = _involved(conn)
        if sum(len(v) for v in pool.values()) < exam.MIN_QUESTIONS:
            blockers.append(f"As habilidades desbloqueadas precisam somar pelo menos {exam.MIN_QUESTIONS} perguntas.")
        if not any(s.challenge.strip() for s in skills):
            blockers.append("Nenhuma habilidade desbloqueada tem desafio prático cadastrado.")
        names = {s.id: s.name for s in lrepo.list_skills(conn)}
        pending = [names[sid] for sid in _pending_preparation(conn, target)]
        if pending:
            blockers.append("Preparação pendente: revise as lacunas da última tentativa.")
    history = tuple(
        PastAttempt(
            r.uuid, r.target_rank, r.started_at, r.finished_at, r.passed,
            round(100 * r.theory_correct / r.theory_total) if r.theory_total else None,
            f"{r.challenges_done}/{r.challenges_total}" if r.challenges_total is not None else None,
        )
        for r in lrepo.list_reevaluations(conn)
    )
    return ReevaluationStatus(current, target, evaluation, not blockers, tuple(blockers), tuple(pending), history)


# ---------------------------------------------------------------------------- início
def _start(conn: sqlite3.Connection, seed: int) -> ExamPlan:
    with transaction(conn):
        status = _status(conn)
        if not status.can_start or status.target is None:
            raise ProgressionError("A Reavaliação ainda não pode começar:\n" + "\n".join(status.blockers))
        skills, pool = _involved(conn)
        question_ids = exam.select_questions(pool, seed)
        with_challenge = [(s.id, s.difficulty) for s in skills if s.challenge.strip()]
        challenge_ids = exam.select_challenges(with_challenge)
        reeval_uuid = str(uuid.uuid4())
        lrepo.insert_reevaluation(
            conn, reeval_uuid=reeval_uuid, target_rank=status.target, started_at=iso_now(),
            plan={"questions": question_ids, "challenges": challenge_ids, "seed": seed},
        )
        audit.append_event(
            conn, event_type="reevaluation.started", origin="user",
            payload={"reevaluation": reeval_uuid, "target": status.target, "questions": len(question_ids),
                     "challenges": len(challenge_ids)},
        )
        questions = lrepo.questions_by_ids(conn, question_ids)
        by_id = {s.id: s for s in skills}
    return ExamPlan(
        reeval_uuid,
        status.target,
        tuple(sorted({s.discipline_name for s in skills})),
        tuple(PlannedQuestion(q.id, q.skill_id, q.prompt, q.options) for q in (questions[i] for i in question_ids)),
        tuple(Challenge(sid, by_id[sid].name, by_id[sid].discipline_name, by_id[sid].challenge) for sid in challenge_ids),
    )


# ---------------------------------------------------------------------------- envio
def _submit(conn: sqlite3.Connection, data: ExamSubmission, today: date) -> ExamResult:
    with transaction(conn):
        row = lrepo.reevaluation_by_uuid(conn, data.reevaluation_uuid)
        if row is None:
            raise ProgressionError("Reavaliação não encontrada.")
        names = {s.id: s.name for s in lrepo.list_skills(conn)}
        if row.finished_at is not None:
            result = row.result or {}
            return ExamResult(
                row.uuid, row.target_rank, bool(row.passed),
                exam.ExamOutcome(row.theory_correct or 0, row.theory_total or 0, row.challenges_done or 0, row.challenges_total or 0),
                bool(result.get("criteria_met")),
                tuple(names[i] for i in result.get("strength_skills", [])),
                tuple(names[i] for i in result.get("gap_skills", [])),
                rank_granted=row.target_rank if row.passed else None,
                duplicate=True,
            )

        planned_q: list[int] = list(row.plan["questions"])
        planned_c: list[int] = list(row.plan["challenges"])
        if set(data.answers) != set(planned_q):
            raise ProgressionError("Responda todas as perguntas do exame.")
        if set(data.challenges) - set(planned_c):
            raise ProgressionError("O envio cita desafios que não fazem parte do exame.")
        questions = lrepo.questions_by_ids(conn, planned_q)
        feedback = tuple(AnswerFeedback(questions[qid], data.answers[qid]) for qid in planned_q)
        for fb in feedback:
            if not 0 <= fb.chosen_index < len(fb.question.options):
                raise ProgressionError("Resposta fora das opções.")
        cleaned: dict[int, tuple[str, str]] = {}
        for sid, ans in data.challenges.items():
            text = _clean(ans.description, "descrição do desafio", max_len=2000, required=False)
            if text:
                cleaned[sid] = (text, _clean_link(ans.link))

        before = skill_states.compute_states(conn)
        now = iso_now()
        correct = sum(1 for fb in feedback if fb.correct)
        attempt_id = lrepo.insert_attempt(
            conn, attempt_uuid=stable_id("exam", row.uuid), kind="exam", skill_id=None, finished_at=now,
            finished_on=today.isoformat(), total=len(feedback), correct=correct,
            passed=exam.ExamOutcome(correct, len(feedback), 0, 0).theory_ok,
        )
        for fb in feedback:
            lrepo.insert_answer(
                conn, attempt_id=attempt_id, question_id=fb.question.id, chosen_index=fb.chosen_index,
                correct=fb.correct, answered_on=today.isoformat(),
            )
        for sid, (text, link) in cleaned.items():
            lrepo.insert_evidence(
                conn, evidence_uuid=stable_id("exam-challenge", row.uuid, str(sid)), skill_id=sid, kind="exercise",
                level=2, source="reevaluation", source_ref=row.uuid, description=text, link=link,
                occurred_on=today.isoformat(), recorded_at=now,
            )

        outcome = exam.ExamOutcome(correct, len(feedback), len(cleaned), len(planned_c))
        by_skill: dict[int, list[bool]] = defaultdict(list)
        for fb in feedback:
            by_skill[fb.question.skill_id].append(fb.correct)
        strengths = sorted(sid for sid, oks in by_skill.items() if all(oks))
        gaps = sorted(sid for sid, oks in by_skill.items() if not all(oks))

        evaluation = ranks.evaluate(row.target_rank, skill_states.rank_facts(conn))
        criteria_met = evaluation.all_met
        passed = outcome.passed and criteria_met
        lrepo.finish_reevaluation(
            conn, reeval_id=row.id, finished_at=now, theory_correct=correct, theory_total=len(feedback),
            challenges_done=len(cleaned), challenges_total=len(planned_c), passed=passed,
            result={"strength_skills": strengths, "gap_skills": gaps, "criteria_met": criteria_met,
                    "criteria": _criteria_snapshot(evaluation)},
        )
        audit.append_event(
            conn, event_type="reevaluation.finished", origin="user",
            payload={"reevaluation": row.uuid, "target": row.target_rank, "passed": passed,
                     "theory": f"{correct}/{len(feedback)}", "challenges": f"{len(cleaned)}/{len(planned_c)}"},
        )
        granted = None
        if passed and repo.current_rank(conn) != row.target_rank:
            repo.insert_rank(conn, row.target_rank, "reevaluation", _criteria_snapshot(evaluation))
            audit.append_event(conn, event_type="rank.achieved", origin="system", payload={"rank": row.target_rank})
            granted = row.target_rank
        changes, attributes = skill_states.reconcile_skill_bonuses(conn, before)
        for ch in changes:
            audit.append_event(
                conn, event_type="skill.state_changed", origin="system",
                payload={"skill": ch.skill_id, "from": ch.before.code, "to": ch.after.code},
            )
    return ExamResult(
        row.uuid, row.target_rank, passed, outcome, criteria_met,
        tuple(names[i] for i in strengths), tuple(names[i] for i in gaps), feedback,
        rank_granted=granted, skill_changes=tuple(changes), attribute_changes=attributes,
    )
