"""Missões, Dungeons, Boss, projetos, cursos, coleção e eventos (Fase 4).

Todas as ações passam pelo PracticeService; a interface nunca concede XP nem
altera estados diretamente. Depois de cada ação a janela é recarregada e o
sinal `practice_finished` informa sucesso (True) ou falha/cancelamento (False).
"""

from __future__ import annotations

from hunter_system.content.study_sources import CATALOG, CatalogEntry
from hunter_system.i18n import t
from hunter_system.persistence.learning_repo import SkillRow
from hunter_system.services.practice_service import (
    CourseInput,
    MissionDetail,
    Notice,
    PracticeResult,
    PracticeSettings,
)
from hunter_system.services.progression_service import Catalog
from hunter_system.ui.controllers.base import (
    Controller,
    activity_lines,
    attribute_lines,
    headline,
    skill_change_lines,
)
from hunter_system.ui.controllers.notifications import NOTICE_KINDS


def notice_lines(notices: tuple[Notice, ...] | list[Notice]) -> list[str]:
    lines: list[str] = []
    for n in notices:
        lines.append(f"◆ {n.title}")
        lines += [f"   {x}" for x in n.lines]
    return lines


class PracticeController(Controller):
    def __init__(self, window) -> None:  # noqa: ANN001
        super().__init__(window)
        for page in (window.missions_page, window.dungeons_page):
            page.mission_selected.connect(lambda key, p=page: self.load_detail(p, key))
            page.accept_requested.connect(lambda key, p=page: self.accept(p, key))
            page.complete_requested.connect(lambda key, p=page: self.complete(p, key))
            page.cancel_requested.connect(self.cancel)
            page.archive_requested.connect(self.archive)
            page.step_toggled.connect(self.mark_step)
        window.missions_page.new_requested.connect(self.add_mission)
        pp = window.projects_page
        pp.new_requested.connect(lambda: self.edit_project(None))
        pp.edit_requested.connect(self.edit_project)
        pp.attach_requested.connect(lambda u: self.attach("project", u))
        pp.complete_requested.connect(self.complete_project)
        pp.state_requested.connect(self.set_project_state)
        pp.step_toggled.connect(self.toggle_project_step)
        pp.open_link_requested.connect(window._open_url)
        cp = window.courses_page
        cp.new_requested.connect(lambda: self.edit_course(None))
        cp.edit_requested.connect(self.edit_course)
        cp.attach_requested.connect(lambda u: self.attach("course", u))
        window.catalog_page.open_link_requested.connect(window._open_url)
        window.catalog_page.register_requested.connect(self.register_catalog)
        cp.open_link_requested.connect(window._open_url)
        window.collection_page.equip_requested.connect(self.equip)
        window.collection_page.unequip_requested.connect(lambda slot: self.equip(slot, None))
        window.events_page.complete_requested.connect(self.complete_event)
        window.settings_page.practice_save_requested.connect(self.save_settings)

    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.practice

    # carregamento -------------------------------------------------------
    def refresh(self) -> None:
        # A sincronização vem primeiro na fila do banco: diárias, descobertas, eventos e conquistas.
        self.run(self.svc.sync(), self._announce)
        self.run(self.svc.missions("missions"), self._on_missions)
        self.run(self.svc.missions("dungeons"), self._on_dungeons)
        self.run(self.svc.projects(), self.w.projects_page.show_projects)
        self.run(self.svc.courses(), self.w.courses_page.show_courses)
        self.run(self.svc.collection(), self._on_collection)
        self.run(self.w.services.trophies.overview(), self.w.trophies_page.show_overview)
        self.run(self.svc.events(), self._on_events)
        self.run(self.svc.profile(), self.w._on_profile)
        self.run(self.svc.settings(), self.w.settings_page.set_practice)

    def _on_missions(self, views) -> None:  # noqa: ANN001
        self.w.missions_page.show_missions(views)
        self.w.dashboard.show_missions(views)

    def _on_dungeons(self, views) -> None:  # noqa: ANN001
        self.w.dungeons_page.show_missions(views)
        self.w.dashboard.show_dungeons(views)

    def _on_collection(self, collection) -> None:  # noqa: ANN001
        self.w.collection_page.show_collection(collection)
        self.w.character_page.show_collection(collection)
        self.w.dashboard.show_collection(collection)

    def _on_events(self, overview) -> None:  # noqa: ANN001
        self.w.events_page.show_events(overview)
        self.w.dashboard.show_event(overview)

    def _announce(self, notices: tuple[Notice, ...]) -> None:
        # Cada descoberta vira uma notificação própria (prioridade conforme o tipo).
        for n in notices:
            self.w.notify(NOTICE_KINDS.get(n.kind, "system"), n.title, n.lines, origin="practice")

    def load_detail(self, page, key: str) -> None:  # noqa: ANN001
        self.run(self.svc.mission_detail(key), page.show_detail)

    def _require_awakened(self) -> bool:
        overview = self.w._overview
        if overview is not None and overview.awakened:
            return True
        self.w._show_info(t("learning.need_awakening"))
        self.w.practice_finished.emit(False)
        return False

    def _ok(self, message: str):  # noqa: ANN202
        def done(_value: object) -> None:
            if message:
                self.w.statusBar().showMessage(message, 6000)
            self.w.refresh()
            self.w.practice_finished.emit(True)

        return done

    def _fail(self, what: str):  # noqa: ANN202
        return self.failure(what, self.w.practice_finished)

    def _result(self, title: str, r: PracticeResult, extra: list[str] | None = None, kind: str = "result") -> None:
        lines = list(extra or [])
        if r.duplicate:
            lines.append(t("sys.duplicate"))
        if r.activity is not None:
            lines += activity_lines(r.activity)
        if r.evidence_skills:
            lines.append(t("sys.practice_evidence", names=", ".join(r.evidence_skills)))
        if r.skipped_skills:
            lines.append(t("sys.practice_skipped", names=", ".join(r.skipped_skills)))
        lines += skill_change_lines(r.skill_changes)
        lines += attribute_lines(r.attribute_changes)
        lines += notice_lines(r.notices)
        if lines:
            self.w.notifications.announce_result(headline(r.activity, r.skill_changes, title), lines, r.activity,
                                                 r.skill_changes, default=kind, origin="practice")
        self.w.refresh()
        self.w.practice_finished.emit(True)

    # missões -------------------------------------------------------------
    def accept(self, page, key: str) -> None:  # noqa: ANN001
        if not self._require_awakened():
            return
        self.run(self.svc.accept(key), self._ok(t("missions.accepted")), self._fail("Aceitar missão"))

    def mark_step(self, mission_uuid: str, step_no: int) -> None:
        self.run(self.svc.mark_step(mission_uuid, step_no), self._ok(""), self._fail("Etapa da missão"))

    def complete(self, page, key: str) -> None:  # noqa: ANN001
        if not self._require_awakened():
            return

        def ask(detail: MissionDetail) -> None:
            data = self.w._ask_completion(detail)
            if data is None:
                self.w.practice_finished.emit(False)
                return
            self.run(self.svc.complete(data), lambda r: self._on_completed(detail, r), self._fail("Concluir missão"))

        self.run(self.svc.mission_detail(key), ask, self._fail("Concluir missão"))

    def _on_completed(self, detail: MissionDetail, r: PracticeResult) -> None:
        tpl = detail.view.template
        extra: list[str] = []
        if r.rubric is not None:
            extra.append(t("sys.rubric_average", avg=f"{r.rubric.average:.1f}"))
            if r.rubric.strengths:
                extra.append(t("sys.rubric_strengths", names=", ".join(t(f"rubric.{d}") for d in r.rubric.strengths)))
            if r.rubric.gaps:
                extra.append(t("sys.rubric_gaps", names=", ".join(t(f"rubric.{d}") for d in r.rubric.gaps)))
        if not r.passed:
            extra.append(t("sys.boss_failed_hint"))
            self.w.notify("boss_failed", t("sys.boss_failed", title=tpl.title), extra, origin="practice")
            self.w.refresh()
            self.w.practice_finished.emit(True)
            return
        kind = {"boss": "boss_cleared", "dungeon": "dungeon_cleared"}.get(tpl.kind, "mission_completed")
        title = t(f"sys.{kind}") if kind != "mission_completed" else t("sys.mission_completed")
        self._result(title, r, [t("sys.mission_line", title=tpl.title), *extra], kind)

    def cancel(self, mission_uuid: str) -> None:
        reason = self.w._ask_text(t("missions.cancel_title"), t("missions.cancel_prompt"))
        if reason is None:
            self.w.practice_finished.emit(False)
            return
        self.run(self.svc.cancel(mission_uuid, reason), self._ok(t("missions.cancelled")), self._fail("Cancelar missão"))

    def archive(self, mission_uuid: str) -> None:
        self.run(self.svc.archive(mission_uuid), self._ok(t("missions.archived")), self._fail("Arquivar missão"))

    def add_mission(self) -> None:
        if not self._require_awakened():
            return

        def ask(catalog: Catalog) -> None:
            data = self.w._ask_mission(list(catalog.disciplines))
            if data is None:
                self.w.practice_finished.emit(False)
                return
            self.run(self.svc.add_mission(data), self._ok(t("missions.created")), self._fail("Nova missão"))

        self.run(self.w.services.progression.catalog(), ask)

    # projetos ------------------------------------------------------------
    def _with_skills(self, then) -> None:  # noqa: ANN001
        def with_catalog(catalog: Catalog) -> None:
            self.run(self.w.services.learning.skills(), lambda skills: then(catalog, skills))

        self.run(self.w.services.progression.catalog(), with_catalog)

    def edit_project(self, project_uuid: str | None) -> None:
        if not self._require_awakened():
            return
        existing = self.w.projects_page.current if project_uuid else None

        def ask(_catalog: Catalog, skills: list[SkillRow]) -> None:
            data = self.w._ask_project(skills, existing)
            if data is None:
                self.w.practice_finished.emit(False)
                return

            def ok(new_uuid: str) -> None:
                self.w.statusBar().showMessage(t("projects.saved"), 6000)
                self.w.refresh()
                self.w.projects_page.select_uuid(new_uuid)
                self.w.practice_finished.emit(True)

            self.run(self.svc.save_project(data), ok, self._fail("Projeto"))

        self._with_skills(ask)

    def toggle_project_step(self, project_uuid: str, step_id: int, done: bool) -> None:
        self.run(self.svc.toggle_project_step(project_uuid, step_id, done), self._ok(""), self._fail("Etapa do projeto"))

    def set_project_state(self, project_uuid: str, state: str) -> None:
        if state == "archived" and not self.w._confirm(t("projects.archive_title"), t("projects.archive_confirm")):
            self.w.practice_finished.emit(False)
            return
        self.run(self.svc.set_project_state(project_uuid, state), self._ok(t("projects.state_saved")),
                 self._fail("Estado do projeto"))

    def complete_project(self, project_uuid: str) -> None:
        current = self.w.projects_page.current
        name = current.project.name if current else ""
        value = self.w._ask_delivery(name)
        if value is None:
            self.w.practice_finished.emit(False)
            return
        summary, files = value
        self.run(self.svc.complete_project(project_uuid, summary, files),
                 lambda r: self._result(t("sys.project_completed"), r, [t("sys.project_line", name=name)],
                                       "project_completed"),
                 self._fail("Concluir projeto"))

    def attach(self, owner_type: str, owner_uuid: str) -> None:
        files = self.w._pick_files()
        if not files:
            self.w.practice_finished.emit(False)
            return
        self.run(self.svc.attach(owner_type, owner_uuid, tuple(files)),
                 lambda n: self._ok(t("files.attached", count=n))(n), self._fail("Anexos"))

    # cursos --------------------------------------------------------------
    def register_catalog(self, key: str) -> None:
        """Cria um curso "planejado" a partir do catálogo; o formulário abre preenchido para você revisar."""
        entry = next((e for e in CATALOG if e.key == key), None)
        if entry is not None:
            self.edit_course(None, entry)

    def edit_course(self, course_uuid: str | None, entry: CatalogEntry | None = None) -> None:
        if not self._require_awakened():
            return
        existing = self.w.courses_page.current if course_uuid else None

        def ask(catalog: Catalog, skills: list[SkillRow]) -> None:
            prefill = None
            if entry is not None:
                discipline_id = next((d.id for d in catalog.disciplines if d.code == entry.discipline_code), None)
                prefill = CourseInput(name=entry.title, kind=entry.kind, state="planned", institution=entry.provider,
                                      discipline_id=discipline_id, hours=entry.hours, link=entry.url,
                                      description=entry.notes)
            data = self.w._ask_course(list(catalog.disciplines), skills, self.svc.today(), existing, prefill)
            if data is None:
                self.w.practice_finished.emit(False)
                return
            self.run(self.svc.save_course(data),
                     lambda r: self._result(t("sys.course_saved"), r, [t("sys.course_line", name=data.name)]),
                     self._fail("Curso"))

        self._with_skills(ask)

    # coleção e eventos ---------------------------------------------------
    def equip(self, slot: str, code: str | None) -> None:
        self.run(self.svc.equip(slot, code), self._ok(t("collection.saved")), self._fail("Equipar"))

    def complete_event(self, event_uuid: str) -> None:
        if not self._require_awakened():
            return
        self.run(self.svc.complete_event(event_uuid), lambda r: self._result(t("sys.event_completed"), r, kind="event_completed"),
                 self._fail("Evento"))

    def save_settings(self, value: PracticeSettings) -> None:
        self.run(self.svc.save_settings(value), self._ok(t("settings.practice_saved")), self._fail("Configurações de prática"))
