from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.services.progression_service import DisciplineProgress
from hunter_system.ui.pages.common import fit_columns as _fit
from hunter_system.ui.pages.common import make_table as _table
from hunter_system.ui.pages.common import page_header


class DisciplinesPage(QWidget):
    add_requested = Signal()
    detail_requested = Signal(int)
    study_requested = Signal(str, str)  # código e nome da disciplina

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(10)
        page_header(root, t("disciplines.title"), t("disciplines.subtitle"))

        top = QHBoxLayout()
        self.only_active = QCheckBox(t("disciplines.only_active"))
        top.addWidget(self.only_active)
        top.addStretch(1)
        self.study_btn = QPushButton(t("disciplines.study"), objectName="primary")
        self.study_btn.setEnabled(False)
        top.addWidget(self.study_btn)
        self.detail_btn = QPushButton(t("disciplines.detail"))
        self.detail_btn.setEnabled(False)
        top.addWidget(self.detail_btn)
        self.add_btn = QPushButton(t("disciplines.add"))
        top.addWidget(self.add_btn)
        root.addLayout(top)

        self.table = _table(
            [t(f"disciplines.col.{c}") for c in ("area", "name", "level", "xp", "progress", "self")]
        )
        root.addWidget(self.table, 1)
        self._items: list[DisciplineProgress] = []
        self._shown: list[DisciplineProgress] = []
        self.only_active.toggled.connect(lambda _: self._render())
        self.add_btn.clicked.connect(self.add_requested)
        self.detail_btn.clicked.connect(self._request_detail)
        self.study_btn.clicked.connect(self._request_study)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.cellDoubleClicked.connect(lambda *_: self._request_detail())

    def show_progress(self, items: list[DisciplineProgress]) -> None:
        self._items = sorted(items, key=lambda p: -p.level.total_xp)  # estável: mantém a ordem do catálogo
        self._render()

    def selected(self) -> DisciplineProgress | None:
        model = self.table.selectionModel()
        rows = model.selectedRows() if model else []
        return self._shown[rows[0].row()] if rows and rows[0].row() < len(self._shown) else None

    def _update_buttons(self) -> None:
        for b in (self.study_btn, self.detail_btn):
            b.setEnabled(self.selected() is not None)

    def _request_study(self) -> None:
        chosen = self.selected()
        if chosen is not None:
            self.study_requested.emit(chosen.discipline.code, chosen.discipline.name)

    def _request_detail(self) -> None:
        chosen = self.selected()
        if chosen is not None:
            self.detail_requested.emit(chosen.discipline.id)

    def _render(self) -> None:
        self.table.setRowCount(0)
        self._shown = []
        for p in self._items:
            if self.only_active.isChecked() and p.level.total_xp <= 0:
                continue
            self._shown.append(p)
            row = self.table.rowCount()
            self.table.insertRow(row)
            name = p.discipline.name + (t("disciplines.custom") if p.discipline.is_custom else "")
            assessed = t(f"assess.{p.self_assessment}") if p.self_assessment is not None else "—"
            cells = (
                p.discipline.area_name,
                name,
                str(p.level.level),
                str(p.level.total_xp),
                f"{p.level.xp_into_level} / {p.level.xp_for_next}",
                assessed,
            )
            for col, text in enumerate(cells):
                self.table.setItem(row, col, QTableWidgetItem(text))
        _fit(self.table)
