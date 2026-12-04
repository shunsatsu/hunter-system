"""Página Reavaliação: critérios do próximo rank, o que falta, regra de aprovação e tentativas."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.services.reevaluation_service import ReevaluationStatus
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import fit_columns as _fit
from hunter_system.ui.pages.common import make_table as _table
from hunter_system.ui.pages.common import page_header


class ReevaluationPage(QWidget):
    start_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("reeval.title"), t("reeval.subtitle"))

        panel = QFrame(objectName="panel")
        p = QVBoxLayout(panel)
        p.setContentsMargins(20, 16, 20, 16)
        self.current = QLabel(objectName="levelLabel")
        self.next = QLabel()
        self.rule = QLabel(objectName="systemLine")
        self.rule.setWordWrap(True)
        p.addWidget(self.current)
        p.addWidget(self.next)
        p.addWidget(self.rule)
        root.addWidget(panel)

        self.table = _table([t(f"reeval.col.{c}") for c in ("criterion", "required", "current", "status")])
        root.addWidget(self.table, 1)

        self.blockers = QLabel(objectName="muted")
        self.blockers.setWordWrap(True)
        root.addWidget(self.blockers)
        row = QHBoxLayout()
        self.start_btn = QPushButton(t("reeval.start"), objectName="primary")
        self.start_btn.setEnabled(False)
        row.addWidget(self.start_btn)
        note = QLabel(t("reeval.note"), objectName="muted")
        note.setWordWrap(True)
        row.addWidget(note, 1)
        root.addLayout(row)

        root.addWidget(QLabel(t("reeval.history"), objectName="sectionTitle"))
        self.history = _table([t(f"reeval.hcol.{c}") for c in ("date", "rank", "theory", "challenges", "result")])
        self.history.setMaximumHeight(160)
        root.addWidget(self.history)
        self.start_btn.clicked.connect(self.start_requested)

    def show_status(self, status: ReevaluationStatus) -> None:
        self.current.setText(t("reeval.current", rank=status.current) if status.current else t("reeval.none"))
        self.rule.setText(status.pass_rule if status.target and status.current else "")
        self.table.setRowCount(0)
        self.start_btn.setEnabled(status.can_start)
        if status.can_start:
            self.blockers.setText(t("reeval.ready", rank=status.target))
        else:
            lines = list(status.blockers)
            if status.pending_preparation:
                lines.append(t("reeval.preparation", skills=", ".join(status.pending_preparation)))
            self.blockers.setText(t("reeval.blockers", lines="\n• ".join(lines)) if lines else "")
        self._show_history(status)
        if status.target is None:
            self.next.setText(t("reeval.max"))
            return
        ev = status.evaluation
        if ev is None or not ev.defined:
            self.next.setText(t("reeval.undefined", rank=status.target))
            return
        self.next.setText(t("reeval.next", rank=status.target))
        for c in ev.criteria:
            r = self.table.rowCount()
            self.table.insertRow(r)
            if not c.available:
                state = t("reeval.status.future", phase=c.definition.available_from_phase)
            elif c.met:
                state = t("reeval.status.met")
            else:
                state = t("reeval.status.pending")
            for col, text in enumerate((c.definition.description, str(c.definition.required), str(c.current), state)):
                self.table.setItem(r, col, QTableWidgetItem(text))
        _fit(self.table)

    def _show_history(self, status: ReevaluationStatus) -> None:
        self.history.setRowCount(0)
        for a in status.history:
            r = self.history.rowCount()
            self.history.insertRow(r)
            if a.finished_at is None:
                result = t("reeval.result.open")
            else:
                result = t("reeval.result.passed") if a.passed else t("reeval.result.failed")
            theory = f"{a.theory_percent}%" if a.theory_percent is not None else "—"
            cells = (format_datetime(a.started_at), a.target_rank, theory, a.challenges or "—", result)
            for col, text in enumerate(cells):
                self.history.setItem(r, col, QTableWidgetItem(text))
        _fit(self.history)
