"""Fase 3 — habilidades, evidências, estudo, questionários, revisões, lacunas e Reavaliação."""

import sqlite3
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.content.skills_seed import SEED
from hunter_system.domain.skills import SkillState
from hunter_system.persistence import audit
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence import progression_repo as repo
from hunter_system.persistence.db import open_connection
from hunter_system.persistence.gateway import DatabaseGateway
from hunter_system.persistence.migrations.runner import migrate
from hunter_system.services.learning_service import (
    ContentInput,
    EvidenceInput,
    GapInput,
    LearningService,
    QuestionInput,
    QuizPlan,
    QuizSubmission,
    SkillInput,
    TrackInput,
)
from hunter_system.services.progression_service import AwakeningInput, ProgressionError, ProgressionService
from hunter_system.services.reevaluation_service import ChallengeAnswer, ExamSubmission, ReevaluationService

TODAY = date(2026, 12, 4)


class Clock:
    def __init__(self) -> None:
        self.today = TODAY

    def __call__(self) -> date:
        return self.today


@dataclass
class Env:
    progression: ProgressionService
    learning: LearningService
    reeval: ReevaluationService
    clock: Clock
    db: sqlite3.Connection

    def discipline(self, name: str) -> int:
        return next(d.id for d in self.progression.catalog().result().disciplines if d.name == name)

    def skill(self, discipline: str, name: str) -> int:
        tree = self.learning.skill_tree(self.discipline(discipline)).result()
        return next(v.skill.id for v in tree.skills if v.skill.name == name)

    def state(self, skill_id: int) -> SkillState:
        return self.learning.skill_detail(skill_id).result().view.state

    def awaken(self) -> None:
        self.progression.complete_awakening(AwakeningInput(
            request_id=str(uuid.uuid4()), name="Hunter", goals={"short": "Python"},
            interest_area_codes=("dev",), self_assessment={self.discipline("Python"): 4},
        )).result()

    def evidence(self, skill_id: int, kind: str = "exercise", text: str = "Fiz o exercício") -> object:
        return self.learning.register_evidence(
            EvidenceInput(str(uuid.uuid4()), skill_id, kind, text, self.clock.today)
        ).result()

    def answer(self, plan: QuizPlan, *, right: int | None = None) -> QuizSubmission:
        """Responde `right` perguntas certas (todas, se None) e o resto errado."""
        questions = lrepo.questions_by_ids(self.db, [q.id for q in plan.questions])
        answers = {}
        for i, q in enumerate(plan.questions):
            correct = questions[q.id].correct_index
            ok = right is None or i < right
            answers[q.id] = correct if ok else (correct + 1) % len(q.options)
        return QuizSubmission(plan.attempt_uuid, plan.kind, answers, plan.skill_id)


@pytest.fixture
def env(app_paths: AppPaths) -> Iterator[Env]:
    conn = open_connection(app_paths.db)
    migrate(conn)
    conn.close()
    gw = DatabaseGateway(app_paths.db)
    clock = Clock()
    db = open_connection(app_paths.db)
    yield Env(ProgressionService(gw, today=clock), LearningService(gw, today=clock, seed=1),
              ReevaluationService(gw, today=clock, seed=1), clock, db)
    db.close()
    gw.shutdown()


# ------------------------------------------------------------------ conteúdo inicial
def test_seed_has_five_trees_without_cycles(env: Env) -> None:
    tree_counts = dict((d.name, n) for d, n in env.learning.skill_disciplines().result().disciplines)
    assert tree_counts == {"Python": 10, "Linux": 11, "Redes de computadores": 10, "Git": 10, "SQL": 10}
    assert len(lrepo.list_questions(env.db)) == sum(len(s.questions) for v in SEED.values() for s in v)
    tracks = env.learning.tracks().result()
    assert len(tracks) == 5 and all(t.total >= 10 and t.studied == 0 for t in tracks)


def test_seed_questions_point_to_the_declared_answer(env: Env) -> None:
    by_prompt = {q.prompt: q for q in lrepo.list_questions(env.db)}
    for skills in SEED.values():
        for s in skills:
            for q in s.questions:
                row = by_prompt[q.prompt]
                assert row.options[row.correct_index] == q.correct


def test_initial_states_follow_prerequisites(env: Env) -> None:
    assert env.state(env.skill("Python", "Sintaxe e variáveis")) == SkillState.AVAILABLE
    assert env.state(env.skill("Python", "Strings e formatação")) == SkillState.LOCKED
    tree = env.learning.skill_tree(env.discipline("Linux")).result()
    assert tree.depths[env.skill("Linux", "Estrutura de diretórios")] == 0
    assert tree.depths[env.skill("Linux", "Terminal e navegação")] == 1
    assert len(tree.edges()) > 10


# ------------------------------------------------------------------ evidências e estados
def test_learning_requires_awakening(env: Env) -> None:
    with pytest.raises(ProgressionError, match="Despertar"):
        env.evidence(env.skill("Python", "Sintaxe e variáveis"))


def test_evidence_unlocks_skill_and_frees_dependents(env: Env) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    result = env.evidence(basics)
    changes = {c.skill_name: (c.before, c.after) for c in result.skill_changes}
    assert changes["Sintaxe e variáveis"] == (SkillState.AVAILABLE, SkillState.UNLOCKED)
    # Dependentes com um grupo cumprido deixam de estar bloqueados.
    assert changes["Strings e formatação"] == (SkillState.LOCKED, SkillState.AVAILABLE)
    assert result.attribute_changes == {"technical": 3}
    assert env.state(env.skill("Python", "Strings e formatação")) == SkillState.AVAILABLE


def test_locked_skill_refuses_evidence_and_quiz(env: Env) -> None:
    env.awaken()
    locked = env.skill("Python", "Strings e formatação")
    with pytest.raises(ProgressionError, match="bloqueada"):
        env.evidence(locked)
    with pytest.raises(ProgressionError, match="bloqueada"):
        env.learning.quiz_plan(locked).result()


def test_alternative_prerequisite_groups(env: Env) -> None:
    env.awaken()
    for name in ("Estrutura de diretórios", "Terminal e navegação", "Usuários e grupos",
                 "Gerenciamento de arquivos", "Permissões", "Processos"):
        env.evidence(env.skill("Linux", name))
    # Shell Script: (Permissões + Leitura de texto) OU (Permissões + Processos) — o 2º grupo foi cumprido.
    assert env.state(env.skill("Linux", "Shell Script")) == SkillState.AVAILABLE


def test_mastery_needs_level3_and_quiz(env: Env) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    env.evidence(basics, "lab", "Laboratório de variáveis")
    assert env.state(basics) == SkillState.UNLOCKED  # sem questionário ainda
    plan = env.learning.quiz_plan(basics).result()
    result = env.learning.submit_answers(env.answer(plan)).result()
    assert result.passed and result.first_pass
    assert env.state(basics) == SkillState.MASTERED
    assert result.learning.activity is not None and result.learning.activity.xp_awarded == 150
    assert result.learning.attribute_changes.get("problem_solving") == 3


def test_reversing_evidence_relocks_and_reverses_bonus(env: Env, app_paths: AppPaths) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    env.evidence(basics)
    ev = lrepo.list_evidence(env.db, basics)[0]
    result = env.learning.reverse_evidence(ev.uuid, "registrei errado").result()
    assert result.attribute_changes == {"technical": -3}
    assert env.state(basics) == SkillState.AVAILABLE
    assert env.learning.reverse_evidence(ev.uuid, "de novo").result().duplicate
    with pytest.raises(sqlite3.IntegrityError):
        env.db.execute("DELETE FROM evidence")


def test_evidence_is_idempotent_and_validated(env: Env) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    data = EvidenceInput(str(uuid.uuid4()), basics, "exercise", "x", TODAY)
    env.learning.register_evidence(data).result()
    assert env.learning.register_evidence(data).result().duplicate
    for bad in (
        EvidenceInput(str(uuid.uuid4()), basics, "quiz", "x", TODAY),
        EvidenceInput(str(uuid.uuid4()), basics, "exercise", "  ", TODAY),
        EvidenceInput(str(uuid.uuid4()), basics, "exercise", "x", TODAY + timedelta(days=1)),
        EvidenceInput(str(uuid.uuid4()), basics, "exercise", "x", TODAY, link="ftp://x"),
    ):
        with pytest.raises(ProgressionError):
            env.learning.register_evidence(bad).result()


# ------------------------------------------------------------------ questionários e XP
def test_quiz_xp_only_on_first_pass(env: Env) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    failed = env.learning.submit_answers(env.answer(env.learning.quiz_plan(basics).result(), right=1)).result()
    assert not failed.passed and failed.learning.activity is None
    assert env.state(basics) == SkillState.IN_PROGRESS
    first = env.learning.submit_answers(env.answer(env.learning.quiz_plan(basics).result())).result()
    second = env.learning.submit_answers(env.answer(env.learning.quiz_plan(basics).result())).result()
    assert first.learning.activity is not None and second.learning.activity is None
    assert repo.total_xp(env.db) == 150


def test_resubmitting_same_attempt_is_ignored(env: Env) -> None:
    env.awaken()
    plan = env.learning.quiz_plan(env.skill("Python", "Sintaxe e variáveis")).result()
    env.learning.submit_answers(env.answer(plan)).result()
    again = env.learning.submit_answers(env.answer(plan)).result()
    assert again.learning.duplicate
    assert len(lrepo.list_attempts(env.db)) == 1


def test_quiz_rejects_foreign_questions(env: Env) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    other = lrepo.list_questions(env.db, env.skill("Linux", "Estrutura de diretórios"))[0]
    with pytest.raises(ProgressionError, match="outra habilidade"):
        env.learning.submit_answers(QuizSubmission(str(uuid.uuid4()), "quiz", {other.id: 0}, basics)).result()


def test_xp_from_study_respects_daily_cap(env: Env) -> None:
    env.awaken()
    env.progression.set_daily_cap(100).result()
    basics = env.skill("Python", "Sintaxe e variáveis")
    result = env.learning.submit_answers(env.answer(env.learning.quiz_plan(basics).result())).result()
    assert result.learning.activity is not None
    assert result.learning.activity.xp_awarded == 100 and result.learning.activity.capped


def test_custom_question_and_skill(env: Env) -> None:
    env.awaken()
    python = env.discipline("Python")
    basics = env.skill("Python", "Sintaxe e variáveis")
    skill = env.learning.add_skill(SkillInput(python, "Async", "Avançado", 5, prerequisite_groups=((basics,),))).result()
    assert skill.is_custom and env.state(skill.id) == SkillState.LOCKED
    env.learning.add_question(QuestionInput(skill.id, "await serve para?", ("esperar corrotina", "importar"), 0)).result()
    with pytest.raises(ProgressionError):
        env.learning.add_question(QuestionInput(skill.id, "x", ("a", "A"), 0)).result()
    with pytest.raises(ProgressionError, match="mesma disciplina"):
        env.learning.add_skill(SkillInput(python, "Outra", "X", 1,
                                          prerequisite_groups=((env.skill("SQL", "SELECT e filtros"),),))).result()
    with pytest.raises(ProgressionError, match="Já existe"):
        env.learning.add_skill(SkillInput(python, "async", "X", 1)).result()


# ------------------------------------------------------------------ trilhas e conteúdos
def test_content_states_and_study_xp(env: Env) -> None:
    env.awaken()
    track = next(t for t in env.learning.tracks().result() if t.track.name == "Fundamentos de Python")
    contents = env.learning.track_contents(track.track.id).result()
    first = contents[0]
    assert first.state == "not_started" and first.content.skill_name == "Sintaxe e variáveis"
    env.learning.start_content(first.content.uuid).result()
    result = env.learning.mark_studied(first.content.uuid).result()
    assert result.activity is not None and result.activity.xp_awarded == 50
    assert env.learning.mark_studied(first.content.uuid).result().duplicate
    states = {v.content.uuid: v.state for v in env.learning.track_contents(track.track.id).result()}
    assert states[first.content.uuid] == "studied"
    assert env.state(first.content.skill_id) == SkillState.IN_PROGRESS

    env.learning.submit_answers(env.answer(env.learning.quiz_plan(first.content.skill_id).result())).result()
    states = {v.content.uuid: v.state for v in env.learning.track_contents(track.track.id).result()}
    assert states[first.content.uuid] == "assessed"


def test_custom_track_and_content(env: Env) -> None:
    python = env.discipline("Python")
    track = env.learning.add_track(TrackInput("Minha trilha", "", python)).result()
    content = env.learning.add_content(ContentInput(python, "Vídeo sobre listas", "video", track.id,
                                                    link="https://exemplo.com/v")).result()
    assert content.position == 0 and content.track_id == track.id
    with pytest.raises(ProgressionError, match="outra disciplina"):
        env.learning.add_content(ContentInput(python, "X", skill_id=env.skill("SQL", "SELECT e filtros"))).result()
    with pytest.raises(ProgressionError, match="Já existe"):
        env.learning.add_track(TrackInput("minha trilha")).result()


# ------------------------------------------------------------------ revisões (Leitner)
def test_review_schedule_and_xp(env: Env) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    env.learning.submit_answers(env.answer(env.learning.quiz_plan(basics).result())).result()
    summary = env.learning.review_summary().result()
    assert summary.cards == 3 and summary.due == 0 and summary.next_due == TODAY + timedelta(days=1)
    with pytest.raises(ProgressionError, match="Nenhuma revisão"):
        env.learning.review_plan().result()

    env.clock.today = TODAY + timedelta(days=1)
    plan = env.learning.review_plan().result()
    assert plan.kind == "review" and len(plan.questions) == 3
    result = env.learning.submit_answers(env.answer(plan, right=2)).result()
    assert result.learning.activity is None  # menos de 5 respostas: sem XP
    summary = env.learning.review_summary().result()
    assert summary.boxes[2] == 2 and summary.boxes[1] == 1


# ------------------------------------------------------------------ lacunas
def test_automatic_and_manual_gaps(env: Env) -> None:
    env.awaken()
    basics = env.skill("Python", "Sintaxe e variáveis")
    for _ in range(2):
        env.learning.submit_answers(env.answer(env.learning.quiz_plan(basics).result(), right=0)).result()
    kinds = {g.kind for g in env.learning.gaps().result()}
    assert {"wrong_answers", "self_assessment"} <= kinds  # autoavaliação 4 em Python, mas 0% no questionário

    note = str(uuid.uuid4())
    env.learning.add_gap(GapInput(note, "Confundo / e //", skill_id=basics)).result()
    assert any(g.manual_uuid == note for g in env.learning.gaps().result())
    assert env.learning.close_gap(note, "entendi").result()
    assert not env.learning.close_gap(note, "de novo").result()
    assert all(g.manual_uuid != note for g in env.learning.gaps().result())

    env.clock.today = TODAY + timedelta(days=20)
    assert any(g.kind == "overdue" for g in env.learning.gaps().result())


def test_discipline_detail(env: Env) -> None:
    env.awaken()
    python = env.discipline("Python")
    env.evidence(env.skill("Python", "Sintaxe e variáveis"))
    detail = env.learning.discipline_detail(python).result()
    assert detail.self_assessment == 4 and len(detail.skills) == 10
    assert detail.contents_total == 10 and detail.contents_studied == 0
    assert {v.skill.name for v in detail.next_objectives} >= {"Strings e formatação", "Condicionais e laços"}


# ------------------------------------------------------------------ Reavaliação
def _prepare_rank_d(env: Env) -> None:
    env.awaken()
    for name in ("Sintaxe e variáveis", "Strings e formatação", "Condicionais e laços",
                 "Listas, tuplas, dicionários e conjuntos", "Funções"):
        env.evidence(env.skill("Python", name))
    env.evidence(env.skill("Python", "Funções"), "lab", "Laboratório de funções")


def test_reevaluation_blocked_until_criteria_met(env: Env) -> None:
    env.awaken()
    status = env.reeval.status().result()
    assert status.target == "D" and not status.can_start
    assert any("0 de 5" in b for b in status.blockers)
    with pytest.raises(ProgressionError, match="não pode começar"):
        env.reeval.start().result()


def _exam_submission(env: Env, plan, *, right: int | None = None, challenges: bool = True) -> ExamSubmission:
    questions = lrepo.questions_by_ids(env.db, [q.id for q in plan.questions])
    answers = {}
    for i, q in enumerate(plan.questions):
        correct = questions[q.id].correct_index
        answers[q.id] = correct if right is None or i < right else (correct + 1) % len(q.options)
    done = {c.skill_id: ChallengeAnswer("Resolvi o desafio e documentei.") for c in plan.challenges} if challenges else {}
    return ExamSubmission(plan.reevaluation_uuid, answers, done)


def test_reevaluation_pass_grants_rank_d(env: Env) -> None:
    _prepare_rank_d(env)
    status = env.reeval.status().result()
    assert status.can_start, status.blockers
    plan = env.reeval.start().result()
    assert plan.target_rank == "D" and len(plan.questions) == 10 and len(plan.challenges) == 2
    assert plan.disciplines == ("Python",)
    result = env.reeval.submit(_exam_submission(env, plan)).result()
    assert result.passed and result.rank_granted == "D" and result.outcome.theory_ok
    assert repo.current_rank(env.db) == "D"
    assert env.reeval.submit(_exam_submission(env, plan)).result().duplicate
    events = [e.event_type for e in audit.recent_events(env.db, 50)]
    assert "reevaluation.finished" in events and "rank.achieved" in events
    assert env.reeval.status().result().target == "C"


def test_failed_reevaluation_keeps_everything_and_requires_preparation(env: Env) -> None:
    _prepare_rank_d(env)
    xp_before = repo.total_xp(env.db)
    plan = env.reeval.start().result()
    result = env.reeval.submit(_exam_submission(env, plan, right=3)).result()
    assert not result.passed and result.rank_granted is None and result.gaps
    assert repo.current_rank(env.db) == "E" and repo.total_xp(env.db) == xp_before
    status = env.reeval.status().result()
    assert not status.can_start and set(status.pending_preparation) == set(result.gaps)

    names = {v.skill.name: v.skill.id for v in env.learning.skill_tree(env.discipline("Python")).result().skills}
    for skill_name in result.gaps:
        env.learning.submit_answers(env.answer(env.learning.quiz_plan(names[skill_name]).result())).result()
    assert env.reeval.status().result().can_start


def test_reevaluation_fails_without_challenges(env: Env) -> None:
    _prepare_rank_d(env)
    plan = env.reeval.start().result()
    result = env.reeval.submit(_exam_submission(env, plan, challenges=False)).result()
    assert result.outcome.theory_ok and not result.outcome.challenges_ok and not result.passed
    assert result.gaps == ()
    assert env.reeval.status().result().can_start  # sem lacunas teóricas, não há preparação pendente


def test_exam_requires_all_answers(env: Env) -> None:
    _prepare_rank_d(env)
    plan = env.reeval.start().result()
    sub = _exam_submission(env, plan)
    partial = ExamSubmission(sub.reevaluation_uuid, dict(list(sub.answers.items())[:-1]), sub.challenges)
    with pytest.raises(ProgressionError, match="todas"):
        env.reeval.submit(partial).result()


def test_migration_0003_upgrades_existing_v2_database(tmp_path) -> None:
    """Banco com dados da Fase 2 (v2) recebe a 0003 sem perder nada, com backup antes."""
    from hunter_system.persistence.migrations import MIGRATIONS

    conn = open_connection(tmp_path / "v2.db")
    try:
        migrate(conn, migrations=MIGRATIONS[:2])
        conn.execute(
            "INSERT INTO character (id, name, created_at, awakened_at) "
            "VALUES (1, 'Kael', '2026-01-01T00:00:00', '2026-01-01T00:00:00')"
        )
        disciplines = conn.execute("SELECT COUNT(*) FROM discipline").fetchone()[0]
        backups: list[tuple[int, int]] = []
        report = migrate(conn, migrations=MIGRATIONS[:3], backup_fn=lambda current, target: backups.append((current, target)))
        assert report.applied == (3,)
        assert backups == [(2, 3)]
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 3
        assert conn.execute("SELECT name FROM character").fetchone()[0] == "Kael"
        assert conn.execute("SELECT COUNT(*) FROM discipline").fetchone()[0] == disciplines
        assert conn.execute("SELECT COUNT(*) FROM skill").fetchone()[0] == sum(len(v) for v in SEED.values())
    finally:
        conn.close()
