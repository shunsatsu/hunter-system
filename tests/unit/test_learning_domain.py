from datetime import date, timedelta

import pytest

from hunter_system.domain import exam, study
from hunter_system.domain import skills as rules
from hunter_system.domain.skills import SkillFacts, SkillState

D0 = date(2026, 1, 1)


# ------------------------------------------------------------------ estados (L2, L4)
def test_own_state_ladder() -> None:
    assert rules.own_state(SkillFacts()) == SkillState.AVAILABLE
    assert rules.own_state(SkillFacts(has_study=True)) == SkillState.IN_PROGRESS
    assert rules.own_state(SkillFacts(quiz_passed=True, max_evidence_level=1)) == SkillState.IN_PROGRESS
    assert rules.own_state(SkillFacts(max_evidence_level=2)) == SkillState.UNLOCKED
    assert rules.own_state(SkillFacts(max_evidence_level=3)) == SkillState.UNLOCKED  # falta questionário
    assert rules.own_state(SkillFacts(max_evidence_level=3, quiz_passed=True)) == SkillState.MASTERED


def test_any_full_group_satisfies_prerequisites() -> None:
    assert rules.prerequisites_met([], set())
    assert rules.prerequisites_met([[1, 2], [3]], {3})
    assert not rules.prerequisites_met([[1, 2], [3]], {1})


def test_compute_states_propagates_locks() -> None:
    prereqs = {1: [], 2: [[1]], 3: [[2]]}
    facts = {2: SkillFacts(max_evidence_level=3, quiz_passed=True)}
    states = rules.compute_states(prereqs, facts)
    # 2 tem evidência, mas 1 não foi desbloqueada: 2 fica bloqueada, e 3 também.
    assert states == {1: SkillState.AVAILABLE, 2: SkillState.LOCKED, 3: SkillState.LOCKED}
    facts[1] = SkillFacts(max_evidence_level=2)
    states = rules.compute_states(prereqs, facts)
    assert states == {1: SkillState.UNLOCKED, 2: SkillState.MASTERED, 3: SkillState.AVAILABLE}


def test_cycles_are_detected() -> None:
    with pytest.raises(ValueError):
        rules.topological_order({1: [2], 2: [1]})
    assert rules.would_create_cycle({1: [], 2: [1]}, 1, [2])
    assert not rules.would_create_cycle({1: [], 2: [1]}, 3, [2])


def test_depths() -> None:
    assert rules.depths({1: [], 2: [1], 3: [1, 2], 4: []}) == {1: 0, 2: 1, 3: 2, 4: 0}


# ------------------------------------------------------------------ Leitner (L6)
def test_leitner_boxes_and_due_dates() -> None:
    assert study.card_state([]) is None
    card = study.card_state([(D0, True)])
    assert card is not None and card.box == 1 and card.due == D0 + timedelta(days=1)
    card = study.card_state([(D0, True), (D0 + timedelta(days=1), True), (D0 + timedelta(days=4), True)])
    assert card is not None and card.box == 3 and card.due == D0 + timedelta(days=4 + 7)
    card = study.card_state([(D0, True), (D0, True), (D0, False)])
    assert card is not None and card.box == 1
    many = study.card_state([(D0, True)] * 10)
    assert many is not None and many.box == 5 and many.due == D0 + timedelta(days=30)


def test_due_and_overdue() -> None:
    card = study.card_state([(D0, True)])
    assert card is not None
    assert not study.is_due(card, D0) and study.is_due(card, D0 + timedelta(days=1))
    assert not study.overdue_gap(card, D0 + timedelta(days=8))
    assert study.overdue_gap(card, D0 + timedelta(days=9))


# ------------------------------------------------------------------ conteúdo e lacunas (L7)
def test_content_state_ladder() -> None:
    kw = {"started": False, "studied": False, "reviewed_after_study": False, "skill_quiz_passed": False}
    assert study.content_state(**kw) == "not_started"
    assert study.content_state(**{**kw, "started": True}) == "started"
    assert study.content_state(**{**kw, "studied": True}) == "studied"
    assert study.content_state(**{**kw, "studied": True, "reviewed_after_study": True}) == "reviewed"
    assert study.content_state(**{**kw, "studied": True, "skill_quiz_passed": True}) == "assessed"
    assert study.content_state(**{**kw, "skill_quiz_passed": True}) == "not_started"  # sem estudo, não é "avaliado"


def test_quiz_pass_threshold() -> None:
    assert study.quiz_passed(7, 10) and not study.quiz_passed(6, 10)
    assert study.quiz_passed(4, 5) and not study.quiz_passed(3, 5)
    assert not study.quiz_passed(0, 0)


def test_gap_rules() -> None:
    assert study.wrong_answer_gap([False, False])
    assert study.wrong_answer_gap([True, False, True, False])  # últimas 3: F, T, F
    assert not study.wrong_answer_gap([False, False, True, True, True])
    assert study.self_assessment_gap(3, 0.5)
    assert not study.self_assessment_gap(2, 0.0)
    assert not study.self_assessment_gap(4, 0.6)
    assert not study.self_assessment_gap(None, 0.1)


# ------------------------------------------------------------------ exame (L9)
def test_exam_outcome() -> None:
    assert exam.ExamOutcome(7, 10, 2, 2).passed
    assert not exam.ExamOutcome(6, 10, 2, 2).passed
    assert not exam.ExamOutcome(10, 10, 1, 2).passed
    assert exam.ExamOutcome(5, 5, 0, 0).passed


def test_exam_question_selection_is_balanced_and_deterministic() -> None:
    pool = {1: [10, 11, 12], 2: [20, 21, 22], 3: [30]}
    chosen = exam.select_questions(pool, seed=42, size=6)
    assert chosen == exam.select_questions(pool, seed=42, size=6)
    assert len(chosen) == 6 and len(set(chosen)) == 6
    assert {q // 10 for q in chosen[:3]} == {1, 2, 3}  # 1ª rodada: uma de cada habilidade
    assert len(exam.select_questions(pool, seed=1, size=50)) == 7


def test_exam_challenges_and_preparation() -> None:
    assert exam.select_challenges([(1, 2), (2, 4), (3, 4), (4, 1)]) == [2, 3]
    assert exam.preparation_met([1, 2], [1, 2, 3])
    assert not exam.preparation_met([1, 2], [1])
