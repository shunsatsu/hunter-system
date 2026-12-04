from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.persistence.progression_repo import ActivityRow
from hunter_system.services.progression_service import History
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import fit_columns as _fit
from hunter_system.ui.pages.common import make_table as _table
from hunter_system.ui.pages.common import page_header


def format_day(iso_day: str) -> str:
    return date.fromisoformat(iso_day).strftime("%d/%m/%Y")


class HistoryPage(QWidget):
    reverse_requested = Signal(str, str)  # uuid, título

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(10)
        page_header(root, t("history.title"), t("history.subtitle"))

        top = QHBoxLayout()
        top.addWidget(QLabel(t("history.activities"), objectName="sectionTitle"))
        top.addStretch(1)
        self.reverse_btn = QPushButton(t("history.reverse"))
        top.addWidget(self.reverse_btn)
        root.addLayout(top)
        self.activities = _table([t(f"history.col.{c}") for c in ("date", "type", "discipline", "title", "xp", "status")])
        root.addWidget(self.activities, 3)

        root.addWidget(QLabel(t("history.ledger"), objectName="sectionTitle"))
        self.ledger = _table([t(f"history.col.{c}") for c in ("date", "xp", "discipline", "reason")])
        root.addWidget(self.ledger, 2)
        self.limit_note = QLabel(objectName="muted")
        root.addWidget(self.limit_note)

        self.reverse_btn.clicked.connect(self._emit_reverse)
        self.activities.itemSelectionChanged.connect(self._update_button)
        self._update_button()

    def show_history(self, history: History, limit: int) -> None:
        self.activities.setRowCount(0)
        for a in history.activities:
            row = self.activities.rowCount()
            self.activities.insertRow(row)
            if a.reversed_at:
                status = t("history.status.reversed", reason=a.reversal_reason)
            elif a.capped:
                status = t("history.status.capped")
            else:
                status = t("history.status.ok")
            xp_text = f"{a.xp_awarded} / {a.rule_xp}" if a.capped else str(a.xp_awarded)
            for col, text in enumerate(
                (format_day(a.occurred_on), a.rule_name, a.discipline_name or "—", a.title, xp_text, status)
            ):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, a)
                self.activities.setItem(row, col, item)
        _fit(self.activities)

        self.ledger.setRowCount(0)
        for e in history.xp_entries:
            row = self.ledger.rowCount()
            self.ledger.insertRow(row)
            sign = "+" if e.amount > 0 else "−"
            for col, text in enumerate(
                (format_datetime(e.created_at), f"{sign}{abs(e.amount)}", e.discipline_name or "—", e.reason)
            ):
                self.ledger.setItem(row, col, QTableWidgetItem(text))
        _fit(self.ledger)
        self.limit_note.setText(t("history.limit", n=limit))
        self._update_button()

    def selected_activity(self) -> ActivityRow | None:
        rows = self.activities.selectionModel().selectedRows()
        if not rows:
            return None
        return self.activities.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)

    def _update_button(self) -> None:
        act = self.selected_activity()
        self.reverse_btn.setEnabled(act is not None and act.reversed_at is None)

    def _emit_reverse(self) -> None:
        act = self.selected_activity()
        if act is not None and act.reversed_at is None:
            self.reverse_requested.emit(act.uuid, act.title)
