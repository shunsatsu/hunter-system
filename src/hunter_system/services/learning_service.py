"""Serviço de aprendizagem (Fase 3, decisões L2–L8).

- Habilidades: estado calculado a partir de evidências e pré-requisitos (L2, L4).
- Evidências: registros estruturados; o usuário registra níveis 2–3, o app concede
  o nível 1 ao aprovar um questionário (L3). Correção só por estorno.
- Trilhas e conteúdos: iniciado → estudado → revisado → avaliado.
- Questionários e revisões: respostas avaliadas aqui, nunca na interface.
  Revisão espaçada pelo sistema Leitner, calculada do histórico de respostas (L6).
- Lacunas: automáticas (com o motivo) e registradas pelo usuário (L7).
- XP (L8): conteúdo estudado = "Módulo de estudo"; revisão com 5+ respostas =
  "Atividade simples"; questionário aprovado pela 1ª vez = "Avaliação relevante".
  Tudo passa por `award_activity` (mesmo teto, histórico e estorno).
  Desbloquear/dominar habilidade rende atributos, sem XP extra.
"""

from __future__ import annotations

import random
import re
import sqlite3
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import date

from hunter_system.clock import iso_now
from hunter_system.domain import skills as rules
from hunter_system.domain import study
from hunter_system.domain.levels import LevelProgress
from hunter_system.domain.skills import SkillState
from hunter_system.persistence import audit
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import transaction
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.services import skill_states
from hunter_system.services.progression_service import (
    ActivityInput,
    ActivityResult,
    ProgressionError,
    _clean,
    _local_today,
    award_activity,
)
from hunter_system.services.skill_states import SkillChange

# Identificadores determinísticos: a mesma ação nunca rende XP duas vezes.
_NS = uuid.UUID("6f1c0f9e-6a43-4f63-9a51-3d2f6c7b8e10")
CONTENT_KINDS = ("lesson", "reading", "video", "exercise", "other")
_URL = re.compile(r"^https?://\S+$")


def stable_id(*parts: str) -> str:
    return str(uuid.uuid5(_NS, ":".join(parts)))


# ---------------------------------------------------------------------------- entradas
@dataclass(frozen=True)
class SkillInput:
    discipline_id: int
    name: str
    category: str
    difficulty: int
    description: str = ""
    challenge: str = ""
    prerequisite_groups: tuple[tuple[int, ...], ...] = ()


@dataclass(frozen=True)
class EvidenceInput:
    request_id: str
    skill_id: int
    kind: str
    description: str
    occurred_on: date
    link: str = ""


@dataclass(frozen=True)
class QuestionInput:
    skill_id: int
    prompt: str
    options: tuple[str, ...]
    correct_index: int
    explanation: str = ""


@dataclass(frozen=True)
class TrackInput:
    name: str
    description: str = ""
    discipline_id: int | None = None


@dataclass(frozen=True)
class ContentInput:
    discipline_id: int
    title: str
    kind: str = "lesson"
    track_id: int | None = None
    skill_id: int | None = None
    link: str = ""


@dataclass(frozen=True)
class GapInput:
    request_id: str
    text: str
    discipline_id: int | None = None
    skill_id: int | None = None


@dataclass(frozen=True)
class QuizSubmission:
    attempt_uuid: str
    kind: str  # quiz | review
    answers: dict[int, int]  # pergunta → opção escolhida
    skill_id: int | None = None


# ---------------------------------------------------------------------------- saídas
@dataclass(frozen=True)
class SkillView:
    skill: lrepo.SkillRow
    state: SkillState
    prerequisite_groups: tuple[tuple[int, ...], ...]
    max_evidence_level: int
    quiz_passed: bool
    question_count: int


@dataclass(frozen=True)
class SkillTree:
    discipline: repo.Discipline
    skills: tuple[SkillView, ...]
    depths: dict[int, int]

    def edges(self) -> list[tuple[int, int, int]]:
        """(pré-requisito, habilidade, grupo)."""
        return [
            (req, view.skill.id, group_no)
            for view in self.skills
            for group_no, group in enumerate(view.prerequisite_groups, start=1)
            for req in group
        ]


@dataclass(frozen=True)
class SkillDetail:
    view: SkillView
    prerequisite_names: tuple[tuple[str, ...], ...]
    evidences: tuple[lrepo.EvidenceRow, ...]
    contents: tuple[lrepo.ContentRow, ...]
    attempts: tuple[lrepo.AttemptRow, ...]
    dependents: tuple[str, ...]


@dataclass(frozen=True)
class SkillDisciplines:
    disciplines: tuple[tuple[repo.Discipline, int], ...]  # (disciplina, nº de habilidades)


@dataclass(frozen=True)
class LearningResult:
    """Resultado comum das ações de estudo: XP, atributos e habilidades que mudaram."""

    duplicate: bool = False
    activity: ActivityResult | None = None
    skill_changes: tuple[SkillChange, ...] = ()
    attribute_changes: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class PlannedQuestion:
    id: int
    skill_id: int
    prompt: str
    options: tuple[str, ...]


@dataclass(frozen=True)
class QuizPlan:
    attempt_uuid: str
    kind: str
    skill_id: int | None
    title: str
    questions: tuple[PlannedQuestion, ...]


@dataclass(frozen=True)
class AnswerFeedback:
    question: lrepo.QuestionRow
    chosen_index: int

    @property
    def correct(self) -> bool:
        return self.chosen_index == self.question.correct_index


@dataclass(frozen=True)
class QuizResult:
    attempt_uuid: str
    kind: str
    correct: int
    total: int
    passed: bool
    feedback: tuple[AnswerFeedback, ...]
    learning: LearningResult
    first_pass: bool = False

    @property
    def percent(self) -> int:
        return study.score_percent(self.correct, self.total)


@dataclass(frozen=True)
class TrackView:
    track: lrepo.TrackRow
    total: int
    studied: int


@dataclass(frozen=True)
class ContentView:
    content: lrepo.ContentRow
    state: str


@dataclass(frozen=True)
class ReviewSummary:
    due: int
    cards: int
    boxes: dict[int, int]
    next_due: date | None


@dataclass(frozen=True)
class GapView:
    kind: str
    reason: str
    skill_id: int | None
    skill_name: str | None
    discipline_name: str | None
    manual_uuid: str | None = None


@dataclass(frozen=True)
class DisciplineDetail:
    discipline: repo.Discipline
    level: LevelProgress
    self_assessment: int | None
    skills: tuple[SkillView, ...]
    contents_total: int
    contents_studied: int
    attempts: tuple[tuple[str, lrepo.AttemptRow], ...]  # (habilidade, tentativa)
    activities: tuple[repo.ActivityRow, ...]
    gaps: tuple[GapView, ...]
    next_objectives: tuple[SkillView, ...]


# ---------------------------------------------------------------------------- serviço
class LearningService:
    def __init__(self, gateway: DatabaseGateway, today: Callable[[], date] = _local_today, seed: int | None = None) -> None:
        self._gateway = gateway
        self._today = today
        self._rng = random.Random(seed)

    def today(self) -> date:
        return self._today()

    # habilidades ---------------------------------------------------------
    def skills(self) -> Future[list[lrepo.SkillRow]]:
        return self._gateway.submit(lrepo.list_skills)

    def skill_disciplines(self) -> Future[SkillDisciplines]:
        return self._gateway.submit(_skill_disciplines)

    def skill_tree(self, discipline_id: int) -> Future[SkillTree]:
        return self._gateway.submit(lambda c: _skill_tree(c, discipline_id))

    def skill_detail(self, skill_id: int) -> Future[SkillDetail]:
        return self._gateway.submit(lambda c: _skill_detail(c, skill_id))

    def add_skill(self, data: SkillInput) -> Future[lrepo.SkillRow]:
        return self._gateway.submit(lambda c: _add_skill(c, data))

    def register_evidence(self, data: EvidenceInput) -> Future[LearningResult]:
        return self._gateway.submit(lambda c: _register_evidence(c, data, self._today()))

    def reverse_evidence(self, evidence_uuid: str, reason: str) -> Future[LearningResult]:
        return self._gateway.submit(lambda c: _reverse_evidence(c, evidence_uuid, reason))

    def add_question(self, data: QuestionInput) -> Future[int]:
        return self._gateway.submit(lambda c: _add_question(c, data))

    # questionários e revisões -------------------------------------------
    def quiz_plan(self, skill_id: int) -> Future[QuizPlan]:
        return self._gateway.submit(lambda c: _quiz_plan(c, skill_id, self._rng))

    def review_plan(self) -> Future[QuizPlan]:
        return self._gateway.submit(lambda c: _review_plan(c, self._today()))

    def submit_answers(self, data: QuizSubmission) -> Future[QuizResult]:
        return self._gateway.submit(lambda c: _submit_answers(c, data, self._today()))

    def review_summary(self) -> Future[ReviewSummary]:
        return self._gateway.submit(lambda c: _review_summary(c, self._today()))

    # trilhas e conteúdos -------------------------------------------------
    def tracks(self) -> Future[list[TrackView]]:
        return self._gateway.submit(_tracks)

    def track_contents(self, track_id: int) -> Future[list[ContentView]]:
        return self._gateway.submit(lambda c: _content_views(c, lrepo.list_contents(c, track_id=track_id)))

    def add_track(self, data: TrackInput) -> Future[lrepo.TrackRow]:
        return self._gateway.submit(lambda c: _add_track(c, data))

    def add_content(self, data: ContentInput) -> Future[lrepo.ContentRow]:
        return self._gateway.submit(lambda c: _add_content(c, data))

    def start_content(self, content_uuid: str) -> Future[LearningResult]:
        return self._gateway.submit(lambda c: _content_event(c, content_uuid, "started", self._today()))

    def mark_studied(self, content_uuid: str) -> Future[LearningResult]:
        return self._gateway.submit(lambda c: _content_event(c, content_uuid, "studied", self._today()))

    # lacunas e detalhe ---------------------------------------------------
    def gaps(self) -> Future[list[GapView]]:
        return self._gateway.submit(lambda c: _gaps(c, self._today()))

    def add_gap(self, data: GapInput) -> Future[bool]:
        return self._gateway.submit(lambda c: _add_gap(c, data))

    def close_gap(self, note_uuid: str, reason: str) -> Future[bool]:
        return self._gateway.submit(lambda c: _close_gap(c, note_uuid, reason))

    def discipline_detail(self, discipline_id: int) -> Future[DisciplineDetail]:
        return self._gateway.submit(lambda c: _discipline_detail(c, discipline_id, self._today()))


# ---------------------------------------------------------------------------- auxiliares
def _require_awakened(conn: sqlite3.Connection) -> None:
    if repo.get_character(conn) is None:
        raise ProgressionError("Conclua o Despertar antes de usar o estudo e as habilidades.")


def _skill_or_fail(conn: sqlite3.Connection, skill_id: int) -> lrepo.SkillRow:
    skill = lrepo.get_skill(conn, skill_id)
    if skill is None:
        raise ProgressionError("Habilidade não encontrada.")
    return skill


def _clean_link(link: str) -> str:
    value = (link or "").strip()
    if value and (len(value) > 500 or not _URL.match(value)):
        raise ProgressionError("O link deve começar com http:// ou https:// e ter até 500 caracteres.")
    return value


def _views(conn: sqlite3.Connection, skills: list[lrepo.SkillRow] | None = None) -> dict[int, SkillView]:
    prereqs = lrepo.prerequisites(conn)
    facts = skill_states.skill_facts(conn)
    states = rules.compute_states(prereqs, facts)
    counts = lrepo.question_counts(conn)
    rows = skills if skills is not None else lrepo.list_skills(conn)
    return {
        s.id: SkillView(
            skill=s,
            state=states[s.id],
            prerequisite_groups=tuple(tuple(g) for g in prereqs.get(s.id, [])),
            max_evidence_level=facts[s.id].max_evidence_level,
            quiz_passed=facts[s.id].quiz_passed,
            question_count=counts.get(s.id, 0),
        )
        for s in rows
    }


def _finish_skill_changes(conn: sqlite3.Connection, before: dict[int, SkillState], origin: str) -> tuple[list[SkillChange], dict[str, int]]:
    changes, attributes = skill_states.reconcile_skill_bonuses(conn, before)
    for ch in changes:
        audit.append_event(
            conn, event_type="skill.state_changed", origin=origin,
            payload={"skill": ch.skill_id, "from": ch.before.code, "to": ch.after.code},
        )
    return changes, attributes


# ---------------------------------------------------------------------------- habilidades
def _skill_disciplines(conn: sqlite3.Connection) -> SkillDisciplines:
    counts = Counter(s.discipline_id for s in lrepo.list_skills(conn))
    disciplines = [d for d in repo.list_disciplines(conn) if d.id in counts]
    return SkillDisciplines(tuple((d, counts[d.id]) for d in disciplines))


def _skill_tree(conn: sqlite3.Connection, discipline_id: int) -> SkillTree:
    discipline = repo.get_discipline(conn, discipline_id)
    if discipline is None:
        raise ProgressionError("Disciplina inexistente.")
    skills = lrepo.list_skills(conn, discipline_id)
    views = _views(conn, skills)
    local = {s.id for s in skills}
    requires = {sid: [r for g in v.prerequisite_groups for r in g if r in local] for sid, v in views.items()}
    return SkillTree(discipline, tuple(views[s.id] for s in skills), rules.depths(requires))


def _skill_detail(conn: sqlite3.Connection, skill_id: int) -> SkillDetail:
    skill = _skill_or_fail(conn, skill_id)
    views = _views(conn)
    view = views[skill_id]
    names = {sid: v.skill.name for sid, v in views.items()}
    dependents = tuple(
        v.skill.name for v in views.values() if any(skill_id in g for g in v.prerequisite_groups)
    )
    return SkillDetail(
        view=view,
        prerequisite_names=tuple(tuple(names[r] for r in g) for g in view.prerequisite_groups),
        evidences=tuple(lrepo.list_evidence(conn, skill.id)),
        contents=tuple(lrepo.list_contents(conn, skill_id=skill.id)),
        attempts=tuple(lrepo.list_attempts(conn, kind="quiz", skill_id=skill.id, limit=10)),
        dependents=dependents,
    )


def _add_skill(conn: sqlite3.Connection, data: SkillInput) -> lrepo.SkillRow:
    name = _clean(data.name, "nome da habilidade", max_len=80)
    category = _clean(data.category, "categoria", max_len=60)
    description = _clean(data.description, "descrição", max_len=2000, required=False)
    challenge = _clean(data.challenge, "desafio prático", max_len=2000, required=False)
    lo, hi = rules.DIFFICULTY_RANGE
    if type(data.difficulty) is not int or not lo <= data.difficulty <= hi:
        raise ProgressionError(f"A dificuldade vai de {lo} a {hi}.")
    groups = [tuple(dict.fromkeys(g)) for g in data.prerequisite_groups if g]
    with transaction(conn):
        if repo.get_discipline(conn, data.discipline_id) is None:
            raise ProgressionError("Disciplina inexistente.")
        if lrepo.skill_name_taken(conn, data.discipline_id, name):
            raise ProgressionError("Já existe uma habilidade com esse nome nessa disciplina.")
        local = {s.id for s in lrepo.list_skills(conn, data.discipline_id)}
        for group in groups:
            if not set(group) <= local:
                raise ProgressionError("Os pré-requisitos devem ser habilidades da mesma disciplina.")
        skill_id = lrepo.insert_skill(
            conn, discipline_id=data.discipline_id, name=name, category=category, difficulty=data.difficulty,
            description=description, challenge=challenge, now=iso_now(),
        )
        for group_no, group in enumerate(groups, start=1):
            for requires in group:
                lrepo.insert_prerequisite(conn, skill_id, group_no, requires)
        skill = lrepo.get_skill(conn, skill_id)
        assert skill is not None
        audit.append_event(
            conn, event_type="skill.created", origin="user",
            payload={"skill": skill.uuid, "name": name, "discipline": data.discipline_id, "groups": len(groups)},
        )
    return skill


def _register_evidence(conn: sqlite3.Connection, data: EvidenceInput, today: date) -> LearningResult:
    if data.kind not in rules.USER_EVIDENCE_KINDS:
        raise ProgressionError("Tipo de evidência inválido. Use exercício, laboratório ou projeto.")
    description = _clean(data.description, "descrição da evidência", max_len=2000)
    link = _clean_link(data.link)
    if data.occurred_on > today:
        raise ProgressionError("A data da evidência não pode estar no futuro.")
    try:
        uuid.UUID(data.request_id)
    except ValueError as exc:
        raise ProgressionError("Identificador de operação inválido.") from exc
    with transaction(conn):
        _require_awakened(conn)
        if lrepo.evidence_by_uuid(conn, data.request_id) is not None:
            return LearningResult(duplicate=True)
        skill = _skill_or_fail(conn, data.skill_id)
        before = skill_states.compute_states(conn)
        if before[skill.id] == SkillState.LOCKED:
            raise ProgressionError("Essa habilidade ainda está bloqueada: cumpra um grupo de pré-requisitos antes.")
        lrepo.insert_evidence(
            conn, evidence_uuid=data.request_id, skill_id=skill.id, kind=data.kind, level=rules.EVIDENCE_KINDS[data.kind],
            source="user", source_ref="", description=description, link=link,
            occurred_on=data.occurred_on.isoformat(), recorded_at=iso_now(),
        )
        audit.append_event(
            conn, event_type="evidence.registered", origin="user",
            payload={"evidence": data.request_id, "skill": skill.uuid, "kind": data.kind, "level": rules.EVIDENCE_KINDS[data.kind]},
        )
        changes, attributes = _finish_skill_changes(conn, before, "user")
    return LearningResult(skill_changes=tuple(changes), attribute_changes=attributes)


def _reverse_evidence(conn: sqlite3.Connection, evidence_uuid: str, reason: str) -> LearningResult:
    why = _clean(reason, "motivo do estorno", max_len=200)
    with transaction(conn):
        ev = lrepo.evidence_by_uuid(conn, evidence_uuid)
        if ev is None:
            raise ProgressionError("Evidência não encontrada.")
        if not ev.active:
            return LearningResult(duplicate=True)
        before = skill_states.compute_states(conn)
        lrepo.reverse_evidence(conn, ev.id, iso_now(), why)
        audit.append_event(
            conn, event_type="evidence.reversed", origin="user", payload={"evidence": ev.uuid, "reason": why}
        )
        changes, attributes = _finish_skill_changes(conn, before, "user")
    return LearningResult(skill_changes=tuple(changes), attribute_changes=attributes)


def _add_question(conn: sqlite3.Connection, data: QuestionInput) -> int:
    prompt = _clean(data.prompt, "enunciado", max_len=1000)
    options = [_clean(o, "opção", max_len=300) for o in data.options]
    explanation = _clean(data.explanation, "explicação", max_len=2000, required=False)
    if not 2 <= len(options) <= 6:
        raise ProgressionError("A pergunta precisa de 2 a 6 opções.")
    if len({o.lower() for o in options}) != len(options):
        raise ProgressionError("As opções devem ser diferentes entre si.")
    if not 0 <= data.correct_index < len(options):
        raise ProgressionError("Escolha qual opção é a correta.")
    with transaction(conn):
        skill = _skill_or_fail(conn, data.skill_id)
        question_id = lrepo.insert_question(
            conn, skill_id=skill.id, prompt=prompt, options=options, correct_index=data.correct_index,
            explanation=explanation, now=iso_now(),
        )
        audit.append_event(conn, event_type="question.created", origin="user", payload={"skill": skill.uuid, "question": question_id})
    return question_id


# ---------------------------------------------------------------------------- questionários e revisões
def _planned(q: lrepo.QuestionRow) -> PlannedQuestion:
    return PlannedQuestion(q.id, q.skill_id, q.prompt, q.options)


def _quiz_plan(conn: sqlite3.Connection, skill_id: int, rng: random.Random) -> QuizPlan:
    _require_awakened(conn)
    skill = _skill_or_fail(conn, skill_id)
    if skill_states.compute_states(conn)[skill.id] == SkillState.LOCKED:
        raise ProgressionError("Essa habilidade ainda está bloqueada: cumpra um grupo de pré-requisitos antes.")
    questions = lrepo.list_questions(conn, skill.id)
    if not questions:
        raise ProgressionError("Essa habilidade ainda não tem perguntas. Cadastre uma em \"Nova pergunta\".")
    chosen = rng.sample(questions, min(study.QUIZ_SIZE, len(questions)))
    return QuizPlan(str(uuid.uuid4()), "quiz", skill.id, f"Questionário: {skill.name}", tuple(_planned(q) for q in chosen))


def _cards(conn: sqlite3.Connection) -> dict[int, study.CardState]:
    cards: dict[int, study.CardState] = {}
    for question_id, answers in lrepo.answer_history(conn).items():
        card = study.card_state(answers)
        if card is not None:
            cards[question_id] = card
    return cards


def _review_plan(conn: sqlite3.Connection, today: date) -> QuizPlan:
    _require_awakened(conn)
    due = sorted(((c.due, qid) for qid, c in _cards(conn).items() if study.is_due(c, today)))
    if not due:
        raise ProgressionError("Nenhuma revisão pendente hoje.")
    ids = [qid for _, qid in due[: study.REVIEW_SESSION_SIZE]]
    questions = lrepo.questions_by_ids(conn, ids)
    return QuizPlan(str(uuid.uuid4()), "review", None, "Revisão do dia", tuple(_planned(questions[i]) for i in ids))


def _review_summary(conn: sqlite3.Connection, today: date) -> ReviewSummary:
    cards = _cards(conn)
    boxes = Counter(c.box for c in cards.values())
    upcoming = [c.due for c in cards.values() if not study.is_due(c, today)]
    return ReviewSummary(
        due=sum(1 for c in cards.values() if study.is_due(c, today)),
        cards=len(cards),
        boxes={b: boxes.get(b, 0) for b in range(1, len(study.BOX_INTERVALS) + 1)},
        next_due=min(upcoming) if upcoming else None,
    )


def _submit_answers(conn: sqlite3.Connection, data: QuizSubmission, today: date) -> QuizResult:
    if data.kind not in ("quiz", "review"):
        raise ProgressionError("Tipo de tentativa inválido.")
    if not data.answers:
        raise ProgressionError("Responda pelo menos uma pergunta.")
    try:
        uuid.UUID(data.attempt_uuid)
    except ValueError as exc:
        raise ProgressionError("Identificador de operação inválido.") from exc

    with transaction(conn):
        _require_awakened(conn)
        questions = lrepo.questions_by_ids(conn, list(data.answers))
        if len(questions) != len(data.answers):
            raise ProgressionError("A tentativa cita perguntas inexistentes.")
        feedback = tuple(AnswerFeedback(questions[qid], chosen) for qid, chosen in data.answers.items())
        for fb in feedback:
            if not 0 <= fb.chosen_index < len(fb.question.options):
                raise ProgressionError("Resposta fora das opções.")
        correct = sum(1 for fb in feedback if fb.correct)
        total = len(feedback)
        passed = study.quiz_passed(correct, total)

        existing = lrepo.attempt_by_uuid(conn, data.attempt_uuid)
        if existing is not None:
            return QuizResult(data.attempt_uuid, data.kind, existing.correct, existing.total, existing.passed, feedback,
                              LearningResult(duplicate=True))

        skill = None
        if data.kind == "quiz":
            if data.skill_id is None:
                raise ProgressionError("Questionário sem habilidade.")
            skill = _skill_or_fail(conn, data.skill_id)
            if any(fb.question.skill_id != skill.id for fb in feedback):
                raise ProgressionError("O questionário cita perguntas de outra habilidade.")

        before = skill_states.compute_states(conn)
        now = iso_now()
        attempt_id = lrepo.insert_attempt(
            conn, attempt_uuid=data.attempt_uuid, kind=data.kind, skill_id=skill.id if skill else None,
            finished_at=now, finished_on=today.isoformat(), total=total, correct=correct, passed=passed,
        )
        for fb in feedback:
            lrepo.insert_answer(
                conn, attempt_id=attempt_id, question_id=fb.question.id, chosen_index=fb.chosen_index,
                correct=fb.correct, answered_on=today.isoformat(),
            )
        audit.append_event(
            conn, event_type=f"{data.kind}.finished", origin="user",
            payload={"attempt": data.attempt_uuid, "skill": skill.uuid if skill else None, "correct": correct, "total": total},
        )

        activity: ActivityResult | None = None
        first_pass = False
        if skill is not None and passed:
            has_quiz_evidence = any(e.active and e.kind == "quiz" for e in lrepo.list_evidence(conn, skill.id))
            if not has_quiz_evidence:
                lrepo.insert_evidence(
                    conn, evidence_uuid=stable_id("quiz-evidence", data.attempt_uuid), skill_id=skill.id, kind="quiz",
                    level=1, source="system", source_ref=data.attempt_uuid,
                    description=f"Questionário aprovado com {study.score_percent(correct, total)}% ({correct}/{total}).",
                    link="", occurred_on=today.isoformat(), recorded_at=now,
                )
            activity_id = stable_id("quiz-passed", skill.uuid)
            first_pass = repo.activity_by_uuid(conn, activity_id) is None
            if first_pass:
                activity = award_activity(
                    conn,
                    ActivityInput(activity_id, "assessment", f"Questionário aprovado: {skill.name}", today, skill.discipline_id),
                    today, origin="system",
                )
        elif data.kind == "review" and total >= study.REVIEW_MIN_FOR_XP:
            activity = award_activity(
                conn, ActivityInput(stable_id("review", data.attempt_uuid), "simple", f"Revisão concluída ({total} perguntas)", today),
                today, origin="system",
            )
        changes, attributes = _finish_skill_changes(conn, before, "system")
    return QuizResult(
        data.attempt_uuid, data.kind, correct, total, passed, feedback,
        LearningResult(activity=activity, skill_changes=tuple(changes), attribute_changes=attributes),
        first_pass=first_pass,
    )


# ---------------------------------------------------------------------------- trilhas e conteúdos
def _tracks(conn: sqlite3.Connection) -> list[TrackView]:
    result = []
    for track in lrepo.list_tracks(conn):
        contents = lrepo.list_contents(conn, track_id=track.id)
        result.append(TrackView(track, len(contents), sum(1 for c in contents if c.studied_at)))
    return result


def _content_views(conn: sqlite3.Connection, contents: list[lrepo.ContentRow]) -> list[ContentView]:
    reviews = lrepo.last_review_by_skill(conn)
    quiz_ok = {e.skill_id for e in lrepo.list_evidence(conn) if e.active and e.kind == "quiz"}
    views = []
    for c in contents:
        reviewed = bool(c.studied_at and c.skill_id in reviews and reviews[c.skill_id] >= c.studied_at)
        state = study.content_state(
            started=c.started_at is not None, studied=c.studied_at is not None,
            reviewed_after_study=reviewed, skill_quiz_passed=c.skill_id in quiz_ok,
        )
        views.append(ContentView(c, state))
    return views


def _add_track(conn: sqlite3.Connection, data: TrackInput) -> lrepo.TrackRow:
    name = _clean(data.name, "nome da trilha", max_len=80)
    description = _clean(data.description, "descrição", max_len=2000, required=False)
    with transaction(conn):
        if data.discipline_id is not None and repo.get_discipline(conn, data.discipline_id) is None:
            raise ProgressionError("Disciplina inexistente.")
        if lrepo.track_name_taken(conn, name):
            raise ProgressionError("Já existe uma trilha com esse nome.")
        track_id = lrepo.insert_track(conn, name=name, description=description, discipline_id=data.discipline_id, now=iso_now())
        track = lrepo.get_track(conn, track_id)
        assert track is not None
        audit.append_event(conn, event_type="track.created", origin="user", payload={"track": track.uuid, "name": name})
    return track


def _add_content(conn: sqlite3.Connection, data: ContentInput) -> lrepo.ContentRow:
    title = _clean(data.title, "título do conteúdo", max_len=200)
    if data.kind not in CONTENT_KINDS:
        raise ProgressionError("Tipo de conteúdo inválido.")
    link = _clean_link(data.link)
    with transaction(conn):
        if repo.get_discipline(conn, data.discipline_id) is None:
            raise ProgressionError("Disciplina inexistente.")
        if data.track_id is not None and lrepo.get_track(conn, data.track_id) is None:
            raise ProgressionError("Trilha inexistente.")
        if data.skill_id is not None:
            skill = _skill_or_fail(conn, data.skill_id)
            if skill.discipline_id != data.discipline_id:
                raise ProgressionError("A habilidade escolhida é de outra disciplina.")
        content_id = lrepo.insert_content(
            conn, track_id=data.track_id, discipline_id=data.discipline_id, skill_id=data.skill_id,
            title=title, kind=data.kind, link=link, now=iso_now(),
        )
        content = next(c for c in lrepo.list_contents(conn) if c.id == content_id)
        audit.append_event(conn, event_type="content.created", origin="user", payload={"content": content.uuid, "title": title})
    return content


def _content_event(conn: sqlite3.Connection, content_uuid: str, event: str, today: date) -> LearningResult:
    with transaction(conn):
        _require_awakened(conn)
        content = lrepo.content_by_uuid(conn, content_uuid)
        if content is None:
            raise ProgressionError("Conteúdo não encontrado.")
        before = skill_states.compute_states(conn)
        now = iso_now()
        started = lrepo.insert_content_event(conn, content.id, "started", now)
        if event == "started":
            if started:
                audit.append_event(conn, event_type="content.started", origin="user", payload={"content": content.uuid})
            changes, attributes = _finish_skill_changes(conn, before, "user")
            return LearningResult(duplicate=not started, skill_changes=tuple(changes), attribute_changes=attributes)

        if not lrepo.insert_content_event(conn, content.id, "studied", now):
            return LearningResult(duplicate=True)
        audit.append_event(conn, event_type="content.studied", origin="user", payload={"content": content.uuid})
        activity = award_activity(
            conn,
            ActivityInput(stable_id("content-studied", content.uuid), "study_module",
                          f"Conteúdo estudado: {content.title}"[:200], today, content.discipline_id),
            today, origin="user",
        )
        changes, attributes = _finish_skill_changes(conn, before, "user")
    return LearningResult(activity=activity, skill_changes=tuple(changes), attribute_changes=attributes)


# ---------------------------------------------------------------------------- lacunas
def _gaps(conn: sqlite3.Connection, today: date) -> list[GapView]:
    skills = {s.id: s for s in lrepo.list_skills(conn)}
    questions = {q.id: q for q in lrepo.list_questions(conn)}
    history = lrepo.answer_history(conn)
    wrong_by_skill: dict[int, int] = defaultdict(int)
    overdue_by_skill: dict[int, int] = defaultdict(int)
    for qid, answers in history.items():
        skill_id = questions[qid].skill_id
        if study.wrong_answer_gap([ok for _, ok in answers]):
            wrong_by_skill[skill_id] += 1
        card = study.card_state(answers)
        if card is not None and study.overdue_gap(card, today):
            overdue_by_skill[skill_id] += 1

    gaps: list[GapView] = []

    def add(kind: str, skill_id: int, reason: str) -> None:
        s = skills[skill_id]
        gaps.append(GapView(kind, reason, s.id, s.name, s.discipline_name))

    for sid, n in sorted(wrong_by_skill.items()):
        add("wrong_answers", sid, f"{n} pergunta(s) errada(s) {study.WRONG_GAP_COUNT}+ vezes nas últimas {study.WRONG_GAP_WINDOW} respostas")
    for sid, n in sorted(overdue_by_skill.items()):
        add("overdue", sid, f"{n} revisão(ões) atrasada(s) há mais de {study.OVERDUE_GAP_DAYS} dias")
    assessed = repo.latest_self_assessment(conn)
    for sid, ratio in sorted(lrepo.latest_quiz_ratio(conn).items()):
        level = assessed.get(skills[sid].discipline_id)
        if study.self_assessment_gap(level, ratio):
            add("self_assessment", sid,
                f"Autoavaliação {level} na disciplina, mas o último questionário ficou em {round(ratio * 100)}%")
    disciplines = {d.id: d.name for d in repo.list_disciplines(conn)}
    for note in lrepo.list_gap_notes(conn):
        s = skills.get(note.skill_id) if note.skill_id else None
        gaps.append(GapView(
            "manual", note.text, note.skill_id, s.name if s else None,
            s.discipline_name if s else disciplines.get(note.discipline_id) if note.discipline_id else None,
            manual_uuid=note.uuid,
        ))
    return gaps


def _add_gap(conn: sqlite3.Connection, data: GapInput) -> bool:
    text = _clean(data.text, "descrição da dificuldade", max_len=500)
    try:
        uuid.UUID(data.request_id)
    except ValueError as exc:
        raise ProgressionError("Identificador de operação inválido.") from exc
    with transaction(conn):
        discipline_id = data.discipline_id
        if data.skill_id is not None:
            discipline_id = _skill_or_fail(conn, data.skill_id).discipline_id
        elif discipline_id is not None and repo.get_discipline(conn, discipline_id) is None:
            raise ProgressionError("Disciplina inexistente.")
        created = lrepo.insert_gap_note(
            conn, note_uuid=data.request_id, discipline_id=discipline_id, skill_id=data.skill_id, text=text, now=iso_now()
        )
        if created:
            audit.append_event(conn, event_type="gap.recorded", origin="user", payload={"gap": data.request_id})
    return created


def _close_gap(conn: sqlite3.Connection, note_uuid: str, reason: str) -> bool:
    why = _clean(reason, "motivo", max_len=200)
    with transaction(conn):
        note = lrepo.gap_note_by_uuid(conn, note_uuid)
        if note is None:
            raise ProgressionError("Lacuna não encontrada.")
        if note.closed_at is not None:
            return False
        lrepo.close_gap_note(conn, note.id, iso_now(), why)
        audit.append_event(conn, event_type="gap.closed", origin="user", payload={"gap": note_uuid, "reason": why})
    return True


# ---------------------------------------------------------------------------- detalhe da disciplina
def _discipline_detail(conn: sqlite3.Connection, discipline_id: int, today: date) -> DisciplineDetail:
    discipline = repo.get_discipline(conn, discipline_id)
    if discipline is None:
        raise ProgressionError("Disciplina inexistente.")
    skills = lrepo.list_skills(conn, discipline_id)
    all_views = _views(conn)
    views = tuple(all_views[s.id] for s in skills)
    contents = [c for c in lrepo.list_contents(conn) if c.discipline_id == discipline_id]
    names = {s.id: s.name for s in skills}
    attempts = tuple(
        (names[a.skill_id], a)
        for a in lrepo.list_attempts(conn, kind="quiz", limit=500)
        if a.skill_id in names
    )[:20]
    activities = tuple(a for a in repo.list_activities(conn, 500) if a.discipline_id == discipline_id)[:20]
    gaps = tuple(
        g for g in _gaps(conn, today)
        if (g.skill_id in names) or (g.skill_id is None and g.discipline_name == discipline.name)
    )
    objectives = sorted(
        (v for v in views if v.state in (SkillState.AVAILABLE, SkillState.IN_PROGRESS)),
        key=lambda v: (-int(v.state), v.skill.difficulty, v.skill.sort_order),
    )[:5]
    return DisciplineDetail(
        discipline=discipline,
        level=repo.active_curve(conn, "discipline").progress(repo.discipline_xp(conn, discipline_id)),
        self_assessment=repo.latest_self_assessment(conn).get(discipline_id),
        skills=views,
        contents_total=len(contents),
        contents_studied=sum(1 for c in contents if c.studied_at),
        attempts=attempts,
        activities=activities,
        gaps=gaps,
        next_objectives=tuple(objectives),
    )
