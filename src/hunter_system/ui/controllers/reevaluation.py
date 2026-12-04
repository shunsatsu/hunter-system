"""Exame de Reavaliação."""

from __future__ import annotations

from hunter_system.i18n import t
from hunter_system.services.reevaluation_service import ExamPlan, ExamResult
from hunter_system.ui.controllers.base import Controller, attribute_lines, skill_change_lines


class ReevaluationController(Controller):
    def __init__(self, window) -> None:  # noqa: ANN001
        super().__init__(window)
        window.reevaluation_page.start_requested.connect(self.start_exam)

    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.reevaluation

    def refresh(self) -> None:
        self.run(self.svc.status(), self._on_status)

    def _on_status(self, status) -> None:  # noqa: ANN001 — ReevaluationStatus
        self.w.reevaluation_page.show_status(status)
        if status.can_start and status.target:
            self.w.notify("reevaluation_available", t("sys.reeval_available"),
                          [t("sys.reeval_available_line", rank=status.target)], origin="progression",
                          dedupe_key=f"reeval:{status.target}")

    def start_exam(self) -> None:
        if not self.w._confirm(t("exam.confirm_title"), t("exam.confirm_text")):
            return
        self.run(self.svc.start(), self._run, self.failure("Reavaliação", self.w.exam_finished))

    def _run(self, plan: ExamPlan) -> None:
        submission = self.w._ask_exam(plan)
        if submission is None:
            self.w.refresh()
            self.w.exam_finished.emit(False)
            return
        self.run(self.svc.submit(submission), self._on_result, self.failure("Reavaliação", self.w.exam_finished))

    def _on_result(self, r: ExamResult) -> None:
        o = r.outcome
        summary = [
            t("exam.result.theory", correct=o.theory_correct, total=o.theory_total, percent=round(o.theory_ratio * 100)),
            t("exam.result.practice", done=o.challenges_done, total=o.challenges_total),
        ]
        if r.strengths:
            summary.append(t("exam.result.strengths", names=", ".join(r.strengths)))
        if r.gaps:
            summary.append(t("exam.result.gaps", names=", ".join(r.gaps)))
        if r.rank_granted:
            summary.append(t("sys.rank_granted", rank=r.rank_granted))
        elif not r.passed:
            if not r.criteria_met:
                summary.append(t("exam.result.criteria_lost"))
            summary.append(t("exam.result.kept"))
            if r.gaps:
                summary.append(t("exam.result.prepare"))
        summary += skill_change_lines(r.skill_changes)
        summary += attribute_lines(r.attribute_changes)
        title = t("exam.result.passed", rank=r.target_rank) if r.passed else t("exam.result.failed")
        self.w._show_feedback(title, summary, r.feedback)
        self.w.refresh()
        self.w.exam_finished.emit(True)
