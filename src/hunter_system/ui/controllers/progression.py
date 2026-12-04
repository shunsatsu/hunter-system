"""Despertar, atividades, estornos, disciplinas e teto diário."""

from __future__ import annotations

from hunter_system.i18n import t
from hunter_system.persistence.progression_repo import Discipline, RewardRule
from hunter_system.services.learning_service import DisciplineDetail
from hunter_system.services.progression_service import (
    HISTORY_LIMIT,
    ActivityResult,
    AwakeningResult,
    Catalog,
    CharacterOverview,
    ReversalResult,
)
from hunter_system.ui.controllers.base import Controller, activity_lines, attribute_lines


class ProgressionController(Controller):
    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.progression

    def refresh(self) -> None:
        self.run(self.svc.overview(), self._on_overview)
        self.run(self.svc.history(HISTORY_LIMIT), lambda h: self.w.history_page.show_history(h, HISTORY_LIMIT))
        self.run(self.svc.disciplines_progress(), self.w.disciplines_page.show_progress)

    def _on_overview(self, overview: CharacterOverview) -> None:
        w = self.w
        previous = w._overview
        w._overview = overview
        if previous is not None and overview.rank and overview.rank != previous.rank:
            # Uma única vez por rank (dedupe_key), mesmo que a janela recarregue várias vezes.
            w.notify("rank_up", t("sys.rank_up_title"), [t("sys.rank_granted", rank=overview.rank)],
                     origin="progression", dedupe_key=f"rank:{overview.rank}")
        w.character_page.show_overview(overview)
        w.dashboard.show_character(overview)
        w.settings_page.set_daily_cap(overview.daily_cap)
        if not overview.awakened and w.offer_awakening_on_startup and not w._awakening_offered:
            w._awakening_offered = True
            w.show_page("character")
            self.start_awakening()

    # Despertar ----------------------------------------------------------
    def start_awakening(self) -> None:
        if self.w._ready:
            self.run(self.svc.catalog(), self._open_awakening)

    def _open_awakening(self, catalog: Catalog) -> None:
        overview = self.w._overview
        data = self.w._ask_awakening(catalog, overview.name if overview and overview.name else "")
        if data is None:
            return
        name = data.name.strip()
        self.run(self.svc.complete_awakening(data), lambda r: self._on_awakening_ok(r, name),
                 self.failure("Despertar", self.w.awakening_finished))

    def _on_awakening_ok(self, result: AwakeningResult, name: str) -> None:
        lines = [t("sys.awakening_welcome", name=name) if result.first_time else t("sys.awakening_again")]
        if result.rank_granted:
            lines.append(t("sys.rank_granted", rank=result.rank_granted))
        self.w.notify("awakening_completed", t("sys.awakening_done"), lines, origin="progression")
        self.w.refresh()
        self.w.awakening_finished.emit(True)

    # atividades ---------------------------------------------------------
    def register_activity(self) -> None:
        w = self.w
        if not w._ready:
            return
        if w._overview is None or not w._overview.awakened:
            self.start_awakening()
            return
        overview = w._overview

        def with_rules(rules: list[RewardRule]) -> None:
            self.run(self.svc.catalog(), lambda catalog: self._open_activity(rules, catalog, overview))

        self.run(self.svc.activity_rules(), with_rules)

    def _open_activity(self, rules: list[RewardRule], catalog: Catalog, overview: CharacterOverview) -> None:
        data = self.w._ask_activity(rules, catalog, overview)
        if data is not None:
            self.run(self.svc.register_activity(data), self._on_activity_ok,
                     self.failure("Registro de atividade", self.w.activity_finished))

    def _on_activity_ok(self, r: ActivityResult) -> None:
        title = t("sys.level_up") if (not r.duplicate and r.leveled_up) else t("sys.activity_done")
        self.w.notifications.announce_result(title, activity_lines(r), r, (), origin="progression")
        self.w.refresh()
        self.w.activity_finished.emit(True)

    def reverse_activity(self, activity_uuid: str, title: str) -> None:
        reason = self.w._ask_reversal_reason(title)
        if reason is None:
            return

        def ok(result: ReversalResult) -> None:
            if result.already_reversed:
                lines = [t("sys.reversal_already")]
            else:
                lines = [t("sys.reversal_xp", xp=result.xp_removed), *attribute_lines(result.attribute_changes)]
            self.w.notify("result", t("sys.reversal_done"), lines, origin="progression")
            self.w.refresh()
            self.w.reversal_finished.emit(True)

        self.run(self.svc.reverse_activity(activity_uuid, reason), ok, self.failure("Estorno", self.w.reversal_finished))

    # disciplinas e configurações ----------------------------------------
    def add_discipline(self) -> None:
        def open_dialog(catalog: Catalog) -> None:
            value = self.w._ask_new_discipline(list(catalog.areas))
            if value is None:
                return

            def ok(d: Discipline) -> None:
                self.w.statusBar().showMessage(t("disciplines.added", name=d.name), 6000)
                self.w.refresh()

            self.run(self.svc.add_discipline(*value), ok, self.failure("Nova disciplina"))

        self.run(self.svc.catalog(), open_dialog)

    def show_discipline_detail(self, discipline_id: int) -> None:
        def ok(detail: DisciplineDetail) -> None:
            self.w._show_discipline_detail(detail)
            self.w.detail_shown.emit(True)

        self.run(self.w.services.learning.discipline_detail(discipline_id), ok, self.failure("Detalhe da disciplina"))

    def save_daily_cap(self, value: int) -> None:
        def ok(saved: int) -> None:
            label = t("settings.daily_cap_none") if saved == 0 else f"{saved} XP"
            self.w.statusBar().showMessage(t("settings.daily_cap_saved", value=label), 6000)
            self.w.refresh()

        self.run(self.svc.set_daily_cap(value), ok, self.failure("Teto diário"))
