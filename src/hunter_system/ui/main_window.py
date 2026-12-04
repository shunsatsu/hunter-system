"""Janela principal: navegação lateral + páginas.

A janela só conversa com os serviços (que devolvem Futures) e exibe resultados.
Diálogos ficam em métodos próprios (_confirm, _ask_*, _show_*) para que os testes
possam substituí-los sem abrir janelas modais.
"""

from __future__ import annotations

import logging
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
from hunter_system.domain.attributes import BY_CODE as ATTRIBUTE_DEFS
from hunter_system.errors import DatabaseCorruptError, HunterError
from hunter_system.i18n import t
from hunter_system.persistence.backup import BackupInfo, RestoreReport
from hunter_system.persistence.progression_repo import Area, Discipline, RewardRule
from hunter_system.services.progression_service import (
    HISTORY_LIMIT,
    ActivityInput,
    ActivityResult,
    AwakeningInput,
    AwakeningResult,
    Catalog,
    CharacterOverview,
    ProgressionService,
    ReversalResult,
)
from hunter_system.services.system_service import StartupReport, SystemService
from hunter_system.ui.async_bridge import call_async
from hunter_system.ui.dialogs.activity_dialog import ActivityDialog
from hunter_system.ui.dialogs.awakening_dialog import AwakeningDialog
from hunter_system.ui.dialogs.discipline_dialog import DisciplineDialog
from hunter_system.ui.dialogs.system_message import SystemMessageDialog
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.backup_page import BackupPage
from hunter_system.ui.pages.character_page import CharacterPage
from hunter_system.ui.pages.common import PlaceholderPage
from hunter_system.ui.pages.dashboard import DashboardPage
from hunter_system.ui.pages.disciplines_page import DisciplinesPage
from hunter_system.ui.pages.history_page import HistoryPage
from hunter_system.ui.pages.reevaluation_page import ReevaluationPage
from hunter_system.ui.pages.settings_page import SettingsPage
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

    def __init__(
        self,
        service: SystemService,
        progression: ProgressionService,
        store: SettingsStore,
        paths: AppPaths,
    ) -> None:
        super().__init__()
        self._service = service
        self._progression = progression
        self._store = store
        self._paths = paths
        self._ready = False
        self._overview: CharacterOverview | None = None
        self._awakening_offered = False
        self.offer_awakening_on_startup = True

        self.setWindowTitle(t("app.title"))
        self.resize(1180, 760)
        self.setMinimumSize(960, 640)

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
        self.disciplines_page = DisciplinesPage()
        self.history_page = HistoryPage()
        self.reevaluation_page = ReevaluationPage()
        self.backup_page = BackupPage()
        self.settings_page = SettingsPage(store.current)
        pages: list[tuple[str, QWidget]] = [
            ("dashboard", self.dashboard),
            ("character", self.character_page),
            ("missions", self._placeholder("missions", 4)),
            ("skills", self._placeholder("skills", 3)),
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

        self.backup_page.create_requested.connect(self.create_backup)
        self.backup_page.restore_requested.connect(self._restore_selected)
        self.backup_page.restore_file_requested.connect(self._restore_from_file)
        self.backup_page.open_folder_requested.connect(self._open_backup_folder)
        self.settings_page.save_requested.connect(self.save_settings)
        self.settings_page.daily_cap_save_requested.connect(self.save_daily_cap)
        self.character_page.awaken_requested.connect(self.start_awakening)
        self.character_page.activity_requested.connect(self.register_activity)
        self.history_page.reverse_requested.connect(self.reverse_activity)
        self.disciplines_page.add_requested.connect(self.add_discipline)

        self.statusBar().showMessage(t("app.starting"))
        self.backup_page.set_busy(True)
        self._apply_visual_settings(store.current)

    def show_page(self, key: str) -> None:
        self.nav.setCurrentRow(self.page_keys.index(key))

    # ------------------------------------------------------------ inicialização
    def start(self) -> None:
        self.statusBar().showMessage(t("app.starting"))
        self.backup_page.set_busy(True)
        call_async(self._service.startup(), self._on_startup_ok, self._on_startup_error)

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
                    self._run_restore(path, then_startup=True)
                    return
        self._show_error(t("error.startup_failed", detail=self._describe(exc)))
        self.startup_finished.emit(False)

    # ------------------------------------------------------------------ dados
    def refresh(self) -> None:
        p = self._progression
        call_async(p.overview(), self._on_overview, self._on_background_error)
        call_async(p.history(HISTORY_LIMIT), lambda h: self.history_page.show_history(h, HISTORY_LIMIT), self._on_background_error)
        call_async(p.disciplines_progress(), self.disciplines_page.show_progress, self._on_background_error)
        call_async(p.rank_status(), self.reevaluation_page.show_status, self._on_background_error)
        call_async(self._service.status(), self.dashboard.show_status, self._on_background_error)
        call_async(self._service.recent_events(), self.dashboard.show_events, self._on_background_error)
        # Último da fila: quando chega, todos os anteriores já foram entregues.
        call_async(self._service.list_backups(), self._on_backups_listed, self._on_background_error)

    def _on_overview(self, overview: CharacterOverview) -> None:
        self._overview = overview
        self.character_page.show_overview(overview)
        self.settings_page.set_daily_cap(overview.daily_cap)
        if not overview.awakened and self.offer_awakening_on_startup and not self._awakening_offered:
            self._awakening_offered = True
            self.show_page("character")
            self.start_awakening()

    def _on_backups_listed(self, listings: list) -> None:
        self.backup_page.show_backups(listings)
        self.refreshed.emit()

    def _on_background_error(self, exc: BaseException) -> None:
        log.error("Operação em segundo plano falhou", exc_info=exc)
        self.statusBar().showMessage(self._describe(exc), 10000)

    # --------------------------------------------------------------- Despertar
    def start_awakening(self) -> None:
        if not self._ready:
            return
        call_async(self._progression.catalog(), self._open_awakening, self._on_background_error)

    def _open_awakening(self, catalog: Catalog) -> None:
        name = self._overview.name if self._overview and self._overview.name else ""
        data = self._ask_awakening(catalog, name)
        if data is None:
            return
        name = data.name.strip()
        call_async(
            self._progression.complete_awakening(data),
            lambda result: self._on_awakening_ok(result, name),
            self._on_awakening_error,
        )

    def _on_awakening_ok(self, result: AwakeningResult, name: str) -> None:
        lines = [t("sys.awakening_welcome", name=name) if result.first_time else t("sys.awakening_again")]
        if result.rank_granted:
            lines.append(t("sys.rank_granted", rank=result.rank_granted))
        self._show_system_message(t("sys.awakening_done"), lines)
        self.refresh()
        self.awakening_finished.emit(True)

    def _on_awakening_error(self, exc: BaseException) -> None:
        log.error("Despertar falhou", exc_info=exc)
        self._show_error(self._describe(exc))
        self.awakening_finished.emit(False)

    # -------------------------------------------------------------- atividades
    def register_activity(self) -> None:
        if not self._ready:
            return
        if self._overview is None or not self._overview.awakened:
            self.start_awakening()
            return
        overview = self._overview

        def with_rules(rules: list[RewardRule]) -> None:
            call_async(
                self._progression.catalog(),
                lambda catalog: self._open_activity(rules, catalog, overview),
                self._on_background_error,
            )

        call_async(self._progression.activity_rules(), with_rules, self._on_background_error)

    def _open_activity(self, rules: list[RewardRule], catalog: Catalog, overview: CharacterOverview) -> None:
        data = self._ask_activity(rules, catalog, overview)
        if data is None:
            return
        call_async(self._progression.register_activity(data), self._on_activity_ok, self._on_activity_error)

    def _on_activity_ok(self, r: ActivityResult) -> None:
        if r.duplicate:
            self._show_system_message(t("sys.activity_done"), [t("sys.duplicate")])
        else:
            lines = [t("sys.xp_line", xp=r.xp_awarded, rule=r.rule_name)]
            if r.capped:
                lines.append(
                    t("sys.capped_partial", xp=r.xp_awarded, full=r.rule_xp) if r.xp_awarded else t("sys.capped_zero")
                )
            for code, pts in r.attribute_gains.items():
                lines.append(t("sys.attribute_line", name=ATTRIBUTE_DEFS[code].name, sign="+" if pts > 0 else "−", points=abs(pts)))
            if r.leveled_up:
                lines.append(t("sys.level_line", before=r.level_before, after=r.level_after))
            if r.discipline_leveled_up:
                lines.append(
                    t(
                        "sys.discipline_level_line",
                        discipline=r.discipline_name,
                        before=r.discipline_level_before,
                        after=r.discipline_level_after,
                    )
                )
            title = t("sys.level_up") if r.leveled_up else t("sys.activity_done")
            self._show_system_message(title, lines)
        self.refresh()
        self.activity_finished.emit(True)

    def _on_activity_error(self, exc: BaseException) -> None:
        log.error("Registro de atividade falhou", exc_info=exc)
        self._show_error(self._describe(exc))
        self.activity_finished.emit(False)

    def reverse_activity(self, activity_uuid: str, title: str) -> None:
        reason = self._ask_reversal_reason(title)
        if reason is None:
            return

        def ok(result: ReversalResult) -> None:
            if result.already_reversed:
                self._show_system_message(t("sys.reversal_done"), [t("sys.reversal_already")])
            else:
                lines = [t("sys.reversal_xp", xp=result.xp_removed)]
                for code, pts in result.attribute_changes.items():
                    lines.append(t("sys.attribute_line", name=ATTRIBUTE_DEFS[code].name, sign="+" if pts > 0 else "−", points=abs(pts)))
                self._show_system_message(t("sys.reversal_done"), lines)
            self.refresh()
            self.reversal_finished.emit(True)

        def fail(exc: BaseException) -> None:
            log.error("Estorno falhou", exc_info=exc)
            self._show_error(self._describe(exc))
            self.reversal_finished.emit(False)

        call_async(self._progression.reverse_activity(activity_uuid, reason), ok, fail)

    # ------------------------------------------------------------- disciplinas
    def add_discipline(self) -> None:
        def open_dialog(catalog: Catalog) -> None:
            value = self._ask_new_discipline(list(catalog.areas))
            if value is None:
                return
            area_id, name = value

            def ok(d: Discipline) -> None:
                self.statusBar().showMessage(t("disciplines.added", name=d.name), 6000)
                self.refresh()

            call_async(self._progression.add_discipline(area_id, name), ok, lambda e: self._show_error(self._describe(e)))

        call_async(self._progression.catalog(), open_dialog, self._on_background_error)

    def save_daily_cap(self, value: int) -> None:
        def ok(saved: int) -> None:
            label = t("settings.daily_cap_none") if saved == 0 else f"{saved} XP"
            self.statusBar().showMessage(t("settings.daily_cap_saved", value=label), 6000)
            self.refresh()

        call_async(self._progression.set_daily_cap(value), ok, lambda e: self._show_error(self._describe(e)))

    # ----------------------------------------------------------------- backup
    def create_backup(self) -> None:
        if not self._ready:
            return
        self.backup_page.set_busy(True)
        self.statusBar().showMessage(t("backup.working"))
        call_async(self._service.create_backup(), self._on_backup_ok, self._on_backup_error)

    def _on_backup_ok(self, info: BackupInfo) -> None:
        self.backup_page.set_busy(False)
        self.statusBar().showMessage(t("backup.created", name=info.path.name), 8000)
        self.refresh()
        self.backup_finished.emit(True)

    def _on_backup_error(self, exc: BaseException) -> None:
        self.backup_page.set_busy(False)
        log.error("Backup falhou", exc_info=exc)
        self._show_error(self._describe(exc))
        self.backup_finished.emit(False)

    def _restore_selected(self, info: BackupInfo) -> None:
        text = t(
            "backup.confirm_text",
            date=format_datetime(info.created_at),
            schema=info.schema_version,
            attachments=info.attachment_count,
            reason=t(f"backup.reason.{info.reason}"),
        )
        if self._confirm(t("backup.confirm_title"), text):
            self._run_restore(info.path, then_startup=False)

    def _restore_from_file(self) -> None:
        path = self._pick_backup_file()
        if path is None:
            return
        text = t("backup.confirm_text", date=path.name, schema="?", attachments="?", reason="—")
        if self._confirm(t("backup.confirm_title"), text):
            self._run_restore(path, then_startup=False)

    def _run_restore(self, path: Path, *, then_startup: bool) -> None:
        self.backup_page.set_busy(True)
        self.statusBar().showMessage(t("backup.working"))

        def ok(report: RestoreReport) -> None:
            self.backup_page.set_busy(False)
            lines = [t("backup.restored")]
            if report.safety_backup is not None:
                lines.append(t("backup.restored_safety", name=report.safety_backup.name))
            if report.replaced_files_dir is not None:
                lines.append(t("backup.restored_raw", path=str(report.replaced_files_dir)))
            self._show_info("\n\n".join(lines))
            self.restore_finished.emit(True)
            if then_startup:
                self.start()
            else:
                self.refresh()

        def fail(exc: BaseException) -> None:
            self.backup_page.set_busy(False)
            log.error("Restauração falhou", exc_info=exc)
            self._show_error(self._describe(exc))
            self.restore_finished.emit(False)
            if then_startup:
                self.startup_finished.emit(False)

        call_async(self._service.restore(path), ok, fail)

    def _open_backup_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._paths.backups)))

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

    # ------------------------------------------------------------- diálogos
    def _describe(self, exc: BaseException) -> str:
        if isinstance(exc, HunterError):
            return str(exc)
        return t("error.unexpected", log=str(self._paths.logs / LOG_FILE_NAME))

    def _ask_awakening(self, catalog: Catalog, initial_name: str) -> AwakeningInput | None:
        dialog = AwakeningDialog(catalog, initial_name, self)
        return dialog.result_input() if dialog.exec() == QDialog.DialogCode.Accepted else None

    def _ask_activity(
        self, rules: list[RewardRule], catalog: Catalog, overview: CharacterOverview
    ) -> ActivityInput | None:
        dialog = ActivityDialog(rules, catalog, overview, self)
        return dialog.result_input() if dialog.exec() == QDialog.DialogCode.Accepted else None

    def _ask_reversal_reason(self, title: str) -> str | None:
        text, ok = QInputDialog.getText(
            self, t("history.reverse_title"), t("history.reverse_prompt", title=title), QLineEdit.EchoMode.Normal
        )
        return text if ok and text.strip() else None

    def _ask_new_discipline(self, areas: list[Area]) -> tuple[int, str] | None:
        dialog = DisciplineDialog(areas, self)
        return dialog.result_value() if dialog.exec() == QDialog.DialogCode.Accepted else None

    def _show_system_message(self, title: str, lines: list[str]) -> None:
        SystemMessageDialog(title, lines, self).exec()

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

    def _placeholder(self, key: str, phase: int) -> PlaceholderPage:
        return PlaceholderPage(
            t(f"nav.{key}"), t("placeholder.text", phase=phase, description=t(f"placeholder.{key}"))
        )
