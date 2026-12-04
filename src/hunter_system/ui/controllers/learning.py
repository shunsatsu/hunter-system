"""Habilidades, evidências, questionários, trilhas, conteúdos, revisões e lacunas."""

from __future__ import annotations

from hunter_system.content.study_notes import note_for
from hunter_system.content.study_sources import catalog_for, sources_for
from hunter_system.i18n import t
from hunter_system.persistence.learning_repo import SkillRow, TrackRow
from hunter_system.services.learning_service import (
    LearningResult,
    QuizPlan,
    QuizResult,
    QuizSubmission,
    TrackView,
)
from hunter_system.services.progression_service import Catalog
from hunter_system.ui.controllers.base import (
    Controller,
    activity_lines,
    attribute_lines,
    headline,
    skill_change_lines,
)
from hunter_system.ui.study_view import study_html


class LearningController(Controller):
    def __init__(self, window) -> None:  # noqa: ANN001
        super().__init__(window)
        p = window.skills_page
        p.discipline_changed.connect(self.load_tree)
        p.skill_selected.connect(self.load_detail)
        p.evidence_requested.connect(self.add_evidence)
        p.reverse_evidence_requested.connect(self.reverse_evidence)
        p.quiz_requested.connect(self.start_quiz)
        p.question_requested.connect(self.add_question)
        p.new_skill_requested.connect(self.add_skill)
        p.study_requested.connect(self.study)
        tp = window.tracks_page
        tp.track_changed.connect(self.load_contents)
        tp.start_requested.connect(self.start_content)
        tp.studied_requested.connect(self.mark_studied)
        tp.open_link_requested.connect(window._open_url)
        tp.study_requested.connect(self.study)
        tp.new_track_requested.connect(self.add_track)
        tp.new_content_requested.connect(self.add_content)
        rp = window.reviews_page
        rp.review_requested.connect(self.start_review)
        rp.new_gap_requested.connect(self.add_gap)
        rp.close_gap_requested.connect(self.close_gap)

    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.learning

    # carregamento -------------------------------------------------------
    def refresh(self) -> None:
        self.run(self.svc.skill_disciplines(), self.w.skills_page.show_disciplines)
        self.run(self.svc.tracks(), self.w.tracks_page.show_tracks)
        self.run(self.svc.review_summary(), self._on_reviews)

    def _on_reviews(self, summary) -> None:  # noqa: ANN001
        self.w.reviews_page.show_summary(summary)
        self.w.dashboard.show_reviews(summary)
        self.run(self.svc.gaps(), self.w.reviews_page.show_gaps)

    def load_tree(self, discipline_id: int) -> None:
        self.run(self.svc.skill_tree(discipline_id), self.w.skills_page.show_tree)

    def load_detail(self, skill_id: int) -> None:
        self.run(self.svc.skill_detail(skill_id), self.w.skills_page.show_detail)

    def load_contents(self, track_id: int) -> None:
        self.run(self.svc.track_contents(track_id), lambda items: self.w.tracks_page.show_contents(track_id, items))

    def _catalog(self, then) -> None:  # noqa: ANN001
        self.run(self.w.services.progression.catalog(), then)

    def _skills(self, then) -> None:  # noqa: ANN001
        """Entrega (catálogo, lista de habilidades)."""

        def with_catalog(catalog: Catalog) -> None:
            self.run(self.svc.skills(), lambda skills: then(catalog, skills))

        self._catalog(with_catalog)

    def _done(self, title: str, result: LearningResult, extra: list[str] | None = None) -> None:
        lines = list(extra or [])
        if result.duplicate:
            lines.append(t("sys.duplicate"))
        if result.activity is not None:
            lines += activity_lines(result.activity)
        lines += skill_change_lines(result.skill_changes)
        lines += attribute_lines(result.attribute_changes)
        if lines:
            self.w.notifications.announce_result(headline(result.activity, result.skill_changes, title), lines,
                                                 result.activity, result.skill_changes, origin="learning")
        self.w.refresh()

    # habilidades e evidências --------------------------------------------
    def _with_skill(self, skill_id: int, then) -> None:  # noqa: ANN001
        self.run(self.svc.skill_detail(skill_id), lambda d: then(d.view.skill))

    def study(self, skill_id: int) -> None:
        """Abre o material de estudo: resumo do SYSTEM + fontes oficiais + cursos da disciplina."""
        def show(skill: SkillRow) -> None:
            discipline_code = skill.code.split(".", 1)[0]
            html = study_html(skill.name, skill.description, note_for(skill.code), sources_for(skill.code),
                              catalog_for(discipline_code))
            self.w._show_study(skill.name, html)

        self._with_skill(skill_id, show)

    def add_evidence(self, skill_id: int) -> None:
        if not self._require_awakened():
            return

        def open_dialog(skill: SkillRow) -> None:
            data = self.w._ask_evidence(skill, self.svc.today())
            if data is None:
                return

            def ok(result: LearningResult) -> None:
                self._done(t("sys.evidence_done"), result, [t("sys.evidence_line", skill=skill.name)])
                self.w.evidence_finished.emit(True)

            self.run(self.svc.register_evidence(data), ok, self.failure("Evidência", self.w.evidence_finished))

        self._with_skill(skill_id, open_dialog)

    def reverse_evidence(self, evidence_uuid: str, description: str) -> None:
        reason = self.w._ask_text(t("skills.reverse_title"), t("skills.reverse_prompt", text=description[:80]))
        if reason is None:
            return

        def ok(result: LearningResult) -> None:
            self._done(t("sys.evidence_reversed"), result, [t("sys.evidence_reversed_line")])
            self.w.evidence_finished.emit(True)

        self.run(self.svc.reverse_evidence(evidence_uuid, reason), ok, self.failure("Estorno de evidência", self.w.evidence_finished))

    def add_skill(self, discipline_id: int) -> None:
        def open_dialog(catalog: Catalog, skills: list[SkillRow]) -> None:
            data = self.w._ask_new_skill(list(catalog.disciplines), skills, discipline_id or None)
            if data is None:
                return

            def ok(skill: SkillRow) -> None:
                self.w.statusBar().showMessage(t("skills.added", name=skill.name), 6000)
                self.w.refresh()
                self.w.skill_added.emit(True)

            self.run(self.svc.add_skill(data), ok, self.failure("Nova habilidade", self.w.skill_added))

        self._skills(open_dialog)

    def add_question(self, skill_id: int) -> None:
        def open_dialog(skill: SkillRow) -> None:
            data = self.w._ask_question(skill)
            if data is None:
                return

            def ok(_: int) -> None:
                self.w.statusBar().showMessage(t("skills.question_added", name=skill.name), 6000)
                self.load_detail(skill_id)

            self.run(self.svc.add_question(data), ok, self.failure("Nova pergunta"))

        self._with_skill(skill_id, open_dialog)

    # questionários e revisões -------------------------------------------
    def start_quiz(self, skill_id: int) -> None:
        if self._require_awakened():
            self.run(self.svc.quiz_plan(skill_id), self._run_plan, self.failure("Questionário", self.w.quiz_finished))

    def start_review(self) -> None:
        if self._require_awakened():
            self.run(self.svc.review_plan(), self._run_plan, self.failure("Revisão", self.w.quiz_finished))

    def _run_plan(self, plan: QuizPlan) -> None:
        answers = self.w._ask_quiz(plan)
        if answers is None:
            self.w.quiz_finished.emit(False)
            return
        submission = QuizSubmission(plan.attempt_uuid, plan.kind, answers, plan.skill_id)
        self.run(self.svc.submit_answers(submission), self._on_quiz_result, self.failure("Correção", self.w.quiz_finished))

    def _on_quiz_result(self, r: QuizResult) -> None:
        if r.kind == "quiz":
            title = t("sys.quiz_passed") if r.passed else t("sys.quiz_failed")
        else:
            title = t("sys.review_done")
        summary = [t("sys.score", correct=r.correct, total=r.total, percent=r.percent)]
        if r.kind == "quiz" and r.passed and not r.first_pass:
            summary.append(t("sys.quiz_no_xp"))
        if r.learning.activity is not None:
            summary += activity_lines(r.learning.activity)
        summary += skill_change_lines(r.learning.skill_changes)
        summary += attribute_lines(r.learning.attribute_changes)
        self.w._show_feedback(title, summary, r.feedback)
        self.w.refresh()
        self.w.quiz_finished.emit(True)

    # trilhas e conteúdos -------------------------------------------------
    def start_content(self, content_uuid: str) -> None:
        if not self._require_awakened():
            return

        def ok(_: LearningResult) -> None:
            self.w.refresh()
            self.w.content_finished.emit(True)

        self.run(self.svc.start_content(content_uuid), ok, self.failure("Conteúdo", self.w.content_finished))

    def mark_studied(self, content_uuid: str, title: str) -> None:
        if not self._require_awakened():
            return
        if not self.w._confirm(t("tracks.confirm_title"), t("tracks.confirm_studied", title=title)):
            return

        def ok(result: LearningResult) -> None:
            self._done(t("sys.content_done"), result, [t("sys.content_line", title=title)])
            self.w.content_finished.emit(True)

        self.run(self.svc.mark_studied(content_uuid), ok, self.failure("Conteúdo", self.w.content_finished))

    def add_track(self) -> None:
        def open_dialog(catalog: Catalog) -> None:
            data = self.w._ask_track(list(catalog.disciplines))
            if data is None:
                return

            def ok(track: TrackRow) -> None:
                self.w.statusBar().showMessage(t("tracks.added", name=track.name), 6000)
                self.w.refresh()

            self.run(self.svc.add_track(data), ok, self.failure("Nova trilha"))

        self._catalog(open_dialog)

    def add_content(self, track_id: int | None) -> None:
        def with_tracks(catalog: Catalog, skills: list[SkillRow]) -> None:
            def open_dialog(tracks: list[TrackView]) -> None:
                data = self.w._ask_content([tv.track for tv in tracks], list(catalog.disciplines), skills, track_id)
                if data is None:
                    return
                self.run(self.svc.add_content(data), lambda _: self.w.refresh(), self.failure("Novo conteúdo"))

            self.run(self.svc.tracks(), open_dialog)

        self._skills(with_tracks)

    # lacunas -------------------------------------------------------------
    def add_gap(self) -> None:
        def open_dialog(catalog: Catalog, skills: list[SkillRow]) -> None:
            data = self.w._ask_gap(list(catalog.disciplines), skills)
            if data is None:
                return

            def ok(_: bool) -> None:
                self.w.refresh()
                self.w.gap_finished.emit(True)

            self.run(self.svc.add_gap(data), ok, self.failure("Lacuna", self.w.gap_finished))

        self._skills(open_dialog)

    def close_gap(self, note_uuid: str, text: str) -> None:
        reason = self.w._ask_text(t("gaps.close_title"), t("gaps.close_prompt", text=text[:80]))
        if reason is None:
            return

        def ok(_: bool) -> None:
            self.w.refresh()
            self.w.gap_finished.emit(True)

        self.run(self.svc.close_gap(note_uuid, reason), ok, self.failure("Lacuna", self.w.gap_finished))

    # ---------------------------------------------------------------------
    def _require_awakened(self) -> bool:
        overview = self.w._overview
        if overview is not None and overview.awakened:
            return True
        self.w._show_info(t("learning.need_awakening"))
        return False

