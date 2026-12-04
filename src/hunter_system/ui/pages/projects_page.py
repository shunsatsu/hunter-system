"""Páginas de Projetos e de Cursos/Certificações (Fase 4)."""

from __future__ import annotations

from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.services.practice_service import CourseView, ProjectView
from hunter_system.ui.formatting import format_day, format_size
from hunter_system.ui.pages.common import fit_columns, make_table, page_header


def _section(title: str, lines: list[str] | tuple[str, ...]) -> str:
    if not lines:
        return ""
    return f"<p><b>{escape(title)}</b></p><ul>" + "".join(f"<li>{escape(x)}</li>" for x in lines) + "</ul>"


def _para(title: str, text: str) -> str:
    return f"<p><b>{escape(title)}</b><br>{escape(text)}</p>" if text else ""


class ProjectsPage(QWidget):
    new_requested = Signal()
    edit_requested = Signal(str)
    attach_requested = Signal(str)
    complete_requested = Signal(str)
    state_requested = Signal(str, str)  # uuid, novo estado
    step_toggled = Signal(str, int, bool)  # uuid do projeto, id da etapa, feito
    open_link_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("projects.title"), t("projects.subtitle"))
        top = QHBoxLayout()
        self.summary = QLabel(objectName="muted")
        top.addWidget(self.summary)
        top.addStretch(1)
        self.new_btn = QPushButton(t("projects.new"))
        top.addWidget(self.new_btn)
        root.addLayout(top)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.list = QListWidget(objectName="plainList")
        self.list.setMinimumWidth(280)
        split.addWidget(self.list)
        detail = QFrame(objectName="panel")
        detail.setMinimumWidth(440)
        d = QVBoxLayout(detail)
        d.setContentsMargins(18, 14, 18, 14)
        self.name = QLabel(t("projects.pick"), objectName="levelLabel")
        self.name.setWordWrap(True)
        self.state = QLabel(objectName="systemLine")
        self.body = QTextBrowser()
        self.steps_label = QLabel(t("projects.steps"), objectName="sectionTitle")
        self.steps = QListWidget(objectName="plainList")
        self.steps.setMaximumHeight(160)
        row = QHBoxLayout()
        self.edit_btn = QPushButton(t("projects.edit"))
        self.attach_btn = QPushButton(t("projects.attach"))
        self.repo_btn = QPushButton(t("projects.open_repo"))
        self.activate_btn = QPushButton(t("projects.activate"))
        self.archive_btn = QPushButton(t("projects.archive"))
        self.complete_btn = QPushButton(t("projects.complete"), objectName="primary")
        for b in (self.edit_btn, self.attach_btn, self.repo_btn, self.archive_btn):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.activate_btn)
        row.addWidget(self.complete_btn)
        for w in (self.name, self.state, self.body, self.steps_label, self.steps):
            d.addWidget(w, 1 if w is self.body else 0)
        d.addLayout(row)
        split.addWidget(detail)
        split.setStretchFactor(1, 2)
        root.addWidget(split, 1)

        self._views: list[ProjectView] = []
        self._current: ProjectView | None = None
        self._wanted: str | None = None
        self._filling = False
        self._show(None)
        self.list.currentRowChanged.connect(self._on_row)
        self.steps.itemChanged.connect(self._on_step)
        self.new_btn.clicked.connect(self.new_requested)
        self.edit_btn.clicked.connect(lambda: self._emit(self.edit_requested))
        self.attach_btn.clicked.connect(lambda: self._emit(self.attach_requested))
        self.complete_btn.clicked.connect(lambda: self._emit(self.complete_requested))
        self.activate_btn.clicked.connect(lambda: self._emit_state("active"))
        self.archive_btn.clicked.connect(lambda: self._emit_state("archived"))
        self.repo_btn.clicked.connect(
            lambda: self._current and self.open_link_requested.emit(self._current.project.repository))

    def show_projects(self, views: list[ProjectView]) -> None:
        keep = self._wanted or (self._current.project.uuid if self._current else None)
        self._wanted = None
        self._views = views
        self.list.blockSignals(True)
        self.list.clear()
        for v in views:
            p = v.project
            done = sum(1 for s in v.steps if s.done_at)
            item = QListWidgetItem(t("projects.item", name=p.name, state=t(f"project.state.{p.state}"),
                                     done=done, total=len(v.steps)))
            if p.state in ("completed", "archived"):
                item.setForeground(Qt.GlobalColor.gray)
            self.list.addItem(item)
        self.list.blockSignals(False)
        active = sum(1 for v in views if v.project.state == "active")
        done = sum(1 for v in views if v.project.state == "completed")
        self.summary.setText(t("projects.summary", total=len(views), active=active, done=done))
        index = next((i for i, v in enumerate(views) if v.project.uuid == keep), -1)
        if index >= 0:
            self.list.setCurrentRow(index)
            self._show(views[index])
        else:
            self._show(None)

    def select_uuid(self, project_uuid: str) -> None:
        """Seleciona o projeto; se ele ainda não chegou na lista, seleciona na próxima carga."""
        for i, v in enumerate(self._views):
            if v.project.uuid == project_uuid:
                self.list.setCurrentRow(i)
                return
        self._wanted = project_uuid

    @property
    def current(self) -> ProjectView | None:
        return self._current

    def _show(self, v: ProjectView | None) -> None:
        self._current = v
        buttons = (self.edit_btn, self.attach_btn, self.repo_btn, self.activate_btn, self.archive_btn, self.complete_btn)
        if v is None:
            self.name.setText(t("projects.pick"))
            self.state.setText("")
            self.body.setHtml(_para("", t("projects.empty_hint")))
            self.steps.clear()
            self.steps_label.hide()
            self.steps.hide()
            for b in buttons:
                b.hide()
            return
        p = v.project
        self.name.setText(p.name)
        dates = []
        if p.started_on:
            dates.append(t("projects.started", day=format_day(p.started_on)))
        if p.finished_on:
            dates.append(t("projects.finished", day=format_day(p.finished_on)))
        self.state.setText(" · ".join([t(f"project.state.{p.state}"), *dates]))
        html = "".join([
            _para(t("projects.description"), p.description),
            _para(t("projects.technologies"), p.technologies),
            _para(t("projects.objectives"), p.objectives),
            _para(t("projects.competencies"), p.competencies),
            _para(t("projects.repository"), p.repository),
            _para(t("projects.documentation"), p.documentation),
            _section(t("projects.skills"), [s.name for s in v.skills]),
            _section(t("projects.attachments"), [f"{a.original_name} ({format_size(a.size)})" for a in v.attachments]),
        ])
        self.body.setHtml(html or _para("", t("projects.no_details")))
        editable = p.state in ("planned", "active")
        self._filling = True
        self.steps.clear()
        for s in v.steps:
            item = QListWidgetItem(s.title)
            item.setData(Qt.ItemDataRole.UserRole, s.id)
            flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if editable:
                flags |= Qt.ItemFlag.ItemIsUserCheckable
            item.setFlags(flags)
            item.setCheckState(Qt.CheckState.Checked if s.done_at else Qt.CheckState.Unchecked)
            self.steps.addItem(item)
        self._filling = False
        self.steps_label.setVisible(bool(v.steps))
        self.steps.setVisible(bool(v.steps))
        self.edit_btn.setVisible(editable)
        self.attach_btn.setVisible(p.state != "archived")
        self.repo_btn.setVisible(bool(p.repository))
        self.activate_btn.setVisible(p.state == "planned")
        self.archive_btn.setVisible(p.state != "archived")
        self.complete_btn.setVisible(editable)

    def _on_row(self, row: int) -> None:
        self._show(self._views[row] if 0 <= row < len(self._views) else None)

    def _on_step(self, item: QListWidgetItem) -> None:
        if self._filling or self._current is None:
            return
        self.step_toggled.emit(self._current.project.uuid, int(item.data(Qt.ItemDataRole.UserRole)),
                               item.checkState() == Qt.CheckState.Checked)

    def _emit(self, signal) -> None:  # noqa: ANN001
        if self._current is not None:
            signal.emit(self._current.project.uuid)

    def _emit_state(self, state: str) -> None:
        if self._current is not None:
            self.state_requested.emit(self._current.project.uuid, state)


class CoursesPage(QWidget):
    new_requested = Signal()
    edit_requested = Signal(str)
    attach_requested = Signal(str)
    open_link_requested = Signal(str)

    COLUMNS = ("name", "kind", "institution", "state", "hours", "finished")

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t("courses.title"), t("courses.subtitle"))
        top = QHBoxLayout()
        self.summary = QLabel(objectName="muted")
        top.addWidget(self.summary)
        top.addStretch(1)
        self.new_btn = QPushButton(t("courses.new"))
        self.edit_btn = QPushButton(t("courses.edit"))
        self.attach_btn = QPushButton(t("courses.attach"))
        self.link_btn = QPushButton(t("courses.open_link"))
        for b in (self.link_btn, self.attach_btn, self.edit_btn, self.new_btn):
            top.addWidget(b)
        root.addLayout(top)
        self.table = make_table([t(f"courses.col.{c}") for c in self.COLUMNS])
        root.addWidget(self.table, 1)
        self.detail = QLabel(objectName="muted")
        self.detail.setWordWrap(True)
        root.addWidget(self.detail)
        note = QLabel(t("courses.note"), objectName="muted")
        note.setWordWrap(True)
        root.addWidget(note)

        self._views: list[CourseView] = []
        self.table.itemSelectionChanged.connect(self._on_select)
        self.new_btn.clicked.connect(self.new_requested)
        self.edit_btn.clicked.connect(lambda: self._emit(self.edit_requested))
        self.attach_btn.clicked.connect(lambda: self._emit(self.attach_requested))
        self.link_btn.clicked.connect(lambda: self.current and self.open_link_requested.emit(self.current.course.link))
        self._on_select()

    def show_courses(self, views: list[CourseView]) -> None:
        self._views = views
        self.table.setRowCount(0)
        for v in views:
            c = v.course
            row = self.table.rowCount()
            self.table.insertRow(row)
            cells = (c.name, t(f"course.kind.{c.kind}"), " / ".join(x for x in (c.institution, c.platform) if x) or "—",
                     t(f"course.state.{c.state}"), str(c.hours) if c.hours else "—",
                     format_day(c.finished_on) if c.finished_on else "—")
            for col, text in enumerate(cells):
                self.table.setItem(row, col, QTableWidgetItem(text))
        fit_columns(self.table, 300)
        done = sum(1 for v in views if v.course.state == "completed")
        self.summary.setText(t("courses.summary", total=len(views), done=done))
        self._on_select()

    @property
    def current(self) -> CourseView | None:
        model = self.table.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(self._views):
            return None
        return self._views[rows[0].row()]

    def select_row(self, row: int) -> None:
        self.table.selectRow(row)

    def _on_select(self) -> None:
        v = self.current
        self.edit_btn.setEnabled(v is not None and v.course.state != "completed")
        self.attach_btn.setEnabled(v is not None)
        self.link_btn.setEnabled(v is not None and bool(v.course.link))
        if v is None:
            self.detail.setText("")
            return
        parts = []
        if v.course.discipline_name:
            parts.append(t("courses.detail_discipline", name=v.course.discipline_name))
        if v.skills:
            parts.append(t("courses.detail_skills", names=", ".join(s.name for s in v.skills)))
        if v.attachments:
            parts.append(t("courses.detail_attachments", names=", ".join(a.original_name for a in v.attachments)))
        if v.course.description:
            parts.append(v.course.description)
        self.detail.setText("\n".join(parts))

    def _emit(self, signal) -> None:  # noqa: ANN001
        v = self.current
        if v is not None:
            signal.emit(v.course.uuid)
