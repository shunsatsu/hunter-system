"""Fase 4 na interface: missões, Dungeons, projetos, cursos, coleção, eventos e configurações.

Os diálogos modais são substituídos pelos ganchos `_ask_*` da janela; os formulários
em si são testados isolados no fim do arquivo.
"""

from __future__ import annotations

import uuid
from datetime import date
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from hunter_system.persistence.learning_repo import SkillRow
from hunter_system.services.practice_service import (
    CompletionInput,
    CourseInput,
    MissionDetail,
    MissionInput,
    PracticeSettings,
    ProjectInput,
)
from hunter_system.services.progression_service import AwakeningInput
from hunter_system.ui.dialogs.practice_dialogs import CompletionDialog, CourseDialog, MissionDialog, ProjectDialog
from hunter_system.ui.main_window import MainWindow

pytestmark = pytest.mark.ui

REPORT = "Escrevi os scripts, testei cada etapa e documentei o resultado."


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
    with qtbot.waitSignal(window.refreshed, timeout=10_000):
        window.refresh()
    return window


def _select(window: MainWindow, qtbot, page, predicate) -> None:  # noqa: ANN001
    qtbot.waitUntil(lambda: any(predicate(v) for v in page._views), timeout=5000)
    row = next(i for i, v in enumerate(page._views) if predicate(v))
    page.list.setCurrentRow(row)
    qtbot.waitUntil(lambda: page._detail is not None and predicate(page._detail.view), timeout=5000)


def _act(window: MainWindow, qtbot, action) -> list:  # noqa: ANN001
    with qtbot.waitSignal(window.practice_finished, timeout=10_000) as blocker:
        action()
    return blocker.args


def test_missions_page_lists_daily_and_main(awakened: MainWindow, qtbot) -> None:
    page = awakened.missions_page
    qtbot.waitUntil(lambda: len(page._views) > 0, timeout=5000)
    kinds = {v.template.kind for v in page._views}
    assert {"daily", "main", "side"} <= kinds
    dailies = [v for v in page._views if v.template.kind == "daily"]
    assert len(dailies) == 3 and all(v.state == "accepted" for v in dailies)
    assert (not page.new_btn.isHidden())
    dungeons = awakened.dungeons_page
    qtbot.waitUntil(lambda: len(dungeons._views) > 0, timeout=5000)
    assert {v.template.kind for v in dungeons._views} == {"dungeon", "boss"}
    assert all(v.state == "locked" for v in dungeons._views)
    assert not (not dungeons.new_btn.isHidden())


def test_accept_steps_and_complete_main_mission(awakened: MainWindow, qtbot, monkeypatch, messages) -> None:
    page = awakened.missions_page
    awakened.show_page("missions")
    is_target = lambda v: v.template.code == "main.python_fundamentals"  # noqa: E731
    _select(awakened, qtbot, page, is_target)
    assert (not page.accept_btn.isHidden()) and not (not page.complete_btn.isHidden())
    assert _act(awakened, qtbot, page.accept_btn.click) == [True]
    qtbot.waitUntil(lambda: page._detail is not None and page._detail.view.state == "accepted", timeout=5000)
    assert (not page.complete_btn.isHidden()) and (not page.cancel_btn.isHidden())

    # Primeira etapa pela própria lista; as demais pelo controlador.
    item = page.steps.item(0)
    assert _act(awakened, qtbot, lambda: item.setCheckState(Qt.CheckState.Checked)) == [True]
    mission_uuid = page._detail.view.mission.uuid
    for i in range(1, len(page._detail.view.template.steps)):
        assert _act(awakened, qtbot, lambda i=i: awakened.practice.mark_step(mission_uuid, i)) == [True]
    qtbot.waitUntil(lambda: page._detail.view.state == "in_progress", timeout=5000)

    asked: list[MissionDetail] = []

    def complete(detail: MissionDetail) -> CompletionInput:
        asked.append(detail)
        return CompletionInput(detail.view.mission.uuid, report=REPORT, link="https://example.com/repo")

    monkeypatch.setattr(awakened, "_ask_completion", complete)
    assert _act(awakened, qtbot, page.complete_btn.click) == [True]
    assert asked and asked[0].view.template.code == "main.python_fundamentals"
    title, lines = messages.items[-1]
    assert any("XP" in line for line in lines)
    assert any("Fundamentos de Python" in line for line in lines)
    qtbot.waitUntil(lambda: page._detail is not None and page._detail.view.state == "completed", timeout=5000)
    assert (not page.archive_btn.isHidden()) and not (not page.complete_btn.isHidden())
    assert _act(awakened, qtbot, page.archive_btn.click) == [True]


def test_cancel_asks_reason(awakened: MainWindow, qtbot, monkeypatch) -> None:
    page = awakened.missions_page
    _select(awakened, qtbot, page, lambda v: v.template.code == "side.new_tech")
    _act(awakened, qtbot, page.accept_btn.click)
    qtbot.waitUntil(lambda: page._detail.view.state == "accepted", timeout=5000)
    monkeypatch.setattr(awakened, "_ask_text", lambda title, prompt: None)
    assert _act(awakened, qtbot, page.cancel_btn.click) == [False]
    monkeypatch.setattr(awakened, "_ask_text", lambda title, prompt: "Sem tempo nesta semana")
    assert _act(awakened, qtbot, page.cancel_btn.click) == [True]
    qtbot.waitUntil(lambda: page._detail is not None and page._detail.view.state == "cancelled", timeout=5000)


def test_custom_mission(awakened: MainWindow, qtbot, monkeypatch) -> None:
    def ask(disciplines):  # noqa: ANN001, ANN202
        return MissionInput(str(uuid.uuid4()), "side", "Ler a documentação do pathlib", "Estudo dirigido",
                            ("Ler", "Testar exemplos"), disciplines[0].id, 2)

    monkeypatch.setattr(awakened, "_ask_mission", ask)
    assert _act(awakened, qtbot, awakened.missions_page.new_btn.click) == [True]
    page = awakened.missions_page
    qtbot.waitUntil(lambda: any(v.template.title == "Ler a documentação do pathlib" for v in page._views), timeout=5000)


def test_project_lifecycle(awakened: MainWindow, qtbot, monkeypatch, messages, tmp_path: Path) -> None:
    def ask(skills: list[SkillRow], existing):  # noqa: ANN001, ANN202
        assert existing is None
        python = [s.id for s in skills if s.code == "python.basics"]
        return ProjectInput(name="Organizador de arquivos", description="Script que organiza downloads",
                            repository="https://example.com/org", skill_ids=tuple(python),
                            steps=("Ler a pasta", "Mover por tipo"))

    monkeypatch.setattr(awakened, "_ask_project", ask)
    page = awakened.projects_page
    assert _act(awakened, qtbot, page.new_btn.click) == [True]
    qtbot.waitUntil(lambda: page.current is not None and page.current.project.name == "Organizador de arquivos",
                    timeout=5000)
    assert (not page.activate_btn.isHidden())
    assert _act(awakened, qtbot, page.activate_btn.click) == [True]
    qtbot.waitUntil(lambda: page.current is not None and page.current.project.state == "active", timeout=5000)

    for i in range(page.steps.count()):
        item = page.steps.item(i)
        assert _act(awakened, qtbot, lambda item=item: item.setCheckState(Qt.CheckState.Checked)) == [True]
    qtbot.waitUntil(lambda: all(s.done_at for s in page.current.steps), timeout=5000)

    evidence = tmp_path / "entrega.txt"
    evidence.write_text("relatório", encoding="utf-8")
    monkeypatch.setattr(awakened, "_pick_files", lambda: [evidence])
    assert _act(awakened, qtbot, page.attach_btn.click) == [True]
    qtbot.waitUntil(lambda: len(page.current.attachments) == 1, timeout=5000)

    monkeypatch.setattr(awakened, "_ask_delivery", lambda name: (REPORT, ()))
    assert _act(awakened, qtbot, page.complete_btn.click) == [True]
    title, lines = messages.items[-1]
    assert any("Organizador de arquivos" in line for line in lines)
    assert any("XP" in line for line in lines)
    qtbot.waitUntil(lambda: page.current is not None and page.current.project.state == "completed", timeout=5000)


def test_course_registration(awakened: MainWindow, qtbot, monkeypatch, messages) -> None:
    def ask(disciplines, skills, today, existing, prefill=None):  # noqa: ANN001, ANN202
        return CourseInput(name="Introdução ao Linux", kind="free_course", state="completed",
                           platform="Plataforma X", started_on=today, finished_on=today, hours=12)

    monkeypatch.setattr(awakened, "_ask_course", ask)
    page = awakened.courses_page
    assert _act(awakened, qtbot, page.new_btn.click) == [True]
    qtbot.waitUntil(lambda: page.table.rowCount() == 1, timeout=5000)
    assert page.table.item(0, 0).text() == "Introdução ao Linux"
    assert any("XP" in line for line in messages.items[-1][1])
    page.select_row(0)
    assert not page.edit_btn.isEnabled()  # concluído não volta a ser editado


def test_collection_equip_title(awakened: MainWindow, qtbot) -> None:
    page = awakened.collection_page
    qtbot.waitUntil(lambda: page._data is not None and any(e.unlocked_at for e in page._data.titles), timeout=5000)
    row = next(i for i, e in enumerate(page._data.titles) if e.unlocked_at)
    page.titles.selectRow(row)
    assert page.equip_title_btn.isEnabled()
    assert _act(awakened, qtbot, page.equip_title_btn.click) == [True]
    qtbot.waitUntil(lambda: page._data.loadout.get("title") == page._data.titles[row].code, timeout=5000)
    qtbot.waitUntil(lambda: awakened.character_page.title_text() == page._data.titles[row].name, timeout=5000)
    assert _act(awakened, qtbot, page.unequip_title_btn.click) == [True]
    qtbot.waitUntil(lambda: not page._data.loadout.get("title"), timeout=5000)


def test_events_page_and_settings(awakened: MainWindow, qtbot) -> None:
    events = awakened.events_page
    qtbot.waitUntil(lambda: events._current_uuid is not None, timeout=5000)
    assert (not events.complete_btn.isHidden()) and not events.complete_btn.isEnabled()

    settings = awakened.settings_page
    qtbot.waitUntil(lambda: settings.practice_btn.isEnabled(), timeout=5000)
    settings.daily_count.setValue(2)
    settings.events_frequency.setCurrentIndex(settings.events_frequency.findData("off"))
    assert _act(awakened, qtbot, settings.practice_btn.click) == [True]
    value = awakened.services.practice.settings().result()
    assert value == PracticeSettings(2, True, "off")


def test_actions_need_awakening(window: MainWindow, qtbot, monkeypatch) -> None:
    monkeypatch.setattr(window, "_ask_mission", lambda d: pytest.fail("não deveria abrir"))
    assert _act(window, qtbot, window.missions_page.new_btn.click) == [False]


# ------------------------------------------------------------------ formulários isolados
def _detail(window: MainWindow, qtbot, code: str) -> MissionDetail:
    views = window.services.practice.missions("dungeons").result()
    key = next(v.key for v in views if v.template.code == code)
    return window.services.practice.mission_detail(key).result()


def test_completion_dialog_boss_rubric(awakened: MainWindow, qtbot, tmp_path: Path) -> None:
    detail = _detail(awakened, qtbot, "boss.full_app")
    dialog = CompletionDialog(detail)
    qtbot.addWidget(dialog)
    assert set(dialog.scores) == {"reasoning", "knowledge", "execution", "quality"}
    assert dialog.validate() is not None  # relatório obrigatório
    dialog.report.setPlainText(REPORT)
    dialog.link.setText("ftp://x")
    assert dialog.validate() is not None
    dialog.link.setText("https://example.com")
    dialog.scores["quality"].setValue(5)
    f = tmp_path / "print.png"
    f.write_bytes(b"x")
    dialog.files.add_paths([f, f])
    assert dialog.validate() is None
    data = dialog.result_input()
    assert data.rubric == {"reasoning": 3, "knowledge": 3, "execution": 3, "quality": 5}
    assert data.attachments == (f,)


def test_mission_project_and_course_dialogs(awakened: MainWindow, qtbot) -> None:
    catalog = awakened.services.progression.catalog().result()
    skills = awakened.services.learning.skills().result()
    m = MissionDialog(list(catalog.disciplines))
    qtbot.addWidget(m)
    assert m.validate() is not None
    m.title.setText("Revisar redes")
    m.steps.setPlainText("um\n\ndois\n")
    assert m.validate() is None and m.result_input().steps == ("um", "dois")

    p = ProjectDialog(skills, None)
    qtbot.addWidget(p)
    p.name.setText("API de tarefas")
    p.skills.item(0).setCheckState(Qt.CheckState.Checked)
    p.steps.setPlainText("Modelar\nImplementar")
    data = p.result_input()
    assert p.validate() is None and len(data.skill_ids) == 1 and data.project_uuid is None

    c = CourseDialog(list(catalog.disciplines), skills, date(2026, 12, 4))
    qtbot.addWidget(c)
    c.name.setText("Curso de SQL")
    c.state.setCurrentIndex(c.state.findData("completed"))
    assert c.validate() is not None  # falta a data de conclusão
    c.finished_check.setChecked(True)
    assert c.validate() is None
    assert c.result_input().finished_on == date(2026, 12, 4)


def test_catalog_register_prefills_course(awakened: MainWindow, qtbot, monkeypatch, messages) -> None:
    received: list = []

    def ask(disciplines, skills, today, existing, prefill=None):  # noqa: ANN001, ANN202
        received.append(prefill)
        return prefill

    opened: list[str] = []
    monkeypatch.setattr(awakened, "_ask_course", ask)
    monkeypatch.setattr(awakened, "_open_url", opened.append)
    page = awakened.catalog_page
    awakened.show_page("catalog")
    assert page.table.rowCount() > 20
    assert not page.register_btn.isEnabled()
    row = next(r for r in range(page.table.rowCount()) if "Python Essentials 1" in page.table.item(r, 0).text())
    page.table.selectRow(row)
    assert page.register_btn.isEnabled()
    entry = page.current
    page.link_btn.click()
    assert opened[-1] == entry.url
    assert _act(awakened, qtbot, page.register_btn.click) == [True]
    prefill = received[0]
    assert prefill.name == entry.title and prefill.state == "planned" and prefill.link == entry.url
    python = next(d.id for d in awakened.services.progression.catalog().result().disciplines if d.code == "python")
    assert prefill.discipline_id == python
    qtbot.waitUntil(lambda: awakened.courses_page.table.rowCount() == 1, timeout=5000)


def test_catalog_filter_free_hides_paid_exams(window: MainWindow) -> None:
    page = window.catalog_page
    page.filter.setCurrentIndex(page.filter.findData("__free__"))
    assert page.table.rowCount() > 0
    assert all(e.kind != "official_certification" for e in page._entries)
    assert len(page._entries) == page.table.rowCount()


def test_course_dialog_prefill(awakened: MainWindow, qtbot) -> None:
    catalog = awakened.services.progression.catalog().result()
    skills = awakened.services.learning.skills().result()
    prefill = CourseInput(name="Curso X", kind="completion_certificate", state="planned", institution="Inst",
                          hours=22, link="https://example.org/c", description="nota")
    d = CourseDialog(list(catalog.disciplines), skills, date.today(), None, prefill=prefill)
    qtbot.addWidget(d)
    assert d.validate() is None
    r = d.result_input()
    assert (r.name, r.kind, r.state, r.institution, r.hours, r.link) == (
        "Curso X", "completion_certificate", "planned", "Inst", 22, "https://example.org/c")
