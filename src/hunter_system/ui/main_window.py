"""Janela principal: moldura, navegação lateral, páginas e ganchos de diálogo.

A lógica de cada área fica nos controladores (`ui/controllers/`, decisão L10).
Diálogos ficam em métodos próprios (_confirm, _ask_*, _show_*) para que os testes
possam substituí-los sem abrir janelas modais.
"""

from __future__ import annotations

import logging
import time
from dataclasses import replace
from datetime import date
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hunter_system.bootstrap.logging_setup import LOG_FILE_NAME
from hunter_system.bootstrap.paths import AppPaths
from hunter_system.bootstrap.settings import FONT_SCALE_MAX, FONT_SCALE_MIN, Settings, SettingsStore
from hunter_system.errors import DatabaseCorruptError, HunterError
from hunter_system.content.tutorials import Tutorial, tutorial_for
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
from hunter_system.content.labs import Lab
from hunter_system.services.lab_service import LabSubmission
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
from hunter_system.ui.controllers.ai import AIController
from hunter_system.ui.controllers.backup import BackupController
from hunter_system.domain import notifications as notification_rules
from hunter_system.ui.controllers.labs import LabsController
from hunter_system.ui.controllers.learning import LearningController
from hunter_system.ui.controllers.notifications import NotificationController
from hunter_system.ui.controllers.practice import PracticeController
from hunter_system.ui.controllers.progression import ProgressionController
from hunter_system.ui.controllers.reevaluation import ReevaluationController
from hunter_system.ui.controllers.security import SecurityController
from hunter_system.ui.dialogs.activity_dialog import ActivityDialog
from hunter_system.ui.dialogs.ai_dialog import AIConfigDialog, AIConfigResult
from hunter_system.ui.dialogs.awakening_dialog import AwakeningDialog
from hunter_system.ui.dialogs.discipline_detail_dialog import DisciplineDetailDialog
from hunter_system.ui.dialogs.discipline_dialog import DisciplineDialog
from hunter_system.ui.dialogs.exam_dialog import ExamDialog
from hunter_system.ui.dialogs.lab_dialog import LabDialog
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
from hunter_system.ui.dialogs.study_dialog import StudyDialog
from hunter_system.ui.study_view import discipline_html
from hunter_system.ui.dialogs.tutorial_dialog import TutorialDialog
from hunter_system.ui.pages.ai_page import AIPage
from hunter_system.ui.pages.backup_page import BackupPage
from hunter_system.ui.pages.catalog_page import CatalogPage
from hunter_system.ui.pages.character_page import CharacterPage
from hunter_system.ui.pages.collection_page import CollectionPage, EventsPage
from hunter_system.ui.pages.trophies_page import TrophiesPage
from hunter_system.ui.pages.dashboard import DashboardPage
from hunter_system.ui.pages.disciplines_page import DisciplinesPage
from hunter_system.ui.pages.history_page import HistoryPage
from hunter_system.ui.pages.labs_page import LabsPage
from hunter_system.ui.pages.missions_page import MissionsPage
from hunter_system.ui.pages.notifications_page import NotificationsPage
from hunter_system.ui.pages.projects_page import CoursesPage, ProjectsPage
from hunter_system.ui.pages.reevaluation_page import ReevaluationPage
from hunter_system.ui.pages.reviews_page import ReviewsPage
from hunter_system.ui.pages.security_page import SecurityPage
from hunter_system.ui.pages.settings_page import SettingsPage
from hunter_system.ui.pages.skills_page import SkillsPage
from hunter_system.ui.pages.tracks_page import TracksPage
from hunter_system.ui.sound import SoundPlayer
from hunter_system.ui.chrome import (
    RESIZE_MARGIN,
    BackgroundWidget,
    SystemFrame,
    TitleBar,
    cursor_for,
    edges_at,
    install_dialog_chrome,
    start_resize,
)
from hunter_system.ui.theme import build_qss, current_tokens, set_current_tokens, set_ui_scale, tokens_for_settings
from hunter_system.ui.widgets.rpg import rescale
from hunter_system.ui.widgets.notifications import Motion, Presentation, SystemOverlay, ToastHost, typing_ticks

log = logging.getLogger(__name__)

# Navegação agrupada (Fase 5): (grupo, [chaves de página]).
NAV_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("character", ("dashboard", "character", "collection", "trophies", "notifications")),
    ("practice", ("missions", "dungeons", "events", "projects", "courses")),
    ("learning", ("skills", "tracks", "catalog", "reviews", "labs", "disciplines", "reevaluation", "ai")),
    ("system", ("history", "security", "backup", "settings")),
)
BARE_PAGES = frozenset({"dashboard", "character", "missions", "dungeons", "skills", "labs", "trophies"})


class InterfaceSounds(QObject):
    """Filtro da aplicação: clique em controles → "click"; roda do mouse → "scroll"."""

    def __init__(self, play, parent: QObject | None = None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._play = play

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            target = obj
            if isinstance(target, QWidget) and isinstance(target.parent(), QAbstractItemView):
                target = target.parent()  # clique numa linha de lista/tabela chega pelo viewport
            if isinstance(target, (QAbstractButton, QComboBox, QAbstractItemView)) and target.isEnabled():
                self._play("click")
        elif kind == QEvent.Type.Wheel and isinstance(obj, QWidget) and not obj.isWindow():
            self._play("scroll")
        return False


class ZoomFilter(QObject):
    """Ctrl + roda do mouse em qualquer ponto da janela → aumenta/diminui a escala da interface."""

    def __init__(self, window: QWidget, zoom) -> None:  # noqa: ANN001
        super().__init__(window)
        self._window = window
        self._zoom = zoom
        self._acc = 0

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if (event.type() == QEvent.Type.Wheel and isinstance(obj, QWidget)
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier and obj.window() is self._window):
            self._acc += event.angleDelta().y()
            while abs(self._acc) >= 120:
                step = 1 if self._acc > 0 else -1
                self._acc -= 120 * step
                self._zoom(step)
            event.accept()
            return True
        return False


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
    ai_finished = Signal(bool)
    security_finished = Signal(bool)
    lab_finished = Signal(bool)

    def __init__(self, services: Services, store: SettingsStore, paths: AppPaths) -> None:
        super().__init__()
        self.services = services
        self._store = store
        self._paths = paths
        self._ready = False
        self._closing = False
        self._tutorials_ready = False  # tutoriais automáticos só depois da primeira carga de dados
        self._tutorial_dialog: TutorialDialog | None = None
        self._overview: CharacterOverview | None = None
        self._awakening_offered = False
        self.offer_awakening_on_startup = True
        self.sound = SoundPlayer(paths.cache / "sounds")
        self._interface_sounds = InterfaceSounds(lambda name: self._sound_event(name), self)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self._interface_sounds)
            self._zoom_filter = ZoomFilter(self, self.zoom)
            app.installEventFilter(self._zoom_filter)

        self.setWindowTitle(t("app.title"))
        # v0.6.0: janela sem a moldura do Windows; a barra de título é desenhada pelo app.
        self.setWindowFlags(
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowSystemMenuHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )
        self.setMouseTracking(True)
        self.setContentsMargins(RESIZE_MARGIN, RESIZE_MARGIN, RESIZE_MARGIN, RESIZE_MARGIN)
        self.resize(1240, 780)
        self.setMinimumSize(1000, 660)
        self.dialog_chrome = install_dialog_chrome(app) if isinstance(app, QApplication) else None

        root = BackgroundWidget()
        self.background = root
        column = QVBoxLayout(root)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.title_bar = TitleBar(self, t("app.title"))
        column.addWidget(self.title_bar)
        body = QWidget(objectName="content")
        column.addWidget(body, 1)
        outer = QHBoxLayout(body)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        sidebar = QFrame(objectName="sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 0, 12)
        self.brand = QLabel(t("app.brand"), objectName="brand")
        side.addWidget(self.brand)
        self.nav = QListWidget(objectName="nav")
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        side.addWidget(self.nav, 1)
        self.tutorial_btn = QPushButton(t("tutorial.button"), objectName="bell")
        self.tutorial_btn.setToolTip(t("tutorial.button_tip"))
        side.addWidget(self.tutorial_btn)
        self.bell = QPushButton(objectName="bell")
        self.bell.setToolTip(t("notifications.bell_tip"))
        side.addWidget(self.bell)
        outer.addWidget(sidebar)
        self.stack = QStackedWidget(objectName="stack")
        self.frame = SystemFrame(self.stack)
        root.quiet = self.frame
        frame_box = QVBoxLayout()
        frame_box.setContentsMargins(14, 10, 14, 12)
        frame_box.addWidget(self.frame)
        outer.addLayout(frame_box, 1)
        self.setCentralWidget(root)

        self.dashboard = DashboardPage()
        self.character_page = CharacterPage()
        self.skills_page = SkillsPage()
        self.tracks_page = TracksPage()
        self.catalog_page = CatalogPage()
        self.reviews_page = ReviewsPage()
        self.labs_page = LabsPage()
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
        self.trophies_page = TrophiesPage()
        self.events_page = EventsPage()
        self.notifications_page = NotificationsPage()
        self.ai_page = AIPage()
        self.security_page = SecurityPage()
        widgets: dict[str, QWidget] = {
            "dashboard": self.dashboard, "character": self.character_page, "collection": self.collection_page,
            "trophies": self.trophies_page,
            "notifications": self.notifications_page, "missions": self.missions_page,
            "dungeons": self.dungeons_page, "events": self.events_page, "projects": self.projects_page,
            "courses": self.courses_page, "skills": self.skills_page, "tracks": self.tracks_page,
            "catalog": self.catalog_page,
            "reviews": self.reviews_page, "labs": self.labs_page, "disciplines": self.disciplines_page,
            "reevaluation": self.reevaluation_page, "ai": self.ai_page, "history": self.history_page, "security": self.security_page, "backup": self.backup_page,
            "settings": self._scrolled(self.settings_page),
        }
        self.page_keys: list[str] = []
        for group, keys in NAV_GROUPS:
            header = QListWidgetItem(t(f"nav.group.{group}").upper())
            header.setFlags(Qt.ItemFlag.NoItemFlags)
            self.nav.addItem(header)
            for key in keys:
                item = QListWidgetItem(t(f"nav.{key}"))
                item.setData(Qt.ItemDataRole.UserRole, key)
                self.nav.addItem(item)
                self.page_keys.append(key)
                self.stack.addWidget(widgets[key])
        self.nav.currentItemChanged.connect(self._on_nav)
        self.show_page("dashboard")

        # Notificações: área central (importantes) e avisos discretos (comuns).
        self.overlay = SystemOverlay(root, t("overlay.header"))
        self._last_sound: tuple[str, float] | None = None
        self.toasts = ToastHost(root)
        self.toasts.opened.connect(lambda: self.show_page("notifications"))
        self.bell.clicked.connect(lambda: self.show_page("notifications"))
        self.tutorial_btn.clicked.connect(lambda: self.show_tutorial())
        self.refreshed.connect(self._on_first_refresh)
        self._set_unread(0)
        self._install_shortcuts()

        self.progression = ProgressionController(self)
        self.backup = BackupController(self)
        self.learning = LearningController(self)
        self.reevaluation = ReevaluationController(self)
        self.practice = PracticeController(self)
        self.labs = LabsController(self)
        # Portais do Painel: ENTRAR abre o laboratório direto ou a dungeon na página dela
        self.dashboard.lab_requested.connect(self.labs.start)
        self.dashboard.mission_requested.connect(self._open_dungeon)
        self.notifications = NotificationController(self)
        self.ai = AIController(self)
        self.ai_page.configure_requested.connect(self.ai.configure)
        self.ai_page.test_requested.connect(self.ai.test)
        self.ai_page.disconnect_requested.connect(self.ai.disconnect)
        self.ai_page.ask_requested.connect(self.ai.ask)
        self.ai_page.import_requested.connect(self.ai.import_quiz)
        self.ai_page.dismiss_requested.connect(self.ai.dismiss)
        self.security = SecurityController(self)
        sp = self.security_page
        sp.integrity_requested.connect(self.security.check_integrity)
        sp.drill_requested.connect(self.security.tamper_drill)
        sp.audit_requested.connect(self.security.load_audit)
        sp.audit_export_requested.connect(self.security.export_audit)
        sp.backups_verify_requested.connect(self.security.verify_backups)
        sp.backup_export_requested.connect(self.security.export_backup)
        sp.recover_requested.connect(self.security.recover)
        sp.review_requested.connect(self.security.review)
        sp.review_action_requested.connect(self.security.review_action)

        self.backup_page.create_requested.connect(self.create_backup)
        self.backup_page.restore_requested.connect(self.backup.restore_selected)
        self.backup_page.restore_file_requested.connect(self.backup.restore_from_file)
        self.backup_page.open_folder_requested.connect(self.backup.open_folder)
        self.settings_page.save_requested.connect(self.save_settings)
        self.settings_page.tutorials_reset_requested.connect(self.reset_tutorials)
        self.settings_page.sound_test_requested.connect(self.test_sound)
        self.settings_page.sounds_folder_requested.connect(self.pick_sounds_folder)
        self.settings_page.daily_cap_save_requested.connect(self.progression.save_daily_cap)
        self.character_page.awaken_requested.connect(self.start_awakening)
        self.character_page.activity_requested.connect(self.register_activity)
        self.history_page.reverse_requested.connect(self.progression.reverse_activity)
        self.disciplines_page.add_requested.connect(self.progression.add_discipline)
        self.disciplines_page.detail_requested.connect(self.progression.show_discipline_detail)
        self.disciplines_page.study_requested.connect(self.show_discipline_study)

        self.statusBar().showMessage(t("app.starting"))
        self.backup_page.set_busy(True)
        self._apply_visual_settings(store.current)

    @staticmethod
    def _scrolled(page: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(page)
        return area

    def show_page(self, key: str) -> None:
        for row in range(self.nav.count()):
            if self.nav.item(row).data(Qt.ItemDataRole.UserRole) == key:
                self.nav.setCurrentRow(row)
                return
        raise KeyError(key)

    def _open_dungeon(self, key: str) -> None:
        self.show_page("dungeons")
        self.dungeons_page.select_key(key)

    def current_page_key(self) -> str:
        return self.page_keys[self.stack.currentIndex()]

    def _on_nav(self, item: QListWidgetItem | None, _previous: QListWidgetItem | None = None) -> None:
        key = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if key is None:
            return
        widget = self.stack.widget(self.page_keys.index(key))
        self.stack.setCurrentWidget(widget)
        self.frame.set_title(t(f"nav.{key}"))
        # v0.8.0: Painel e Personagem desenham as próprias janelas do Sistema (modelo A3)
        self.frame.set_bare(key in BARE_PAGES)
        if key == "notifications" and self._ready:
            self.notifications.refresh()
        self._maybe_tutorial(key)
        if key == "security" and self._ready:
            self.security.load_audit()
            self.security.review()
        if self._motion().animate and not self._store.current.reduce_effects:
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", widget)
            anim.setDuration(160)
            anim.setStartValue(0.35)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            # Remove o efeito no fim: efeitos permanentes deixam o desenho mais lento.
            anim.finished.connect(lambda: widget.setGraphicsEffect(None))
            anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _install_shortcuts(self) -> None:
        """Ctrl+1…Ctrl+9: primeiras páginas; Ctrl+Shift+N: notificações; F5: atualizar; Esc: fecha o aviso central."""
        for i, key in enumerate(self.page_keys[:9], start=1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, activated=lambda k=key: self.show_page(k))
        QShortcut(QKeySequence("Ctrl+Shift+N"), self, activated=lambda: self.show_page("notifications"))
        QShortcut(QKeySequence("F5"), self, activated=self.refresh)
        QShortcut(QKeySequence("F1"), self, activated=lambda: self.show_tutorial())
        QShortcut(QKeySequence("Escape"), self, activated=self.overlay.dismiss)
        # v0.8.0: zoom da interface
        for seq, step in (("Ctrl+=", 1), ("Ctrl++", 1), ("Ctrl+-", -1), ("Ctrl+0", 0)):
            QShortcut(QKeySequence(seq), self, activated=lambda s=step: self.zoom(s))

    def _motion(self) -> Motion:
        s = self._store.current
        return Motion(animate=s.animations_enabled, reduce_effects=s.reduce_effects)

    def notify(self, kind: str, title: str, lines=(), **kw) -> None:  # noqa: ANN001, ANN003
        self.notifications.notify(kind, title, lines, **kw)

    def _set_unread(self, count: int) -> None:
        self.bell.setText(t("notifications.bell", count=count) if count else t("notifications.bell_none"))
        self.bell.setProperty("unread", "true" if count else "false")
        self.bell.style().unpolish(self.bell)
        self.bell.style().polish(self.bell)
        self.dashboard.show_unread(count)

    def _on_profile(self, profile) -> None:  # noqa: ANN001 — Profile (Fase 4)
        # v0.6.0: a cor do app vem só das Configurações (temas da coleção não mudam mais a cor).
        self.character_page.show_profile(profile)
        self.dashboard.show_profile(profile)

    # ------------------------------------------------------------ janela sem moldura
    def changeEvent(self, event) -> None:  # noqa: ANN001, N802
        if event.type() == QEvent.Type.WindowStateChange:
            full = self.isMaximized() or self.isFullScreen()
            # borda fininha para redimensionar (some quando maximizada)
            m = 0 if full else RESIZE_MARGIN
            self.setContentsMargins(m, m, m, m)
            self.title_bar.sync()
        super().changeEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001, N802
        shape = None if self.isMaximized() else cursor_for(edges_at(self, event.position().toPoint()))
        if shape is None:
            self.unsetCursor()
        else:
            self.setCursor(shape)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001, N802
        if (event.button() == Qt.MouseButton.LeftButton and not self.isMaximized()
                and start_resize(self, edges_at(self, event.position().toPoint()))):
            event.accept()
            return
        super().mousePressEvent(event)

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
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self._interface_sounds)
            app.removeEventFilter(self._zoom_filter)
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
        self.sound.warm_up()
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
        self.labs.refresh()
        self.notifications.refresh()
        self.ai.refresh()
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

    # ---------------------------------------------------------- tutoriais
    def _on_first_refresh(self) -> None:
        if not self._tutorials_ready:
            self._tutorials_ready = True
            self._maybe_tutorial(self.current_page_key())

    def _maybe_tutorial(self, key: str) -> None:
        """Primeira visita a uma tela: mostra o tutorial (se ligado em Configurações)."""
        if not self._tutorials_ready or self._closing:
            return
        current = self._store.current
        tutorial = tutorial_for(key)
        if tutorial is None or not current.tutorials_enabled or key in current.seen_tutorials():
            return
        if QApplication.activeModalWidget() is not None:
            return  # outro diálogo está aberto (ex.: Despertar): mostra na próxima visita
        self._show_tutorial(tutorial)
        self._store_tutorials(current.with_tutorial_seen(key))

    def show_tutorial(self, key: str | None = None) -> None:
        """Botão "Tutorial" / F1: mostra o tutorial da tela, mesmo com os automáticos desligados."""
        tutorial = tutorial_for(key or self.current_page_key())
        if tutorial is not None:
            self._show_tutorial(tutorial)

    def _show_tutorial(self, tutorial: Tutorial) -> None:
        if self._tutorial_dialog is not None:
            self._tutorial_dialog.close()
        dialog = TutorialDialog(tutorial, self._store.current.tutorials_enabled, self)
        dialog.auto_changed.connect(self.set_tutorials_enabled)
        dialog.destroyed.connect(lambda: setattr(self, "_tutorial_dialog", None))
        self._tutorial_dialog = dialog
        dialog.show()

    def set_tutorials_enabled(self, enabled: bool) -> None:
        self._store_tutorials(replace(self._store.current, tutorials_enabled=enabled))
        self.settings_page.set_tutorials_enabled(enabled)

    def reset_tutorials(self) -> None:
        self._store_tutorials(replace(self._store.current, tutorials_seen="", tutorials_enabled=True))
        self.settings_page.set_tutorials_enabled(True)
        self.statusBar().showMessage(t("tutorial.reset_done"), 6000)

    def _store_tutorials(self, settings: Settings) -> None:
        try:
            self._store.save(settings)
        except (OSError, ValueError) as exc:
            log.warning("Não foi possível salvar o estado dos tutoriais: %s", exc)

    # ---------------------------------------------------------- zoom (v0.8.0)
    def zoom(self, step: int) -> int:
        """step +1/-1: ±10% na escala da interface; 0 volta a 100%. Salva e aplica na hora."""
        current = self._store.current
        value = 100 if step == 0 else current.font_scale + 10 * step
        value = max(FONT_SCALE_MIN, min(FONT_SCALE_MAX, value))
        if value != current.font_scale:
            settings = replace(current, font_scale=value)
            try:
                self._store.save(settings)
            except (OSError, ValueError) as exc:
                log.warning("Não foi possível salvar a escala da interface: %s", exc)
            self._apply_visual_settings(settings)
            self.settings_page.font_scale.setValue(value)
        self.statusBar().showMessage(t("zoom.changed", value=value), 2500)
        return value

    # ---------------------------------------------------------- configurações
    def save_settings(self, settings: Settings) -> None:
        # a lista de tutoriais já vistos não aparece no formulário: mantém a atual
        settings = replace(settings, tutorials_seen=self._store.current.tutorials_seen)
        try:
            self._store.save(settings)
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            return
        self._apply_visual_settings(settings)
        self.statusBar().showMessage(t("settings.saved"), 5000)

    def _apply_visual_settings(self, settings: Settings) -> None:
        tokens = tokens_for_settings(settings)
        set_current_tokens(tokens)
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(build_qss(settings, tokens))
        animate = settings.animations_enabled and not settings.reduce_effects
        self.character_page.animate = animate
        self.background.configure(settings.background, tokens, animate)
        set_ui_scale(settings.font_scale / 100)
        for frame in self.findChildren(SystemFrame):  # moldura principal + janelas RPG das páginas
            frame.configure(settings.border_style, settings.animations_enabled, settings.reduce_effects)
            frame.updateGeometry()
        rescale(self)
        self.dashboard.rescaled()
        for page in (self.missions_page, self.dungeons_page):
            page.rescaled()
        if self.dialog_chrome is not None:
            self.dialog_chrome.configure(settings.border_style, settings.animations_enabled, settings.reduce_effects)
        self.update()
        self.sound.configure(enabled=settings.sounds_enabled, volume=settings.sound_volume,
                             interface=settings.sound_interface, typing=settings.sound_typing,
                             custom_folder=settings.sounds_folder)
        if settings.reduce_effects:
            self.brand.setGraphicsEffect(None)
        else:
            glow = QGraphicsDropShadowEffect(self.brand)
            glow.setColor(QColor(tokens.accent))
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
        self, disciplines: list[Discipline], skills: list[SkillRow], today: date, existing: CourseView | None,
        prefill: CourseInput | None = None,
    ) -> CourseInput | None:
        dialog = CourseDialog(disciplines, skills, today, existing, self, prefill=prefill)
        return dialog.result_input() if self._exec(dialog) else None

    def _ask_ai_config(self, config, has_key: bool) -> AIConfigResult | None:  # noqa: ANN001
        dialog = AIConfigDialog(config, has_key, self)
        return dialog.result_value() if self._exec(dialog) else None

    def _pick_save_file(self, title: str, default: str, file_filter: str) -> Path | None:
        name, _ = QFileDialog.getSaveFileName(self, title, default, file_filter)
        return Path(name) if name else None

    def _pick_folder(self, title: str) -> Path | None:
        name = QFileDialog.getExistingDirectory(self, title)
        return Path(name) if name else None

    def _pick_files(self) -> list[Path]:
        names, _ = QFileDialog.getOpenFileNames(self, t("files.pick"))
        return [Path(n) for n in names]

    def _show_feedback(self, title: str, summary: list[str], feedback: tuple[AnswerFeedback, ...]) -> None:
        FeedbackDialog(title, summary, feedback, self).exec()

    def _show_study(self, title: str, html: str) -> None:
        StudyDialog(title, html, self._open_url, self).exec()

    def _show_discipline_detail(self, detail: DisciplineDetail) -> None:
        DisciplineDetailDialog(detail, self, on_study=self._show_study).exec()

    def _ask_lab(self, lab: Lab, draft: LabSubmission | None) -> LabSubmission | None:
        dialog = LabDialog(lab, draft, self)
        return dialog.submission() if self._exec(dialog) else None

    def _show_lab_result(self, title: str, html: str) -> None:
        dialog = StudyDialog(title, html, self._open_url, self)
        dialog.setWindowTitle(t("labs.result_title", title=title))
        dialog.exec()

    def set_labs_due(self, count: int) -> None:
        """Mostra no menu quantos laboratórios estão com revisão vencida."""
        for row in range(self.nav.count()):
            item = self.nav.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == "labs":
                item.setText(t("nav.labs_due", count=count) if count else t("nav.labs"))

    def show_discipline_study(self, code: str, name: str) -> None:
        self._show_study(name, discipline_html(name, code))

    def _sound_event(self, name: str | None) -> None:
        """Gancho único dos efeitos sonoros (os testes registram em vez de tocar)."""
        if name and not self._closing and self.sound.play(name):
            self._last_sound = (name, time.monotonic())

    def pick_sounds_folder(self) -> None:
        folder = self._pick_folder(t("settings.sounds_folder_title"))
        if folder is not None:
            self.settings_page.set_sounds_folder(str(folder))

    def test_sound(self, volume: int) -> None:
        """Botão "Testar som": toca o som de subir de nível no volume escolhido (mesmo desligado)."""
        current = self.sound.volume
        self.sound.volume = volume
        try:
            if not self.sound.play("level_up", force=True):
                self.statusBar().showMessage(t("settings.sound_unavailable"), 6000)
        finally:
            self.sound.volume = current

    def _presentation(self, title: str, lines: list[str], kind: str, seconds: float) -> Presentation:
        d = notification_rules.kind_def(kind)
        tokens = current_tokens()
        return Presentation(d.icon, title, tuple(lines), getattr(tokens, d.accent, tokens.accent), seconds)

    def _show_system_message(self, title: str, lines: list[str], kind: str = "result") -> None:
        """Mensagem importante: ocupa a área central por alguns segundos (não bloqueia)."""
        seconds = notification_rules.central_seconds(len(lines))
        idle = self.overlay.current is None
        motion = self._motion()
        self.overlay.present(self._presentation(title, lines, kind, seconds), motion, t("overlay.hint"))
        # Digitação com som (se ligada): uma batida por letra, alinhada ao texto que o aviso digita.
        last = self._last_sound
        if idle and motion.animate and not motion.reduce_effects and last and time.monotonic() - last[1] < 0.3:
            parts = [t("overlay.header"), title.upper(), "\n".join(lines)]
            self.sound.add_typing(last[0], typing_ticks(parts), last[1])

    def _show_toast(self, title: str, lines: list[str], kind: str = "result") -> None:
        """Mensagem comum: aviso discreto no canto."""
        seconds = float(self._store.current.toast_seconds)
        self.toasts.push(self._presentation(title, lines, kind, seconds), self._motion())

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

