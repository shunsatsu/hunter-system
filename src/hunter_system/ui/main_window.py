"""Janela principal: moldura, navegação lateral, páginas e ganchos de diálogo.

A lógica de cada área fica nos controladores (`ui/controllers/`, decisão L10).
Diálogos ficam em métodos próprios (_confirm, _ask_*, _show_*) para que os testes
possam substituí-los sem abrir janelas modais.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hunter_system.bootstrap.logging_setup import LOG_FILE_NAME
from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import Settings, SettingsStore
from hunter_system.errors import DatabaseCorruptError, HunterError
from hunter_system.i18n import t
from hunter_system.persistence.learning_repo import SkillRow, TrackRow
from hunter_system.persistence.progression_repo import Area, Discipline, RewardRule
from hunter_system.services.container import Services
from hunter_system.services.learning_service import (
    AnswerFeedback,
    ContentInput,
    DisciplineDetail,
    EvidenceInput,
    GapInput,
    QuestionInput,
    QuizPlan,
    SkillInput,
    TrackInput,
)
from hunter_system.services.practice_service import (
    CompletionInput,
    CourseInput,
    CourseView,
    MissionDetail,
    MissionInput,
    ProjectInput,
    ProjectView,
)
from hunter_system.services.progression_service import ActivityInput, AwakeningInput, Catalog, CharacterOverview
from hunter_system.services.reevaluation_service import ExamPlan, ExamSubmission
from hunter_system.services.system_service import StartupReport
from hunter_system.ui.async_bridge import call_async
from hunter_system.ui.controllers.backup import BackupController
from hunter_system.ui.controllers.learning import LearningController
from hunter_system.ui.controllers.practice import PracticeController
from hunter_system.ui.controllers.progression import ProgressionController
from hunter_system.ui.controllers.reevaluation import ReevaluationController
from hunter_system.ui.dialogs.activity_dialog import ActivityDialog
from hunter_system.ui.dialogs.awakening_dialog import AwakeningDialog
from hunter_system.ui.dialogs.discipline_detail_dialog import DisciplineDetailDialog
from hunter_system.ui.dialogs.discipline_dialog import DisciplineDialog
from hunter_system.ui.dialogs.exam_dialog import ExamDialog
from hunter_system.ui.dialogs.learning_dialogs import (
    ContentDialog,
    EvidenceDialog,
    GapDialog,
    QuestionDialog,
    SkillDialog,
    TrackDialog,
)
from hunter_system.ui.dialogs.practice_dialogs import (
    CompletionDialog,
    CourseDialog,
    DeliveryDialog,
    MissionDialog,
    ProjectDialog,
)
from hunter_system.ui.dialogs.quiz_dialog import FeedbackDialog, QuizDialog
from hunter_system.ui.dialogs.system_message import SystemMessageDialog
from hunter_system.ui.pages.backup_page import BackupPage
from hunter_system.ui.pages.character_page import CharacterPage
from hunter_system.ui.pages.collection_page import CollectionPage, EventsPage
from hunter_system.ui.pages.dashboard import DashboardPage
from hunter_system.ui.pages.disciplines_page import DisciplinesPage
from hunter_system.ui.pages.history_page import HistoryPage
from hunter_system.ui.pages.missions_page import MissionsPage
from hunter_system.ui.pages.projects_page import CoursesPage, ProjectsPage
from hunter_system.ui.pages.reevaluation_page import ReevaluationPage
from hunter_system.ui.pages.reviews_page import ReviewsPage
from hunter_system.ui.pages.settings_page import SettingsPage
from hunter_system.ui.pages.skills_page import SkillsPage
from hunter_system.ui.pages.tracks_page import TracksPage
from hunter_system.ui.theme import TOKENS, build_qss

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    startup_finished = Signal(bool)
    refreshed = Signal()
    backup_finished = Signal(bool)
    restore_finished = Signal(bool)
    awakening_finished = Signal(bool)
    activity_finished = Signal(bool)
    reversal_finished = Signal(bool)
    evidence_finished = Signal(bool)
    quiz_finished = Signal(bool)
    content_finished = Signal(bool)
    gap_finished = Signal(bool)
    skill_added = Signal(bool)
    exam_finished = Signal(bool)
    detail_shown = Signal(bool)
    practice_finished = Signal(bool)

    def __init__(self, services: Services, store: SettingsStore, paths: AppPaths) -> None:
        super().__init__()
        self.services = services
        self._store = store
        self._paths = paths
        self._ready = False
        self._closing = False
        self._overview: CharacterOverview | None = None
        self._awakening_offered = False
        self.offer_awakening_on_startup = True

        self.setWindowTitle(t("app.title"))
        self.resize(1240, 780)
        self.setMinimumSize(1000, 660)

        root = QWidget(objectName="root")
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 0, 12)
        self.brand = QLabel(t("app.brand"), objectName="brand")
        side.addWidget(self.brand)
        self.nav = QListWidget(objectName="nav")
        side.addWidget(self.nav, 1)
        outer.addWidget(sidebar)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self.dashboard = DashboardPage()
        self.character_page = CharacterPage()
        self.skills_page = SkillsPage()
        self.tracks_page = TracksPage()
        self.reviews_page = ReviewsPage()
        self.disciplines_page = DisciplinesPage()
        self.history_page = HistoryPage()
        self.reevaluation_page = ReevaluationPage()
        self.backup_page = BackupPage()
        self.settings_page = SettingsPage(store.current)
        self.missions_page = MissionsPage("missions")
        self.dungeons_page = MissionsPage("dungeons")
        self.projects_page = ProjectsPage()
        self.courses_page = CoursesPage()
        self.collection_page = CollectionPage()
        self.events_page = EventsPage()
        pages: list[tuple[str, QWidget]] = [
            ("dashboard", self.dashboard),
            ("character", self.character_page),
            ("missions", self.missions_page),
            ("dungeons", self.dungeons_page),
            ("events", self.events_page),
            ("skills", self.skills_page),
            ("tracks", self.tracks_page),
            ("reviews", self.reviews_page),
            ("projects", self.projects_page),
            ("courses", self.courses_page),
            ("collection", self.collection_page),
            ("disciplines", self.disciplines_page),
            ("history", self.history_page),
            ("reevaluation", self.reevaluation_page),
            ("backup", self.backup_page),
            ("settings", self.settings_page),
        ]
        self.page_keys = [key for key, _ in pages]
        for key, widget in pages:
            self.nav.addItem(t(f"nav.{key}"))
            self.stack.addWidget(widget)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        self.progression = ProgressionController(self)
        self.backup = BackupController(self)
        self.learning = LearningController(self)
        self.reevaluation = ReevaluationController(self)
        self.practice = PracticeController(self)

        self.backup_page.create_requested.connect(self.create_backup)
        self.backup_page.restore_requested.connect(self.backup.restore_selected)
        self.backup_page.restore_file_requested.connect(self.backup.restore_from_file)
        self.backup_page.open_folder_requested.connect(self.backup.open_folder)
        self.settings_page.save_requested.connect(self.save_settings)
        self.settings_page.daily_cap_save_requested.connect(self.progression.save_daily_cap)
        self.character_page.awaken_requested.connect(self.start_awakening)
        self.character_page.activity_requested.connect(self.register_activity)
        self.history_page.reverse_requested.connect(self.progression.reverse_activity)
        self.disciplines_page.add_requested.connect(self.progression.add_discipline)
        self.disciplines_page.detail_requested.connect(self.progression.show_discipline_detail)

        self.statusBar().showMessage(t("app.starting"))
        self.backup_page.set_busy(True)
        self._apply_visual_settings(store.current)

    def show_page(self, key: str) -> None:
        self.nav.setCurrentRow(self.page_keys.index(key))

    # atalhos públicos (usados pelas páginas e pelos testes)
    def start_awakening(self) -> None:
        self.progression.start_awakening()

    def register_activity(self) -> None:
        self.progression.register_activity()

    def create_backup(self) -> None:
        self.backup.create_backup()

    def save_daily_cap(self, value: int) -> None:
        self.progression.save_daily_cap(value)

    # ------------------------------------------------------------ inicialização
    def _call(self, future, ok, fail) -> None:  # noqa: ANN001
        """Entrega o resultado na thread da GUI, exceto depois que a janela fechou."""
        def deliver(value) -> None:  # noqa: ANN001
            if not self._closing:
                ok(value)

        def deliver_error(exc: BaseException) -> None:
            if not self._closing:
                fail(exc)

        call_async(future, deliver, deliver_error)

    def closeEvent(self, event) -> None:  # noqa: ANN001, N802
        # Resultados que chegarem depois disto são descartados: o banco pode já estar fechado.
        self._closing = True
        super().closeEvent(event)

    def start(self) -> None:
        self.statusBar().showMessage(t("app.starting"))
        self.backup_page.set_busy(True)
        self._call(self.services.system.startup(), self._on_startup_ok, self._on_startup_error)

    def _on_startup_ok(self, report: StartupReport) -> None:
        self._ready = True
        if report.created_database:
            message = t("app.db_created")
        elif report.applied_migrations:
            message = t("app.db_migrated", version=report.schema_version)
        else:
            message = t("app.ready")
        self.statusBar().showMessage(message, 8000)
        self.backup_page.set_busy(False)
        self.refresh()
        self.startup_finished.emit(True)

    def _on_startup_error(self, exc: BaseException) -> None:
        log.error("Falha na inicialização", exc_info=exc)
        self.backup_page.set_busy(False)
        if isinstance(exc, DatabaseCorruptError):
            if self._confirm(t("error.corrupt_title"), t("error.corrupt_ask_restore", detail=str(exc))):
                path = self._pick_backup_file()
                if path is not None:
                    self.backup.run_restore(path, then_startup=True)
                    return
        self._show_error(t("error.startup_failed", detail=self._describe(exc)))
        self.startup_finished.emit(False)

    # ------------------------------------------------------------------ dados
    def refresh(self) -> None:
        if self._closing:
            return
        self.progression.refresh()
        self.learning.refresh()
        self.reevaluation.refresh()
        self.practice.refresh()
        system = self.services.system
        self._call(system.status(), self.dashboard.show_status, self._on_background_error)
        self._call(system.recent_events(), self.dashboard.show_events, self._on_background_error)
        # Último da fila: quando chega, todos os anteriores já foram entregues.
        self._call(system.list_backups(), self._on_backups_listed, self._on_background_error)

    def _on_backups_listed(self, listings: list) -> None:
        self.backup_page.show_backups(listings)
        self.refreshed.emit()

    def _on_background_error(self, exc: BaseException) -> None:
        log.error("Operação em segundo plano falhou", exc_info=exc)
        self.statusBar().showMessage(self._describe(exc), 10000)

    # ---------------------------------------------------------- configurações
    def save_settings(self, settings: Settings) -> None:
        try:
            self._store.save(settings)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        self._apply_visual_settings(settings)
        self.statusBar().showMessage(t("settings.saved"), 5000)

    def _apply_visual_settings(self, settings: Settings) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(build_qss(settings))
        if settings.reduce_effects:
            self.brand.setGraphicsEffect(None)
        else:
            glow = QGraphicsDropShadowEffect(self.brand)
            glow.setColor(QColor(TOKENS.accent))
            glow.setBlurRadius(18)
            glow.setOffset(0, 0)
            self.brand.setGraphicsEffect(glow)

    # ------------------------------------------------------------- ganchos de diálogo
    def _describe(self, exc: BaseException) -> str:
        if isinstance(exc, HunterError):
            return str(exc)
        return t("error.unexpected", log=str(self._paths.logs / LOG_FILE_NAME))

    @staticmethod
    def _exec(dialog: QDialog) -> bool:
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _ask_awakening(self, catalog: Catalog, initial_name: str) -> AwakeningInput | None:
        dialog = AwakeningDialog(catalog, initial_name, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_activity(self, rules: list[RewardRule], catalog: Catalog, overview: CharacterOverview) -> ActivityInput | None:
        dialog = ActivityDialog(rules, catalog, overview, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_reversal_reason(self, title: str) -> str | None:
        return self._ask_text(t("history.reverse_title"), t("history.reverse_prompt", title=title))

    def _ask_text(self, title: str, prompt: str) -> str | None:
        text, ok = QInputDialog.getText(self, title, prompt, QLineEdit.EchoMode.Normal)
        return text if ok and text.strip() else None

    def _ask_new_discipline(self, areas: list[Area]) -> tuple[int, str] | None:
        dialog = DisciplineDialog(areas, self)
        return dialog.result_value() if self._exec(dialog) else None

    def _ask_evidence(self, skill: SkillRow, today: date) -> EvidenceInput | None:
        dialog = EvidenceDialog(skill, today, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_new_skill(self, disciplines: list[Discipline], skills: list[SkillRow], discipline_id: int | None) -> SkillInput | None:
        dialog = SkillDialog(disciplines, skills, discipline_id, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_question(self, skill: SkillRow) -> QuestionInput | None:
        dialog = QuestionDialog(skill, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_track(self, disciplines: list[Discipline]) -> TrackInput | None:
        dialog = TrackDialog(disciplines, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_content(
        self, tracks: list[TrackRow], disciplines: list[Discipline], skills: list[SkillRow], track_id: int | None
    ) -> ContentInput | None:
        dialog = ContentDialog(tracks, disciplines, skills, track_id, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_gap(self, disciplines: list[Discipline], skills: list[SkillRow]) -> GapInput | None:
        dialog = GapDialog(disciplines, skills, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_quiz(self, plan: QuizPlan) -> dict[int, int] | None:
        dialog = QuizDialog(plan.title, plan.questions, self)
        return dialog.answers() if self._exec(dialog) else None

    def _ask_exam(self, plan: ExamPlan) -> ExamSubmission | None:
        dialog = ExamDialog(plan, self)
        return dialog.submission() if self._exec(dialog) else None

    def _ask_completion(self, detail: MissionDetail) -> CompletionInput | None:
        dialog = CompletionDialog(detail, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_mission(self, disciplines: list[Discipline]) -> MissionInput | None:
        dialog = MissionDialog(disciplines, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_project(self, skills: list[SkillRow], existing: ProjectView | None) -> ProjectInput | None:
        dialog = ProjectDialog(skills, existing, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_delivery(self, name: str) -> tuple[str, tuple[Path, ...]] | None:
        dialog = DeliveryDialog(name, self)
        return dialog.result_value() if self._exec(dialog) else None

    def _ask_course(
        self, disciplines: list[Discipline], skills: list[SkillRow], today: date, existing: CourseView | None
    ) -> CourseInput | None:
        dialog = CourseDialog(disciplines, skills, today, existing, self)
        return dialog.result_input() if self._exec(dialog) else None

    def _pick_files(self) -> list[Path]:
        names, _ = QFileDialog.getOpenFileNames(self, t("files.pick"))
        return [Path(n) for n in names]

    def _show_feedback(self, title: str, summary: list[str], feedback: tuple[AnswerFeedback, ...]) -> None:
        FeedbackDialog(title, summary, feedback, self).exec()

    def _show_discipline_detail(self, detail: DisciplineDetail) -> None:
        DisciplineDetailDialog(detail, self).exec()

    def _show_system_message(self, title: str, lines: list[str]) -> None:
        SystemMessageDialog(title, lines, self).exec()

    def _open_url(self, url: str) -> None:
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def _confirm(self, title: str, text: str) -> bool:
        answer = QMessageBox.question(
            self, title, text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _pick_backup_file(self) -> Path | None:
        name, _ = QFileDialog.getOpenFileName(
            self, t("backup.pick_file"), str(self._paths.backups), t("backup.file_filter")
        )
        return Path(name) if name else None

    def _show_error(self, text: str) -> None:
        QMessageBox.critical(self, t("error.title"), text)

    def _show_info(self, text: str) -> None:
        QMessageBox.information(self, t("app.title"), text)

