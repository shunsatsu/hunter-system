from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.persistence.backup import BackupInfo, BackupListing
from hunter_system.ui.formatting import format_datetime, format_size
from hunter_system.ui.pages.common import page_header

_COLUMNS = ("date", "reason", "schema", "size", "status")


class BackupPage(QWidget):
    create_requested = Signal()
    restore_requested = Signal(object)  # BackupInfo
    restore_file_requested = Signal()
    open_folder_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        page_header(layout, t("backup.title"), t("backup.subtitle"))

        buttons = QHBoxLayout()
        self.create_btn = QPushButton(t("backup.create"), objectName="primary")
        self.restore_btn = QPushButton(t("backup.restore"))
        self.restore_file_btn = QPushButton(t("backup.restore_file"))
        self.folder_btn = QPushButton(t("backup.open_folder"))
        for b in (self.create_btn, self.restore_btn, self.restore_file_btn, self.folder_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setHorizontalHeaderLabels([t(f"backup.col.{c}") for c in _COLUMNS])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        layout.addWidget(self.table, 1)

        self.create_btn.clicked.connect(self.create_requested)
        self.restore_btn.clicked.connect(self._emit_restore)
        self.restore_file_btn.clicked.connect(self.restore_file_requested)
        self.folder_btn.clicked.connect(self.open_folder_requested)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self._busy = False
        self._update_buttons()

    def show_backups(self, listings: list[BackupListing]) -> None:
        self.table.setRowCount(0)
        for item in listings:
            row = self.table.rowCount()
            self.table.insertRow(row)
            info = item.info
            if info is not None:
                cells = (
                    format_datetime(info.created_at),
                    t(f"backup.reason.{info.reason}"),
                    f"v{info.schema_version}",
                    format_size(info.size_bytes),
                    t("backup.status.ok"),
                )
            else:
                cells = (item.path.name, "—", "—", "—", t("backup.status.invalid", detail=item.error))
            for col, text in enumerate(cells):
                cell = QTableWidgetItem(text)
                cell.setData(Qt.ItemDataRole.UserRole, info)
                cell.setToolTip(str(item.path))
                self.table.setItem(row, col, cell)
        # Ajusta as colunas depois que o tema já foi aplicado, com folga para o padding.
        self.table.resizeColumnsToContents()
        for col in range(len(_COLUMNS) - 1):
            self.table.setColumnWidth(col, self.table.columnWidth(col) + 24)
        self._update_buttons()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_buttons()

    def selected_info(self) -> BackupInfo | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)

    def _emit_restore(self) -> None:
        info = self.selected_info()
        if info is not None:
            self.restore_requested.emit(info)

    def _update_buttons(self) -> None:
        self.create_btn.setEnabled(not self._busy)
        self.restore_file_btn.setEnabled(not self._busy)
        self.restore_btn.setEnabled(not self._busy and self.selected_info() is not None)
