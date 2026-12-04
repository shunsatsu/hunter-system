"""Página Revisões e lacunas: revisão espaçada (Leitner) e lista de lacunas com o motivo."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from hunter_system.domain.study import BOX_INTERVALS
from hunter_system.i18n import t
from hunter_system.services.learning_service import GapView, ReviewSummary
from hunter_system.ui.formatting import format_day
from hunter_system.ui.pages.common import fit_columns, make_table, page_header


class ReviewsPage(QWidget):
    review_requested = Signal()
    new_gap_requested = Signal()
    close_gap_requested = Signal(str, str)  # uuid, texto

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("reviews.title"), t("reviews.subtitle"))

        panel = QFrame(objectName="panel")
        grid = QGridLayout(panel)
        grid.setContentsMargins(20, 14, 20, 14)
        self.due = QLabel(objectName="levelLabel")
        self.cards = QLabel(objectName="muted")
        self.next_due = QLabel(objectName="muted")
        self.boxes = QLabel(objectName="muted")
        self.boxes.setWordWrap(True)
        self.review_btn = QPushButton(t("reviews.start"), objectName="primary")
        grid.addWidget(self.due, 0, 0)
        grid.addWidget(self.review_btn, 0, 1, Qt.AlignmentFlag.AlignRight)
        grid.addWidget(self.cards, 1, 0, 1, 2)
        grid.addWidget(self.next_due, 2, 0, 1, 2)
        grid.addWidget(self.boxes, 3, 0, 1, 2)
        root.addWidget(panel)
        intervals = ", ".join(str(d) for d in BOX_INTERVALS)
        how = QLabel(t("reviews.how", intervals=intervals), objectName="muted")
        how.setWordWrap(True)
        root.addWidget(how)

        head = QHBoxLayout()
        head.addWidget(QLabel(t("gaps.title"), objectName="sectionTitle"))
        head.addStretch(1)
        self.new_gap_btn = QPushButton(t("gaps.new"))
        self.close_gap_btn = QPushButton(t("gaps.close"))
        head.addWidget(self.new_gap_btn)
        head.addWidget(self.close_gap_btn)
        root.addLayout(head)
        self.gaps = make_table([t(f"gaps.col.{c}") for c in ("kind", "discipline", "skill", "reason")])
        root.addWidget(self.gaps, 1)
        note = QLabel(t("gaps.note"), objectName="muted")
        note.setWordWrap(True)
        root.addWidget(note)

        self._gaps: list[GapView] = []
        self.review_btn.setEnabled(False)
        self.close_gap_btn.setEnabled(False)
        self.review_btn.clicked.connect(self.review_requested)
        self.new_gap_btn.clicked.connect(self.new_gap_requested)
        self.close_gap_btn.clicked.connect(self._close_selected)
        self.gaps.itemSelectionChanged.connect(lambda: self.close_gap_btn.setEnabled(self._selected_manual() is not None))

    def show_summary(self, s: ReviewSummary) -> None:
        self.due.setText(t("reviews.due", count=s.due))
        self.cards.setText(t("reviews.cards", count=s.cards))
        self.next_due.setText(t("reviews.next", day=format_day(s.next_due)) if s.next_due else t("reviews.next_none"))
        self.boxes.setText(t("reviews.boxes", boxes="  ".join(f"{b}: {n}" for b, n in s.boxes.items())))
        self.review_btn.setEnabled(s.due > 0)

    def show_gaps(self, gaps: list[GapView]) -> None:
        self._gaps = gaps
        self.gaps.setRowCount(0)
        for g in gaps:
            row = self.gaps.rowCount()
            self.gaps.insertRow(row)
            for col, text in enumerate((t(f"gaps.kind.{g.kind}"), g.discipline_name or "—", g.skill_name or "—", g.reason)):
                item = QTableWidgetItem(text)
                item.setToolTip(g.reason)
                self.gaps.setItem(row, col, item)
        fit_columns(self.gaps, 260)
        self.close_gap_btn.setEnabled(False)

    def _selected_manual(self) -> GapView | None:
        model = self.gaps.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(self._gaps):
            return None
        g = self._gaps[rows[0].row()]
        return g if g.manual_uuid else None

    def _close_selected(self) -> None:
        g = self._selected_manual()
        if g and g.manual_uuid:
            self.close_gap_requested.emit(g.manual_uuid, g.reason)
