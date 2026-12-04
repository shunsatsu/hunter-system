"""Páginas Coleção (conquistas, títulos, inventário) e Eventos (Fase 4)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from hunter_system.content.practice_seed import ITEMS
from hunter_system.i18n import t
from hunter_system.services.practice_service import Collection, CollectionEntry, EventsOverview
from hunter_system.ui.formatting import format_datetime, format_day
from hunter_system.ui.pages.common import fit_columns, make_table, page_header

_ITEM_CATEGORY = {i.code: i.category for i in ITEMS}
SLOT_FOR_CATEGORY = {"badge": "badge", "emblem": "badge", "frame": "frame", "theme": "theme"}


def _fill(table: QTableWidget, rows: list[tuple[str, ...]], tooltips: list[str], dim: list[bool]) -> None:
    table.setRowCount(0)
    for values, tip, faded in zip(rows, tooltips, dim, strict=True):
        row = table.rowCount()
        table.insertRow(row)
        for col, text in enumerate(values):
            item = QTableWidgetItem(text)
            item.setToolTip(tip)
            if faded:
                item.setForeground(QColor("#6b7390"))
            table.setItem(row, col, item)
    fit_columns(table, 340)


class CollectionPage(QWidget):
    equip_requested = Signal(str, str)  # espaço, código
    unequip_requested = Signal(str)  # espaço

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("collection.title"), t("collection.subtitle"))
        self.loadout = QLabel(objectName="systemLine")
        self.loadout.setWordWrap(True)
        root.addWidget(self.loadout)
        self.tabs = QTabWidget()
        self.achievements = make_table([t(f"collection.col.{c}") for c in ("name", "description", "status", "reward")])
        self.titles = make_table([t(f"collection.col.{c}") for c in ("name", "category", "status", "effect")])
        self.items = make_table([t(f"collection.col.{c}") for c in ("name", "category", "rarity", "status")])
        self.tabs.addTab(self.achievements, t("collection.tab.achievements"))

        titles_tab = QWidget()
        tl = QVBoxLayout(titles_tab)
        tl.setContentsMargins(0, 8, 0, 0)
        tl.addWidget(self.titles, 1)
        trow = QHBoxLayout()
        trow.addStretch(1)
        self.unequip_title_btn = QPushButton(t("collection.unequip_title"))
        self.equip_title_btn = QPushButton(t("collection.equip_title"), objectName="primary")
        trow.addWidget(self.unequip_title_btn)
        trow.addWidget(self.equip_title_btn)
        tl.addLayout(trow)
        self.tabs.addTab(titles_tab, t("collection.tab.titles"))

        items_tab = QWidget()
        il = QVBoxLayout(items_tab)
        il.setContentsMargins(0, 8, 0, 0)
        il.addWidget(self.items, 1)
        irow = QHBoxLayout()
        irow.addStretch(1)
        self.unequip_item_btn = QPushButton(t("collection.unequip_item"))
        self.equip_item_btn = QPushButton(t("collection.equip_item"), objectName="primary")
        irow.addWidget(self.unequip_item_btn)
        irow.addWidget(self.equip_item_btn)
        il.addLayout(irow)
        self.tabs.addTab(items_tab, t("collection.tab.items"))
        root.addWidget(self.tabs, 1)
        note = QLabel(t("collection.note"), objectName="muted")
        note.setWordWrap(True)
        root.addWidget(note)

        self._data: Collection | None = None
        self.titles.itemSelectionChanged.connect(self._update_buttons)
        self.items.itemSelectionChanged.connect(self._update_buttons)
        self.equip_title_btn.clicked.connect(self._equip_title)
        self.unequip_title_btn.clicked.connect(lambda: self.unequip_requested.emit("title"))
        self.equip_item_btn.clicked.connect(self._equip_item)
        self.unequip_item_btn.clicked.connect(self._unequip_item)
        self._update_buttons()

    @staticmethod
    def _status(e: CollectionEntry) -> str:
        if e.unlocked_at is None:
            return t("collection.locked")
        status = t("collection.unlocked_at", when=format_datetime(e.unlocked_at))
        return t("collection.equipped", status=status) if e.equipped else status

    def show_collection(self, c: Collection) -> None:
        self._data = c
        _fill(self.achievements,
              [(e.name, e.description, self._status(e), e.extra or "—") for e in c.achievements],
              [e.description + ("\n" + "\n".join(e.criteria) if e.criteria else "") for e in c.achievements],
              [e.unlocked_at is None for e in c.achievements])
        _fill(self.titles,
              [(e.name, e.category, self._status(e), e.extra) for e in c.titles],
              [e.description + ("\n" + "\n".join(e.criteria) if e.criteria else "") for e in c.titles],
              [e.unlocked_at is None for e in c.titles])
        _fill(self.items,
              [(e.name, t(f"item.category.{e.category}"), t(f"item.rarity.{e.extra}"), self._status(e)) for e in c.items],
              [e.description for e in c.items],
              [e.unlocked_at is None for e in c.items])
        got = sum(1 for e in c.achievements if e.unlocked_at)
        names = {e.code: e.name for e in (*c.titles, *c.items)}
        slots = ", ".join(
            f"{t(f'slot.{s}')}: {names.get(c.loadout.get(s) or '', t('slot.empty'))}" for s in ("title", "badge", "frame", "theme")
        )
        self.loadout.setText(t("collection.loadout", got=got, total=len(c.achievements), slots=slots))
        self._update_buttons()

    def _selected(self, table: QTableWidget, entries: tuple[CollectionEntry, ...]) -> CollectionEntry | None:
        model = table.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(entries):
            return None
        return entries[rows[0].row()]

    def selected_title(self) -> CollectionEntry | None:
        return self._selected(self.titles, self._data.titles) if self._data else None

    def selected_item(self) -> CollectionEntry | None:
        return self._selected(self.items, self._data.items) if self._data else None

    def _update_buttons(self) -> None:
        title = self.selected_title()
        item = self.selected_item()
        loadout = self._data.loadout if self._data else {}
        self.equip_title_btn.setEnabled(bool(title and title.unlocked_at and not title.equipped))
        self.unequip_title_btn.setEnabled(bool(loadout.get("title")))
        self.equip_item_btn.setEnabled(bool(item and item.unlocked_at and not item.equipped))
        self.unequip_item_btn.setEnabled(bool(item and item.equipped))

    def _equip_title(self) -> None:
        e = self.selected_title()
        if e is not None:
            self.equip_requested.emit("title", e.code)

    def _equip_item(self) -> None:
        e = self.selected_item()
        if e is not None:
            self.equip_requested.emit(SLOT_FOR_CATEGORY[_ITEM_CATEGORY[e.code]], e.code)

    def _unequip_item(self) -> None:
        e = self.selected_item()
        if e is not None:
            self.unequip_requested.emit(SLOT_FOR_CATEGORY[_ITEM_CATEGORY[e.code]])


class EventsPage(QWidget):
    complete_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("events.title"), t("events.subtitle"))
        panel = QFrame(objectName="panel")
        p = QVBoxLayout(panel)
        p.setContentsMargins(20, 14, 20, 14)
        self.name = QLabel(objectName="levelLabel")
        self.period = QLabel(objectName="systemLine")
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.objectives = QLabel()
        self.objectives.setWordWrap(True)
        self.reward = QLabel(objectName="muted")
        self.reward.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(self.reward, 1)
        self.complete_btn = QPushButton(t("events.complete"), objectName="primary")
        row.addWidget(self.complete_btn, 0, Qt.AlignmentFlag.AlignRight)
        for w in (self.name, self.period, self.description, self.objectives):
            p.addWidget(w)
        p.addLayout(row)
        root.addWidget(panel)
        root.addWidget(QLabel(t("events.history"), objectName="sectionTitle"))
        self.history = make_table([t(f"events.col.{c}") for c in ("name", "period", "state")])
        root.addWidget(self.history, 1)
        note = QLabel(t("events.note"), objectName="muted")
        note.setWordWrap(True)
        root.addWidget(note)
        self._current_uuid: str | None = None
        self.complete_btn.clicked.connect(lambda: self._current_uuid and self.complete_requested.emit(self._current_uuid))

    def show_events(self, ov: EventsOverview) -> None:
        cur = ov.current
        self._current_uuid = cur.event.uuid if cur else None
        if cur is None:
            self.name.setText(t("events.none"))
            self.period.setText(t("events.off") if ov.frequency == "off" else t("events.none_hint"))
            for w in (self.description, self.objectives, self.reward):
                w.setText("")
            self.complete_btn.hide()
        else:
            ev, tpl = cur.event, cur.template
            self.name.setText(tpl.name)
            self.period.setText(t("events.period", theme=tpl.theme, start=format_day(ev.starts_on),
                                  end=format_day(ev.ends_on), state=t(f"event.state.{ev.state}")))
            self.description.setText(tpl.description)
            self.objectives.setText(t("events.objectives") + "\n" + "\n".join(f"• {x}" for x in cur.objectives))
            items = ", ".join(i.name for i in ITEMS if i.code in tpl.items)
            self.reward.setText(t("events.reward", xp=cur.reward_xp) + (t("events.reward_items", items=items) if items else ""))
            self.complete_btn.setVisible(ev.state == "active")
            self.complete_btn.setEnabled(cur.complete_ready)
        rows = []
        for v in ov.history:
            rows.append((v.template.name, f"{format_day(v.event.starts_on)} – {format_day(v.event.ends_on)}",
                         t(f"event.state.{v.event.state}")))
        _fill(self.history, rows, [v.template.description for v in ov.history], [False] * len(rows))
