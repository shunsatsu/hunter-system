"""Laboratórios: lista com revisão espaçada, envio para correção e resultado."""

from __future__ import annotations

from hunter_system.content.labs import lab_by_key
from hunter_system.i18n import t
from hunter_system.services.lab_service import LabOverview, LabResult, LabSubmission
from hunter_system.ui.controllers.base import (
    Controller,
    activity_lines,
    attribute_lines,
    headline,
    skill_change_lines,
)
from hunter_system.ui.dialogs.lab_dialog import result_html
from hunter_system.ui.formatting import format_day


class LabsController(Controller):
    def __init__(self, window) -> None:  # noqa: ANN001
        super().__init__(window)
        self._drafts: dict[str, LabSubmission] = {}  # último envio reprovado, para tentar de novo
        self._busy = False
        window.labs_page.start_requested.connect(self.start)

    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.labs

    def refresh(self) -> None:
        self.run(self.svc.overview(), self._on_overview)

    def _on_overview(self, overview: LabOverview) -> None:
        self.w.labs_page.show_overview(overview, self.svc.today())
        self.w.set_labs_due(overview.due)
        self.w.dashboard.show_labs(overview)

    def start(self, key: str) -> None:
        lab = lab_by_key(key)
        if lab is None or self._busy or not self.w.learning._require_awakened():
            self.w.lab_finished.emit(False)
            return
        submission = self.w._ask_lab(lab, self._drafts.get(key))
        if submission is None:
            self.w.lab_finished.emit(False)
            return
        self._drafts[key] = submission
        self._busy = True
        self.w.statusBar().showMessage(t("labs.grading"))
        self.run(self.svc.submit(submission), self._on_result, self._on_error)

    def _on_error(self, exc: BaseException) -> None:
        self._busy = False
        self.w.statusBar().clearMessage()
        self.failure("Laboratório", self.w.lab_finished)(exc)

    def _on_result(self, r: LabResult) -> None:
        self._busy = False
        self.w.statusBar().clearMessage()
        extra: list[str] = []
        if r.grade.passed:
            self._drafts.pop(r.lab.key, None)
            if r.first_pass:
                extra.append(t("labs.first_pass"))
            elif r.review:
                extra.append(t("labs.review_xp"))
            else:
                extra.append(t("labs.no_xp"))
        if r.evidence_skill:
            extra.append(t("labs.evidence", skill=r.evidence_skill))
        if r.evidence_skipped:
            extra.append(t("labs.evidence_locked", skill=r.evidence_skipped))
        if r.learning.activity is not None:
            extra += activity_lines(r.learning.activity)
        changes = skill_change_lines(r.learning.skill_changes)
        extra += changes + attribute_lines(r.learning.attribute_changes)
        if r.next_due is not None:
            extra.append(t("labs.next_review", day=format_day(r.next_due)))
        self.w._show_lab_result(r.lab.title, result_html(r.lab, r.grade, extra))
        if r.learning.activity is not None or changes:
            title = headline(r.learning.activity, r.learning.skill_changes, t("labs.passed"))
            lines = activity_lines(r.learning.activity) if r.learning.activity else []
            self.w.notifications.announce_result(title, lines + changes, r.learning.activity,
                                                 r.learning.skill_changes, origin="learning")
        elif not r.grade.passed:
            self.w._sound_event("error")
        self.w.refresh()
        self.w.lab_finished.emit(True)
