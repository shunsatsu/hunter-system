from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.services.progression_service import RankStatus
from hunter_system.ui.pages.common import fit_columns as _fit
from hunter_system.ui.pages.common import make_table as _table
from hunter_system.ui.pages.common import page_header


class ReevaluationPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(10)
        page_header(root, t("reeval.title"), t("reeval.subtitle"))

        panel = QFrame(objectName="panel")
        p = QVBoxLayout(panel)
        p.setContentsMargins(20, 16, 20, 16)
        self.current = QLabel(objectName="levelLabel")
        self.next = QLabel()
        p.addWidget(self.current)
        p.addWidget(self.next)
        root.addWidget(panel)

        self.table = _table([t(f"reeval.col.{c}") for c in ("criterion", "required", "current", "status")])
        root.addWidget(self.table, 1)

        note = QLabel(t("reeval.note"), objectName="muted")
        note.setWordWrap(True)
        root.addWidget(note)
        row = QHBoxLayout()
        self.start_btn = QPushButton(t("reeval.start"))
        self.start_btn.setEnabled(False)
        self.start_btn.setToolTip(t("reeval.start_tooltip"))
        row.addWidget(self.start_btn)
        row.addStretch(1)
        root.addLayout(row)

    def show_status(self, status: RankStatus) -> None:
        self.current.setText(t("reeval.current", rank=status.current) if status.current else t("reeval.none"))
        self.table.setRowCount(0)
        if status.next_rank is None:
            self.next.setText(t("reeval.max"))
            return
        ev = status.evaluation
        if ev is None or not ev.defined:
            self.next.setText(t("reeval.undefined", rank=status.next_rank))
            return
        self.next.setText(t("reeval.next", rank=status.next_rank))
        for c in ev.criteria:
            row = self.table.rowCount()
            self.table.insertRow(row)
            if not c.available:
                state = t("reeval.status.future", phase=c.definition.available_from_phase)
            elif c.met:
                state = t("reeval.status.met")
            else:
                state = t("reeval.status.pending")
            for col, text in enumerate((c.definition.description, str(c.definition.required), str(c.current), state)):
                self.table.setItem(row, col, QTableWidgetItem(text))
        _fit(self.table)
