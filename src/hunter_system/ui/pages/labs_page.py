"""Página "Laboratórios": um ou mais laboratórios por disciplina, com revisão espaçada.

O conteúdo vem com o app (content/labs); o histórico de tentativas fica no banco.
"""

from __future__ import annotations

from datetime import date, timedelta
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.services.lab_service import LabOverview, LabView
from hunter_system.ui.formatting import format_day
from hunter_system.ui.pages.common import fit_columns, make_table
from hunter_system.ui.theme import current_tokens
from hunter_system.ui.widgets.rpg import RewardTag, RpgWindow, bare_page, clear_layout, s, section_label
from hunter_system.ui.widgets.rpg_delegates import RankTitleDelegate, StatusChipDelegate

DUE = "__due__"
ALL = "__all__"
NEW = "__new__"


def lab_html(v: LabView) -> str:
    lab = v.lab
    parts = [
        f"<h2>{escape(lab.title)}</h2>",
        f"<p><b>{escape(v.discipline_name)}</b> · {escape(t('labs.kind.' + lab.kind))} · "
        f"{escape(t('labs.minutes', minutes=lab.minutes))}</p>",
        f"<p><b>{escape(t('labs.scenario'))}</b> {escape(lab.scenario)}</p>",
        f"<p><b>{escape(t('labs.task'))}</b> {escape(lab.task)}</p>",
    ]
    if lab.kind == "answer":
        parts.append(f"<p>{escape(t('labs.answer_count', count=len(lab.items)))}</p>")
    if lab.kind == "guided":
        parts.append("<ul>" + "".join(f"<li>{escape(c)}</li>" for c in lab.checklist) + "</ul>")
    if v.schedule is not None:
        s = v.schedule
        parts.append(f"<p>{escape(t('labs.history', attempts=v.attempts, last=format_day(s.last_on)))}<br>"
                     f"{escape(t('labs.next_review', day=format_day(s.due)))}</p>")
    parts.append(f"<p style='color:gray'>{escape(t('labs.rules'))}</p>")
    return "".join(parts)


WEEKDAYS = ("SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM")


def lab_rank(minutes: int) -> str:
    """Rank do laboratório pelo tempo estimado (o mesmo critério dos portais do Painel)."""
    return "E" if minutes <= 20 else "D" if minutes <= 40 else "C"


def status_color(status: str) -> str:
    tk = current_tokens()
    return {"due": tk.gold, "passed": tk.success, "failed": tk.danger}.get(status, tk.accent)


def week_counts(overview: LabOverview, today: date) -> list[tuple[date, int]]:
    """Revisões em cada um dos próximos 7 dias (as vencidas contam em "hoje")."""
    counts = [0] * 7
    for v in overview.labs:
        if v.schedule is None or not v.schedule.ever_passed and v.status != "due":
            continue
        offset = max(0, (v.schedule.due - today).days)
        if offset < 7:
            counts[offset] += 1
    return [(today + timedelta(days=i), n) for i, n in enumerate(counts)]


class LabsPage(QWidget):
    start_requested = Signal(str)  # chave do laboratório

    COLUMNS = ("title", "discipline", "kind", "status", "next")

    def __init__(self) -> None:
        super().__init__()
        root = bare_page(self)  # v0.8.0: janelas LABORATÓRIOS + REVISÕES (modelo aprovado)
        left = RpgWindow(t("labs.window"))
        self.summary = QLabel(objectName="windowHeading")
        self.summary.setWordWrap(True)
        left.body.addWidget(self.summary)
        top = QHBoxLayout()
        top.addWidget(QLabel(t("labs.filter")))
        self.filter = QComboBox()
        self.filter.setMinimumWidth(260)
        self.filter.addItem(t("labs.filter_due"), DUE)
        self.filter.addItem(t("labs.filter_all"), ALL)
        self.filter.addItem(t("labs.filter_new"), NEW)
        top.addWidget(self.filter)
        self.start_btn = QPushButton(t("labs.start"), objectName="primary")
        top.addWidget(self.start_btn)
        left.body.addLayout(top)
        self.table = make_table([t(f"labs.col.{c}") for c in self.COLUMNS])
        self.table.setObjectName("rpgTable")
        self.table.setShowGrid(False)
        self.table.setItemDelegateForColumn(0, RankTitleDelegate(self._rank_for, self.table))
        self.table.setItemDelegateForColumn(3, StatusChipDelegate(status_color, self.table))
        self.table.setColumnHidden(2, True)  # o tipo aparece no detalhe
        left.body.addWidget(self.table, 1)
        root.addWidget(left, 3)

        right = RpgWindow(t("labs.reviews_window"))
        right.setMinimumWidth(380)
        right.body.addWidget(section_label(t("labs.week")))
        self.days = QGridLayout()
        self.days.setSpacing(s(8))
        self.day_boxes: list[QLabel] = []
        for i in range(7):
            box = QLabel(objectName="dayBox")
            box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.days.addWidget(box, 0, i)
            self.day_boxes.append(box)
        right.body.addLayout(self.days)
        right.body.addWidget(section_label(t("labs.performance")))
        self.tags = QHBoxLayout()
        self.tags.setSpacing(8)
        right.body.addLayout(self.tags)
        right.body.addWidget(section_label(t("labs.selected")))
        self.detail = QTextBrowser(objectName="detailBody")
        self.detail.setOpenLinks(False)
        right.body.addWidget(self.detail, 1)
        root.addWidget(right, 2)

        self._overview: LabOverview | None = None
        self._rows: list[LabView] = []
        self._today = date.today()
        self.start_btn.setEnabled(False)
        self.filter.currentIndexChanged.connect(self._fill)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.table.itemDoubleClicked.connect(lambda _i: self._start())
        self.start_btn.clicked.connect(self._start)

    # ------------------------------------------------------------------ dados
    def show_overview(self, overview: LabOverview, today: date) -> None:
        self._overview = overview
        self._today = today
        self.summary.setText(t("labs.summary", due=overview.due, passed=overview.passed, total=len(overview.labs)))
        self._show_week(overview, today)
        current = self.filter.currentData()
        areas = sorted({(v.area_code, v.area_name) for v in overview.labs if v.area_code}, key=lambda a: a[1])
        self.filter.blockSignals(True)
        while self.filter.count() > 3:
            self.filter.removeItem(3)
        for code, name in areas:
            self.filter.addItem(t("labs.filter_area", area=name), code)
        index = self.filter.findData(current)
        if current == DUE and overview.due == 0:
            index = self.filter.findData(ALL)  # nada vencido: mostra todos em vez de uma lista vazia
        self.filter.setCurrentIndex(max(index, 0))
        self.filter.blockSignals(False)
        self._fill()

    def _show_week(self, overview: LabOverview, today: date) -> None:
        for i, (box, (day, n)) in enumerate(zip(self.day_boxes, week_counts(overview, today), strict=True)):
            name = t("labs.today") if i == 0 else WEEKDAYS[day.weekday()]
            box.setText(f"<span style='font-size:{s(11)}px'>{name}</span><br><b style='font-size:{s(20)}px'>{n}</b>")
            box.setProperty("hot", n >= 2)
            box.style().unpolish(box)
            box.style().polish(box)
            box.setToolTip(format_day(day))
        clear_layout(self.tags)
        failed = sum(1 for v in overview.labs if v.status == "failed")
        for text in (t("labs.tag_passed", n=overview.passed), t("labs.tag_due", n=overview.due),
                     t("labs.tag_failed", n=failed)):
            self.tags.addWidget(RewardTag(text))
        self.tags.addStretch(1)

    def week_texts(self) -> list[str]:
        return [b.text() for b in self.day_boxes]

    def _rank_for(self, index) -> str:  # noqa: ANN001
        row = index.row()
        return lab_rank(self._rows[row].lab.minutes) if 0 <= row < len(self._rows) else "E"

    def _visible(self) -> list[LabView]:
        if self._overview is None:
            return []
        f = self.filter.currentData()
        labs = list(self._overview.labs)
        if f == DUE:
            return [v for v in labs if v.status == "due"]
        if f == NEW:
            return [v for v in labs if v.status == "new"]
        if f == ALL:
            return labs
        return [v for v in labs if v.area_code == f]

    def _fill(self) -> None:
        selected = self.selected_key()
        self._rows = self._visible()
        self.table.setRowCount(0)
        for v in self._rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            nxt = format_day(v.schedule.due) if v.schedule else "—"
            values = (v.lab.title, v.discipline_name, t(f"labs.kind.{v.lab.kind}"), t(f"labs.status.{v.status}"), nxt)
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                if col == 3:
                    item.setData(Qt.ItemDataRole.UserRole, v.status)
                self.table.setItem(row, col, item)
        fit_columns(self.table, 320)
        self.table.verticalHeader().setDefaultSectionSize(s(46))
        self.table.setColumnWidth(3, max(self.table.columnWidth(3), s(170)))
        if selected is not None:
            for i, v in enumerate(self._rows):
                if v.lab.key == selected:
                    self.table.selectRow(i)
                    break
        if not self._rows:
            self.detail.setHtml(f"<p>{escape(t('labs.empty'))}</p>")
        self._on_select()

    def selected_key(self) -> str | None:
        v = self._selected()
        return v.lab.key if v else None

    def _selected(self) -> LabView | None:
        model = self.table.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(self._rows):
            return None
        return self._rows[rows[0].row()]

    def select_lab(self, key: str) -> bool:
        """Seleciona um laboratório (mudando o filtro para 'Todos' se preciso)."""
        if all(v.lab.key != key for v in self._rows):
            self.filter.setCurrentIndex(self.filter.findData(ALL))
        for i, v in enumerate(self._rows):
            if v.lab.key == key:
                self.table.selectRow(i)
                return True
        return False

    def _on_select(self) -> None:
        v = self._selected()
        self.start_btn.setEnabled(v is not None)
        if v is not None:
            self.detail.setHtml(lab_html(v))

    def _start(self) -> None:
        key = self.selected_key()
        if key:
            self.start_requested.emit(key)
