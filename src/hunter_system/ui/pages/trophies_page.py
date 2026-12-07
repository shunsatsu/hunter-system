"""Página Troféus (v0.7.0): os troféus de cada disciplina, com miniatura própria e progresso.

Só mostra o que o TrophyService calculou; a interface nunca concede troféu.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from hunter_system.content import catalog
from hunter_system.i18n import t
from hunter_system.services.trophy_service import TrophyOverview, TrophyView
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import page_header
from hunter_system.ui.trophy_art import trophy_pixmap

THUMB = 84
DETAIL = 150
TIER_LABEL = {"bronze": "Bronze", "prata": "Prata", "ouro": "Ouro", "platina": "Platina"}


class TrophiesPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._overview: TrophyOverview | None = None
        self._views: dict[str, TrophyView] = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("trophies.title"), t("trophies.subtitle"))
        self.summary = QLabel(objectName="systemLine")
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)

        filters = QHBoxLayout()
        self.area = QComboBox()
        self.area.addItem(t("trophies.all_areas"), "")
        for code, name, _names in catalog.AREAS:
            self.area.addItem(name, code)
        self.only_unlocked = QCheckBox(t("trophies.only_unlocked"))
        filters.addWidget(QLabel(t("trophies.area")))
        filters.addWidget(self.area, 1)
        filters.addWidget(self.only_unlocked)
        root.addLayout(filters)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.disciplines = QListWidget()
        self.disciplines.setMinimumWidth(220)
        self.disciplines.setMaximumWidth(320)
        split.addWidget(self.disciplines)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setIconSize(QSize(THUMB, THUMB))
        self.grid.setGridSize(QSize(THUMB + 70, THUMB + 58))
        self.grid.setWordWrap(True)
        self.grid.setUniformItemSizes(True)
        self.grid.setSpacing(4)
        rl.addWidget(self.grid, 1)

        detail = QFrame(objectName="card")
        dl = QHBoxLayout(detail)
        self.detail_art = QLabel()
        self.detail_art.setFixedSize(DETAIL, DETAIL)
        dl.addWidget(self.detail_art)
        texts = QVBoxLayout()
        self.detail_name = QLabel(objectName="sectionTitle")
        self.detail_name.setWordWrap(True)
        self.detail_goal = QLabel()
        self.detail_goal.setWordWrap(True)
        self.detail_status = QLabel(objectName="muted")
        self.detail_status.setWordWrap(True)
        for w in (self.detail_name, self.detail_goal, self.detail_status):
            texts.addWidget(w)
        texts.addStretch(1)
        dl.addLayout(texts, 1)
        rl.addWidget(detail)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        root.addWidget(split, 1)

        self.area.currentIndexChanged.connect(self._fill_disciplines)
        self.only_unlocked.toggled.connect(self._fill_grid)
        self.disciplines.currentItemChanged.connect(lambda *_: self._fill_grid())
        self.grid.currentItemChanged.connect(lambda item, _prev: self._show_detail(item))
        self._show_detail(None)

    # dados ----------------------------------------------------------------
    def show_overview(self, overview: TrophyOverview) -> None:
        self._overview = overview
        self._views = {v.trophy.code: v for v in overview.views}
        tiers = " · ".join(f"{TIER_LABEL[k]} {a}/{b}" for k, (a, b) in overview.by_tier.items())
        self.summary.setText(t("trophies.summary", got=overview.unlocked, total=overview.total, tiers=tiers))
        self._fill_disciplines()

    def _fill_disciplines(self) -> None:
        if self._overview is None:
            return
        current = self.disciplines.currentItem()
        keep = current.data(Qt.ItemDataRole.UserRole) if current else None
        area = self.area.currentData()
        counts: dict[str, list] = {}
        for v in self._overview.views:
            tr = v.trophy
            if area and tr.area != area:
                continue
            entry = counts.setdefault(tr.discipline, [tr.discipline_name, 0, 0])
            entry[1] += int(v.unlocked_at is not None)
            entry[2] += 1
        self.disciplines.blockSignals(True)
        self.disciplines.clear()
        select = 0
        for row, (code, (name, got, total)) in enumerate(counts.items()):
            item = QListWidgetItem(f"{name}   {got}/{total}")
            item.setData(Qt.ItemDataRole.UserRole, code)
            self.disciplines.addItem(item)
            if code == keep:
                select = row
        self.disciplines.blockSignals(False)
        if self.disciplines.count():
            self.disciplines.setCurrentRow(select)
        self._fill_grid()

    def _fill_grid(self) -> None:
        item = self.disciplines.currentItem()
        code = item.data(Qt.ItemDataRole.UserRole) if item else None
        keep = self.grid.currentItem().data(Qt.ItemDataRole.UserRole) if self.grid.currentItem() else None
        self.grid.clear()
        if self._overview is None or code is None:
            self._show_detail(None)
            return
        dpr = self.devicePixelRatioF() or 1.0
        select = 0
        for v in self._overview.views:
            tr = v.trophy
            if tr.discipline != code or (self.only_unlocked.isChecked() and v.unlocked_at is None):
                continue
            locked = v.unlocked_at is None
            pm = trophy_pixmap(tr.style, tr.tier, tr.discipline_name, THUMB, locked, dpr)
            label = tr.name.split(": ", 1)[-1] if tr.kind in ("topic", "lab", "skill") else tr.name
            it = QListWidgetItem(QIcon(pm), label if not locked else f"{label}\n{v.progress}")
            it.setData(Qt.ItemDataRole.UserRole, tr.code)
            it.setToolTip(f"{tr.name}\n{tr.goal}\n{v.progress}")
            it.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.grid.addItem(it)
            if tr.code == keep:
                select = self.grid.count() - 1
        if self.grid.count():
            self.grid.setCurrentRow(select)
        else:
            self._show_detail(None)

    def _show_detail(self, item: QListWidgetItem | None) -> None:
        v = self._views.get(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None
        if v is None:
            self.detail_art.clear()
            self.detail_name.setText(t("trophies.none_selected"))
            self.detail_goal.setText("")
            self.detail_status.setText("")
            return
        tr = v.trophy
        dpr = self.devicePixelRatioF() or 1.0
        self.detail_art.setPixmap(trophy_pixmap(tr.style, tr.tier, tr.discipline_name, DETAIL, v.unlocked_at is None, dpr))
        self.detail_name.setText(f"{tr.name}  ·  {TIER_LABEL[tr.tier]}")
        self.detail_goal.setText(tr.goal)
        if v.unlocked_at:
            self.detail_status.setText(t("trophies.unlocked_on", when=format_datetime(v.unlocked_at)))
        else:
            self.detail_status.setText(t("trophies.progress", progress=v.progress))

    def visible_codes(self) -> list[str]:
        return [self.grid.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.grid.count())]
