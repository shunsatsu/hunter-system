"""Histórico de notificações do Sistema (Fase 5): visualização posterior e estado de leitura."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.services.notification_service import Notification
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import fit_columns, make_table, page_header
from hunter_system.ui.theme import current_tokens



def plain_title(title: str) -> str:
    """Avisos antigos (antes da v0.7.1) foram gravados como "[ TÍTULO ]": mostra sem os colchetes."""
    text = title.strip()
    if text.startswith("[") and text.endswith("]"):
        return text[1:-1].strip()
    return text

class NotificationsPage(QWidget):
    mark_requested = Signal(str)
    mark_all_requested = Signal()
    filter_changed = Signal(bool)

    COLUMNS = ("icon", "title", "kind", "priority", "date", "state")

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("notifications.title"), t("notifications.subtitle"))
        top = QHBoxLayout()
        self.only_unread = QCheckBox(t("notifications.only_unread"))
        top.addWidget(self.only_unread)
        top.addStretch(1)
        self.mark_btn = QPushButton(t("notifications.mark"))
        self.mark_all_btn = QPushButton(t("notifications.mark_all"), objectName="primary")
        top.addWidget(self.mark_btn)
        top.addWidget(self.mark_all_btn)
        root.addLayout(top)
        self.table = make_table([t(f"notifications.col.{c}") for c in self.COLUMNS])
        root.addWidget(self.table, 1)
        self.detail = QLabel(objectName="muted")
        self.detail.setWordWrap(True)
        root.addWidget(self.detail)
        self._items: list[Notification] = []
        self.only_unread.toggled.connect(self.filter_changed)
        self.mark_all_btn.clicked.connect(self.mark_all_requested)
        self.mark_btn.clicked.connect(self._mark_selected)
        self.table.itemSelectionChanged.connect(self._on_select)
        self._on_select()

    @property
    def unread_only(self) -> bool:
        return self.only_unread.isChecked()

    def show_history(self, items: list[Notification]) -> None:
        self._items = items
        self.table.setRowCount(0)
        bold = QFont()
        bold.setBold(True)
        for n in items:
            row = self.table.rowCount()
            self.table.insertRow(row)
            cells = (n.icon, plain_title(n.title), t(f"notify.kind.{n.kind}"),
                     t(f"notify.priority.{n.priority}"), format_datetime(n.created_at),
                     t("notifications.read") if n.read else t("notifications.unread"))
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setToolTip("\n".join(n.lines))
                if col == 0:
                    item.setForeground(QColor(getattr(current_tokens(), n.accent, current_tokens().accent)))
                if not n.read:
                    item.setFont(bold)
                self.table.setItem(row, col, item)
        fit_columns(self.table, 320)
        self.mark_all_btn.setEnabled(any(not n.read for n in items))
        self._on_select()

    def selected(self) -> Notification | None:
        model = self.table.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(self._items):
            return None
        return self._items[rows[0].row()]

    def _on_select(self) -> None:
        n = self.selected()
        self.mark_btn.setEnabled(n is not None and not n.read)
        self.detail.setText("" if n is None else f"{n.icon} {plain_title(n.title)}\n" + "\n".join(n.lines))

    def _mark_selected(self) -> None:
        n = self.selected()
        if n is not None:
            self.mark_requested.emit(n.uuid)
