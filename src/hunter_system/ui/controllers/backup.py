"""Backup e restauração."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from hunter_system.i18n import t
from hunter_system.persistence.backup import BackupInfo, RestoreReport
from hunter_system.ui.controllers.base import Controller
from hunter_system.ui.formatting import format_datetime

log = logging.getLogger(__name__)


class BackupController(Controller):
    def create_backup(self) -> None:
        w = self.w
        if not w._ready:
            return
        w.backup_page.set_busy(True)
        w.statusBar().showMessage(t("backup.working"))

        def ok(info: BackupInfo) -> None:
            w.backup_page.set_busy(False)
            w.statusBar().showMessage(t("backup.created", name=info.path.name), 8000)
            w.refresh()
            w.backup_finished.emit(True)

        def fail(exc: BaseException) -> None:
            w.backup_page.set_busy(False)
            self.failure("Backup", w.backup_finished)(exc)

        self.run(w.services.system.create_backup(), ok, fail)

    def restore_selected(self, info: BackupInfo) -> None:
        text = t(
            "backup.confirm_text",
            date=format_datetime(info.created_at),
            schema=info.schema_version,
            attachments=info.attachment_count,
            reason=t(f"backup.reason.{info.reason}"),
        )
        if self.w._confirm(t("backup.confirm_title"), text):
            self.run_restore(info.path, then_startup=False)

    def restore_from_file(self) -> None:
        path = self.w._pick_backup_file()
        if path is None:
            return
        text = t("backup.confirm_text", date=path.name, schema="?", attachments="?", reason="—")
        if self.w._confirm(t("backup.confirm_title"), text):
            self.run_restore(path, then_startup=False)

    def run_restore(self, path: Path, *, then_startup: bool) -> None:
        w = self.w
        w.backup_page.set_busy(True)
        w.statusBar().showMessage(t("backup.working"))

        def ok(report: RestoreReport) -> None:
            w.backup_page.set_busy(False)
            lines = [t("backup.restored")]
            if report.safety_backup is not None:
                lines.append(t("backup.restored_safety", name=report.safety_backup.name))
            if report.replaced_files_dir is not None:
                lines.append(t("backup.restored_raw", path=str(report.replaced_files_dir)))
            w._show_info("\n\n".join(lines))
            w.restore_finished.emit(True)
            if then_startup:
                w.start()
            else:
                w.refresh()

        def fail(exc: BaseException) -> None:
            w.backup_page.set_busy(False)
            self.failure("Restauração", w.restore_finished)(exc)
            if then_startup:
                w.startup_finished.emit(False)

        self.run(w.services.system.restore(path), ok, fail)

    def open_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.w._paths.backups)))
