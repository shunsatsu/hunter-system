"""Página "Cursos e certificações": catálogo verificado de cursos gratuitos e certificações oficiais.

O catálogo vem do próprio app (content/study_sources.py), não do banco. "Registrar em Cursos"
abre o cadastro de curso já preenchido; concluir e anexar o certificado continua sendo seu.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSplitter,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.content.study_sources import CATALOG, VERIFIED_ON, CatalogEntry
from hunter_system.i18n import t
from hunter_system.ui.pages.common import fit_columns, make_table, page_header
from hunter_system.ui.study_view import catalog_html

ALL = "__all__"
FREE_ONLY = "__free__"


class CatalogPage(QWidget):
    open_link_requested = Signal(str)
    register_requested = Signal(str)  # chave do item do catálogo

    COLUMNS = ("title", "provider", "area", "cost", "language")

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("catalog.title"), t("catalog.subtitle"))

        top = QHBoxLayout()
        top.addWidget(QLabel(t("catalog.filter")))
        self.filter = QComboBox()
        self.filter.addItem(t("catalog.filter_all"), ALL)
        self.filter.addItem(t("catalog.filter_free"), FREE_ONLY)
        for area in sorted({e.area for e in CATALOG}):
            self.filter.addItem(area, area)
        self.filter.setMinimumWidth(240)
        top.addWidget(self.filter)
        top.addStretch(1)
        self.link_btn = QPushButton(t("catalog.open"))
        self.register_btn = QPushButton(t("catalog.register"), objectName="primary")
        top.addWidget(self.link_btn)
        top.addWidget(self.register_btn)
        root.addLayout(top)

        split = QSplitter(Qt.Orientation.Vertical)
        self.table = make_table([t(f"catalog.col.{c}") for c in self.COLUMNS])
        split.addWidget(self.table)
        self.detail = QTextBrowser()
        self.detail.setOpenLinks(False)
        self.detail.anchorClicked.connect(lambda url: self.open_link_requested.emit(url.toString()))
        split.addWidget(self.detail)
        split.setChildrenCollapsible(False)
        split.setSizes([380, 220])
        root.addWidget(split, 1)
        note = QLabel(t("catalog.note", date=VERIFIED_ON), objectName="muted")
        note.setWordWrap(True)
        root.addWidget(note)

        self._entries: list[CatalogEntry] = []
        self.filter.currentIndexChanged.connect(self._fill)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.link_btn.clicked.connect(lambda: self.current and self.open_link_requested.emit(self.current.url))
        self.register_btn.clicked.connect(lambda: self.current and self.register_requested.emit(self.current.key))
        self._fill()

    @staticmethod
    def entry(key: str) -> CatalogEntry | None:
        return next((e for e in CATALOG if e.key == key), None)

    def _visible(self) -> list[CatalogEntry]:
        chosen = self.filter.currentData()
        if chosen == ALL:
            return list(CATALOG)
        if chosen == FREE_ONLY:
            return [e for e in CATALOG if e.kind != "official_certification"]
        return [e for e in CATALOG if e.area == chosen]

    def _fill(self) -> None:
        self._entries = self._visible()
        self.table.setRowCount(0)
        for e in self._entries:
            row = self.table.rowCount()
            self.table.insertRow(row)
            for col, text in enumerate((e.title, e.provider, e.area, e.cost, e.language)):
                item = QTableWidgetItem(text)
                item.setToolTip(e.notes)
                self.table.setItem(row, col, item)
        fit_columns(self.table, 320)
        self._on_select()

    @property
    def current(self) -> CatalogEntry | None:
        model = self.table.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(self._entries):
            return None
        return self._entries[rows[0].row()]

    def _on_select(self) -> None:
        e = self.current
        self.link_btn.setEnabled(e is not None)
        self.register_btn.setEnabled(e is not None)
        self.detail.setHtml(catalog_html(e) if e else f"<p>{t('catalog.pick')}</p>")
