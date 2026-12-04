"""Página Trilhas: lista de trilhas e os conteúdos da trilha escolhida, com o estado de cada um."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.services.learning_service import ContentView, TrackView
from hunter_system.ui.pages.common import fit_columns, make_table, page_header


class TracksPage(QWidget):
    track_changed = Signal(int)
    start_requested = Signal(str)
    studied_requested = Signal(str, str)  # uuid, título
    open_link_requested = Signal(str)
    study_requested = Signal(int)  # id da habilidade do conteúdo
    new_track_requested = Signal()
    new_content_requested = Signal(object)  # id da trilha atual (ou None)

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("tracks.title"), t("tracks.subtitle"))

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(QLabel(t("tracks.list"), objectName="sectionTitle"))
        self.tracks = QListWidget(objectName="plainList")
        lv.addWidget(self.tracks, 1)
        self.new_track_btn = QPushButton(t("tracks.new_track"))
        lv.addWidget(self.new_track_btn)
        split.addWidget(left)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        self.track_info = QLabel(objectName="muted")
        self.track_info.setWordWrap(True)
        rv.addWidget(self.track_info)
        self.contents = make_table([t(f"tracks.col.{c}") for c in ("pos", "title", "kind", "skill", "state")])
        rv.addWidget(self.contents, 1)
        actions = QHBoxLayout()
        self.study_btn = QPushButton(t("tracks.study"), objectName="primary")
        self.start_btn = QPushButton(t("tracks.start"))
        self.studied_btn = QPushButton(t("tracks.studied"))
        self.link_btn = QPushButton(t("tracks.open_link"))
        self.new_content_btn = QPushButton(t("tracks.new_content"))
        for b in (self.study_btn, self.start_btn, self.studied_btn, self.link_btn):
            actions.addWidget(b)
        actions.addStretch(1)
        actions.addWidget(self.new_content_btn)
        rv.addLayout(actions)
        note = QLabel(t("tracks.note"), objectName="muted")
        note.setWordWrap(True)
        rv.addWidget(note)
        split.addWidget(right)
        split.setChildrenCollapsible(False)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)
        split.setSizes([300, 720])
        root.addWidget(split, 1)

        self._tracks: list[TrackView] = []
        self._contents: list[ContentView] = []
        self._update_buttons()
        self.tracks.currentRowChanged.connect(self._on_track)
        self.contents.itemSelectionChanged.connect(self._update_buttons)
        self.new_track_btn.clicked.connect(self.new_track_requested)
        self.new_content_btn.clicked.connect(lambda: self.new_content_requested.emit(self.current_track()))
        self.study_btn.clicked.connect(
            lambda: self._emit(lambda c: c.skill_id is not None and self.study_requested.emit(c.skill_id)))
        self.start_btn.clicked.connect(lambda: self._emit(lambda c: self.start_requested.emit(c.uuid)))
        self.studied_btn.clicked.connect(lambda: self._emit(lambda c: self.studied_requested.emit(c.uuid, c.title)))
        self.link_btn.clicked.connect(lambda: self._emit(lambda c: self.open_link_requested.emit(c.link)))

    def current_track(self) -> int | None:
        row = self.tracks.currentRow()
        return self._tracks[row].track.id if 0 <= row < len(self._tracks) else None

    def show_tracks(self, tracks: list[TrackView]) -> None:
        current = self.current_track()
        self._tracks = tracks
        self.tracks.blockSignals(True)
        self.tracks.clear()
        for tv in tracks:
            item = QListWidgetItem(t("tracks.item", name=tv.track.name, studied=tv.studied, total=tv.total))
            item.setToolTip(tv.track.description)
            self.tracks.addItem(item)
        ids = [tv.track.id for tv in tracks]
        self.tracks.setCurrentRow(ids.index(current) if current in ids else (0 if ids else -1))
        self.tracks.blockSignals(False)
        self._on_track(self.tracks.currentRow())

    def show_contents(self, track_id: int, contents: list[ContentView]) -> None:
        if track_id != self.current_track():
            return
        selected = self.selected_content()
        self._contents = contents
        self.contents.setRowCount(0)
        for cv in contents:
            c = cv.content
            row = self.contents.rowCount()
            self.contents.insertRow(row)
            cells = (str(c.position + 1), c.title, t(f"content.kind.{c.kind}"), c.skill_name or "—",
                     t(f"content.state.{cv.state}"))
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if c.link:
                    item.setToolTip(c.link)
                self.contents.setItem(row, col, item)
            if selected and selected.uuid == c.uuid:
                self.contents.selectRow(row)
        fit_columns(self.contents, 210)
        self._update_buttons()

    def selected_content(self):  # -> ContentRow | None
        model = self.contents.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(self._contents):
            return None
        return self._contents[rows[0].row()].content

    def _on_track(self, row: int) -> None:
        if 0 <= row < len(self._tracks):
            tv = self._tracks[row]
            parts = [tv.track.description] if tv.track.description else []
            if tv.track.discipline_name:
                parts.append(t("tracks.discipline", name=tv.track.discipline_name))
            self.track_info.setText("  ·  ".join(parts))
            self.track_changed.emit(tv.track.id)
        else:
            self.track_info.setText(t("tracks.empty"))
            self.contents.setRowCount(0)
            self._contents = []
        self._update_buttons()

    def _emit(self, fn) -> None:  # noqa: ANN001
        c = self.selected_content()
        if c is not None:
            fn(c)

    def _update_buttons(self) -> None:
        c = self.selected_content()
        self.study_btn.setEnabled(c is not None and c.skill_id is not None)
        self.start_btn.setEnabled(c is not None and c.started_at is None)
        self.studied_btn.setEnabled(c is not None and c.studied_at is None)
        self.link_btn.setEnabled(c is not None and bool(c.link))
