"""Fase 3 na interface: habilidades, questionários, trilhas, revisões, lacunas e Reavaliação.

Os diálogos modais são substituídos pelos ganchos `_ask_*`/`_show_*` da janela; os
diálogos em si são testados isolados no fim do arquivo.
"""

from __future__ import annotations

import uuid
from datetime import date

import pytest

from hunter_system.bootstrap.paths import AppPaths
from hunter_system.domain.skills import SkillState
from hunter_system.persistence import learning_repo as lrepo
from hunter_system.persistence.db import open_connection
from hunter_system.services.learning_service import EvidenceInput, GapInput, QuizPlan
from hunter_system.services.progression_service import AwakeningInput
from hunter_system.services.reevaluation_service import ChallengeAnswer, ExamPlan, ExamSubmission
from hunter_system.ui.dialogs.exam_dialog import ExamDialog
from hunter_system.ui.dialogs.learning_dialogs import EvidenceDialog, QuestionDialog, SkillDialog
from hunter_system.ui.dialogs.quiz_dialog import QuizDialog
from hunter_system.ui.main_window import MainWindow

pytestmark = pytest.mark.ui


class Feedback:
    def __init__(self) -> None:
        self.items: list[tuple[str, list[str]]] = []

    def __call__(self, title: str, summary: list[str], feedback) -> None:  # noqa: ANN001
        self.items.append((title, summary))


@pytest.fixture
def awakened(window: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
    def answer(catalog, name):  # noqa: ANN001, ANN202
        python = next(d.id for d in catalog.disciplines if d.name == "Python")
        return AwakeningInput(
            request_id=str(uuid.uuid4()), name="Kael", goals={"short": "Python"}, interest_area_codes=("dev",),
            self_assessment={python: 2}, weekly_hours=8, weekly_days=4,
        )

    monkeypatch.setattr(window, "_ask_awakening", answer)
    with qtbot.waitSignal(window.awakening_finished, timeout=10_000):
        window.start_awakening()
    qtbot.waitUntil(lambda: window._overview is not None and window._overview.awakened, timeout=5000)
    return window


@pytest.fixture
def feedback(window: MainWindow, monkeypatch: pytest.MonkeyPatch) -> Feedback:
    fb = Feedback()
    monkeypatch.setattr(window, "_show_feedback", fb)
    return fb


def _skill(window: MainWindow, discipline: str, name: str):  # noqa: ANN202
    return next(s for s in window.services.learning.skills().result() if s.discipline_name == discipline and s.name == name)


def _select_discipline(window: MainWindow, qtbot, name: str) -> None:
    page = window.skills_page
    qtbot.waitUntil(lambda: page.discipline.count() >= 5, timeout=5000)
    index = next(i for i in range(page.discipline.count()) if page.discipline.itemText(i).startswith(name))
    page.discipline.setCurrentIndex(index)


def _correct_answers(paths: AppPaths, questions) -> dict[int, int]:  # noqa: ANN001
    conn = open_connection(paths.db)
    try:
        rows = lrepo.questions_by_ids(conn, [q.id for q in questions])
    finally:
        conn.close()
    return {q.id: rows[q.id].correct_index for q in questions}


def _evidence(window: MainWindow, skill_id: int, kind: str = "exercise") -> None:
    window.services.learning.register_evidence(
        EvidenceInput(str(uuid.uuid4()), skill_id, kind, f"Evidência de teste ({kind})", date.today())
    ).result()


# ------------------------------------------------------------------ habilidades
def test_skill_tree_and_detail(awakened: MainWindow, qtbot) -> None:
    window = awakened
    _select_discipline(window, qtbot, "Python")
    page = window.skills_page
    qtbot.waitUntil(lambda: len(page.tree.nodes) == 10, timeout=5000)
    syntax = _skill(window, "Python", "Sintaxe e variáveis")
    page.tree.skill_clicked.emit(syntax.id)
    qtbot.waitUntil(lambda: page.current_skill() == syntax.id, timeout=5000)
    assert "Disponível" in page.state.text()
    assert page.evidence_btn.isEnabled() and page.quiz_btn.isEnabled()

    strings = _skill(window, "Python", "Strings e formatação")
    page.tree.skill_clicked.emit(strings.id)
    qtbot.waitUntil(lambda: page.current_skill() == strings.id, timeout=5000)
    assert "Bloqueada" in page.state.text()
    assert not page.evidence_btn.isEnabled()


def test_register_evidence_unlocks_skill(awakened: MainWindow, qtbot, monkeypatch, messages) -> None:
    window = awakened
    _select_discipline(window, qtbot, "Python")
    page = window.skills_page
    syntax = _skill(window, "Python", "Sintaxe e variáveis")
    page.tree.skill_clicked.emit(syntax.id)
    qtbot.waitUntil(lambda: page.current_skill() == syntax.id, timeout=5000)
    monkeypatch.setattr(
        window, "_ask_evidence",
        lambda skill, today: EvidenceInput(str(uuid.uuid4()), skill.id, "exercise", "Script de variáveis", today),
    )
    with qtbot.waitSignal(window.evidence_finished, timeout=10_000) as blocker:
        page.evidence_btn.click()
    assert blocker.args == [True]
    title, lines = messages.last
    assert "Habilidade desbloqueada: Sintaxe e variáveis" in lines
    assert "Nova habilidade disponível: Strings e formatação" in lines
    qtbot.waitUntil(lambda: page.evidences.rowCount() == 1, timeout=5000)
    qtbot.waitUntil(lambda: page.tree.nodes[syntax.id].state == SkillState.UNLOCKED, timeout=5000)


def test_quiz_flow_grants_feedback(awakened: MainWindow, qtbot, monkeypatch, feedback, app_paths) -> None:
    window = awakened
    syntax = _skill(window, "Python", "Sintaxe e variáveis")

    def answer(plan: QuizPlan) -> dict[int, int]:
        assert plan.kind == "quiz" and len(plan.questions) == 3  # 3 perguntas por habilidade no conteúdo inicial
        return _correct_answers(app_paths, plan.questions)

    monkeypatch.setattr(window, "_ask_quiz", answer)
    with qtbot.waitSignal(window.quiz_finished, timeout=10_000) as blocker:
        window.learning.start_quiz(syntax.id)
    assert blocker.args == [True]
    title, summary = feedback.items[-1]
    assert title == "Questionário aprovado"
    assert summary[0] == "Acertos: 3/3 (100%)"
    assert any("+150 XP" in line for line in summary)


def test_quiz_cancel_changes_nothing(awakened: MainWindow, qtbot, monkeypatch, feedback) -> None:
    window = awakened
    syntax = _skill(window, "Python", "Sintaxe e variáveis")
    monkeypatch.setattr(window, "_ask_quiz", lambda plan: None)
    with qtbot.waitSignal(window.quiz_finished, timeout=10_000) as blocker:
        window.learning.start_quiz(syntax.id)
    assert blocker.args == [False]
    assert feedback.items == []


def test_learning_requires_awakening(window: MainWindow, monkeypatch) -> None:
    infos: list[str] = []
    monkeypatch.setattr(window, "_show_info", infos.append)
    window.learning.start_review()
    assert infos and "Despertar" in infos[0]


# ------------------------------------------------------------------ trilhas
def test_track_content_start_and_study(awakened: MainWindow, qtbot, monkeypatch, messages) -> None:
    window = awakened
    page = window.tracks_page
    qtbot.waitUntil(lambda: page.tracks.count() == 5 and page.contents.rowCount() > 0, timeout=5000)
    page.contents.selectRow(0)
    title = page.selected_content().title
    assert page.start_btn.isEnabled()
    with qtbot.waitSignal(window.content_finished, timeout=10_000):
        page.start_btn.click()
    qtbot.waitUntil(lambda: page.contents.item(0, 4).text() == "Em andamento", timeout=5000)

    monkeypatch.setattr(window, "_confirm", lambda title, text: True)
    page.contents.selectRow(0)
    with qtbot.waitSignal(window.content_finished, timeout=10_000) as blocker:
        page.studied_btn.click()
    assert blocker.args == [True]
    _, lines = messages.last
    assert f"Conteúdo concluído: {title}" in lines
    assert any("+50 XP" in line for line in lines)
    qtbot.waitUntil(lambda: page.contents.item(0, 4).text() == "Estudado", timeout=5000)


# ------------------------------------------------------------------ revisões e lacunas
def test_manual_gap_add_and_close(awakened: MainWindow, qtbot, monkeypatch) -> None:
    window = awakened
    page = window.reviews_page
    monkeypatch.setattr(
        window, "_ask_gap", lambda disciplines, skills: GapInput(str(uuid.uuid4()), "Não entendo TCP vs UDP")
    )
    with qtbot.waitSignal(window.gap_finished, timeout=10_000):
        page.new_gap_btn.click()
    qtbot.waitUntil(lambda: page.gaps.rowCount() == 1, timeout=5000)
    assert page.gaps.item(0, 0).text() == "Registrada por você"

    monkeypatch.setattr(window, "_ask_text", lambda title, prompt: "Estudei o capítulo de transporte")
    page.gaps.selectRow(0)
    assert page.close_gap_btn.isEnabled()
    with qtbot.waitSignal(window.gap_finished, timeout=10_000):
        page.close_gap_btn.click()
    qtbot.waitUntil(lambda: page.gaps.rowCount() == 0, timeout=5000)


def test_review_after_quiz(awakened: MainWindow, qtbot, monkeypatch, feedback, app_paths) -> None:
    window = awakened
    syntax = _skill(window, "Python", "Sintaxe e variáveis")
    monkeypatch.setattr(window, "_ask_quiz", lambda plan: _correct_answers(app_paths, plan.questions))
    with qtbot.waitSignal(window.quiz_finished, timeout=10_000):
        window.learning.start_quiz(syntax.id)
    qtbot.waitUntil(lambda: window.reviews_page.cards.text() == "Perguntas já respondidas: 3", timeout=5000)
    assert window.reviews_page.due.text() == "Para revisar hoje: 0"


# ------------------------------------------------------------------ Reavaliação
def test_reevaluation_exam_grants_rank_d(awakened: MainWindow, qtbot, monkeypatch, feedback, app_paths) -> None:
    window = awakened
    for name in ("Sintaxe e variáveis", "Strings e formatação", "Condicionais e laços",
                 "Listas, tuplas, dicionários e conjuntos", "Funções"):
        _evidence(window, _skill(window, "Python", name).id)
    _evidence(window, _skill(window, "Python", "Funções").id, "lab")
    window.refresh()
    page = window.reevaluation_page
    qtbot.waitUntil(lambda: page.start_btn.isEnabled(), timeout=5000)

    def take(plan: ExamPlan) -> ExamSubmission:
        assert plan.target_rank == "D" and plan.challenges
        done = {c.skill_id: ChallengeAnswer("Resolvi e documentei o desafio.") for c in plan.challenges}
        return ExamSubmission(plan.reevaluation_uuid, _correct_answers(app_paths, plan.questions), done)

    monkeypatch.setattr(window, "_confirm", lambda title, text: True)
    monkeypatch.setattr(window, "_ask_exam", take)
    with qtbot.waitSignal(window.exam_finished, timeout=10_000) as blocker:
        page.start_btn.click()
    assert blocker.args == [True]
    title, summary = feedback.items[-1]
    assert title == "Aprovado — rank D"
    assert "RANK OBTIDO: D" in summary
    qtbot.waitUntil(lambda: page.history.rowCount() == 1, timeout=5000)
    assert page.history.item(0, 4).text() == "Aprovado"
    qtbot.waitUntil(lambda: window.character_page.rank.text() == "RANK D", timeout=5000)


def test_discipline_detail(awakened: MainWindow, qtbot, monkeypatch) -> None:
    window = awakened
    shown = []
    monkeypatch.setattr(window, "_show_discipline_detail", shown.append)
    python = next(d for d in window.services.progression.catalog().result().disciplines if d.name == "Python")
    with qtbot.waitSignal(window.detail_shown, timeout=10_000):
        window.progression.show_discipline_detail(python.id)
    assert shown[0].discipline.name == "Python"


# ------------------------------------------------------------------ diálogos isolados
def test_evidence_dialog_validates(qtbot, awakened: MainWindow) -> None:
    skill = _skill(awakened, "Python", "Funções")
    dialog = EvidenceDialog(skill, date(2026, 12, 4))
    qtbot.addWidget(dialog)
    assert dialog.validate() == "Descreva o que foi feito."
    dialog.description.setPlainText("Escrevi funções puras com testes")
    dialog.kind.setCurrentIndex(dialog.kind.findData("lab"))
    data = dialog.result_input()
    assert dialog.validate() is None
    assert (data.skill_id, data.kind, data.occurred_on) == (skill.id, "lab", date(2026, 12, 4))


def test_question_dialog_requires_correct_option(qtbot, awakened: MainWindow) -> None:
    dialog = QuestionDialog(_skill(awakened, "Python", "Funções"))
    qtbot.addWidget(dialog)
    assert dialog.validate() == "Informe o enunciado."


def test_skill_dialog_lists_same_discipline_prereqs(qtbot, awakened: MainWindow) -> None:
    catalog = awakened.services.progression.catalog().result()
    skills = awakened.services.learning.skills().result()
    python = next(d for d in catalog.disciplines if d.name == "Python")
    dialog = SkillDialog(list(catalog.disciplines), skills, python.id)
    qtbot.addWidget(dialog)
    assert dialog.prereqs.count() == sum(1 for s in skills if s.discipline_id == python.id)
    assert dialog.validate() == "Informe o nome da habilidade."


def test_quiz_dialog_requires_choice(qtbot, awakened: MainWindow) -> None:
    syntax = _skill(awakened, "Python", "Sintaxe e variáveis")
    plan = awakened.services.learning.quiz_plan(syntax.id).result()
    dialog = QuizDialog(plan.title, plan.questions)
    qtbot.addWidget(dialog)
    dialog.go_next()
    assert dialog.error.text() == "Escolha uma opção para continuar."
    dialog.steps.answer_all({q.id: 0 for q in plan.questions})
    for _ in plan.questions:
        dialog.go_next()
    assert dialog.result() == QuizDialog.DialogCode.Accepted
    assert set(dialog.answers()) == {q.id for q in plan.questions}


def test_exam_dialog_warns_once_about_empty_challenges(qtbot) -> None:
    from hunter_system.services.learning_service import PlannedQuestion
    from hunter_system.services.reevaluation_service import Challenge

    plan = ExamPlan(
        "r-1", "D", ("Python",),
        (PlannedQuestion(1, 7, "Pergunta?", ("a", "b")),),
        (Challenge(7, "Funções", "Python", "Escreva uma função"),),
    )
    dialog = ExamDialog(plan)
    qtbot.addWidget(dialog)
    dialog.go_next()  # instruções → teoria
    dialog.theory.answer_all({1: 1})
    dialog.go_next()  # teoria → prática
    dialog.go_next()  # avisa sobre o desafio vazio
    assert "1 desafio" in dialog.error.text()
    assert dialog.result() != ExamDialog.DialogCode.Accepted
    dialog.go_next()  # segunda vez: envia
    assert dialog.result() == ExamDialog.DialogCode.Accepted
    sub = dialog.submission()
    assert sub.answers == {1: 1} and sub.challenges[7].description == ""


def test_study_dialog_from_skill(awakened: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(awakened, "_show_study", lambda title, html: shown.append((title, html)))
    _select_discipline(awakened, qtbot, "Python")
    skill = next(s for s in awakened.services.learning.skills().result() if s.code.startswith("python."))
    page = awakened.skills_page
    awakened.learning.load_detail(skill.id)
    qtbot.waitUntil(lambda: page.current_skill() == skill.id, timeout=5000)
    assert page.study_btn.isEnabled()
    page.study_btn.click()
    qtbot.waitUntil(lambda: bool(shown), timeout=5000)
    title, html = shown[0]
    assert title == skill.name
    assert 'href="https://' in html


def test_study_dialog_opens_only_web_links(qtbot) -> None:
    from PySide6.QtCore import QUrl

    from hunter_system.ui.dialogs.study_dialog import StudyDialog

    opened: list[str] = []
    d = StudyDialog("X", '<a href="https://learn.microsoft.com/">ok</a>', opened.append)
    qtbot.addWidget(d)
    d.browser.anchorClicked.emit(QUrl("https://learn.microsoft.com/"))
    d.browser.anchorClicked.emit(QUrl("file:///C:/Windows/system32/calc.exe"))
    assert opened == ["https://learn.microsoft.com/"]


def test_disciplines_page_study_button(awakened: MainWindow, qtbot, monkeypatch: pytest.MonkeyPatch) -> None:
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(awakened, "_show_study", lambda title, html: shown.append((title, html)))
    page = awakened.disciplines_page
    qtbot.waitUntil(lambda: page.table.rowCount() >= 81, timeout=5000)
    assert not page.study_btn.isEnabled()
    row = next(r for r in range(page.table.rowCount()) if page.table.item(r, 1).text() == "Windows Server")
    page.table.selectRow(row)
    page.study_btn.click()
    title, html = shown[-1]
    assert title == "Windows Server" and "Ordem sugerida de estudo" in html and 'href="https://' in html


def test_discipline_detail_dialog_study(awakened: MainWindow, qtbot) -> None:
    from hunter_system.ui.dialogs.discipline_detail_dialog import DisciplineDetailDialog

    linux = next(d for d in awakened.services.progression.catalog().result().disciplines if d.code == "linux")
    detail = awakened.services.learning.discipline_detail(linux.id).result()
    shown: list[tuple[str, str]] = []
    dialog = DisciplineDetailDialog(detail, on_study=lambda title, html: shown.append((title, html)))
    qtbot.addWidget(dialog)
    dialog.study_btn.click()
    assert shown[-1][0] == "Linux" and detail.skills[0].skill.name in shown[-1][1]
    assert not dialog.study_skill_btn.isEnabled()
    dialog.skills.selectRow(0)
    assert dialog.study_skill_btn.isEnabled()
    dialog.study_skill_btn.click()
    assert shown[-1][0] == detail.skills[0].skill.name and "Teste rápido" in shown[-1][1]
