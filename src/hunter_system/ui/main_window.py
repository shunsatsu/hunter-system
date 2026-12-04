"""Janela principal: navegação lateral + páginas.

A janela só conversa com o SystemService (que devolve Futures) e exibe resultados.
Diálogos ficam em métodos próprios (_confirm, _pick_backup_file, _show_*) para que os
testes possam substituí-los.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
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
from hunter_system.persistence.backup import BackupInfo, RestoreReport
from hunter_system.services.system_service import StartupReport, SystemService
from hunter_system.ui.async_bridge import call_async
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.backup_page import BackupPage
from hunter_system.ui.pages.common import PlaceholderPage
from hunter_system.ui.pages.dashboard import DashboardPage
from hunter_system.ui.pages.settings_page import SettingsPage
from hunter_system.ui.theme import TOKENS, build_qss

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    startup_finished = Signal(bool)
    refreshed = Signal()
    backup_finished = Signal(bool)
    restore_finished = Signal(bool)

    def __init__(self, service: SystemService, store: SettingsStore, paths: AppPaths) -> None:
        super().__init__()
        self._service = service
        self._store = store
        self._paths = paths
        self._ready = False

        self.setWindowTitle(t("app.title"))
        self.resize(1100, 700)
        self.setMinimumSize(900, 600)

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
        self.backup_page = BackupPage()
        self.settings_page = SettingsPage(store.current)
        pages: list[tuple[str, QWidget]] = [
            ("dashboard", self.dashboard),
            ("character", self._placeholder("character", 2)),
            ("missions", self._placeholder("missions", 4)),
            ("skills", self._placeholder("skills", 3)),
            ("disciplines", self._placeholder("disciplines", 3)),
            ("history", self._placeholder("history", 2)),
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

        self.statusBar().showMessage(t("app.starting"))
        self.backup_page.set_busy(True)
        self._apply_visual_settings(store.current)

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
        call_async(self._service.status(), self.dashboard.show_status, self._on_background_error)
        call_async(self._service.recent_events(), self.dashboard.show_events, self._on_background_error)
        call_async(self._service.list_backups(), self._on_backups_listed, self._on_background_error)

    def _on_backups_listed(self, listings: list) -> None:
        self.backup_page.show_backups(listings)
        self.refreshed.emit()

    def _on_background_error(self, exc: BaseException) -> None:
        log.error("Operação em segundo plano falhou", exc_info=exc)
        self.statusBar().showMessage(self._describe(exc), 10000)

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
        text = t(
            "backup.confirm_text", date=path.name, schema="?", attachments="?", reason="—"
        )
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
