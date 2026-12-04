"""Página de missões (diárias, principais, secundárias, especiais, ocultas) e de Dungeons/Boss.

A mesma classe serve aos dois grupos: a lista à esquerda e o detalhe à direita,
com etapas marcáveis e os botões de ciclo de vida (aceitar, concluir, cancelar,
arquivar). A página só emite sinais; o controlador de prática decide o resto.
"""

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
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.content.practice_seed import ITEMS
from hunter_system.i18n import t
from hunter_system.services.practice_service import MissionDetail, MissionView
from hunter_system.ui.formatting import format_datetime, format_size
from hunter_system.ui.pages.common import page_header

_ITEM_NAMES = {i.code: i.name for i in ITEMS}


def mission_line(v: MissionView) -> str:
    return t("missions.item", kind=t(f"mission.kind.{v.template.kind}"), title=v.template.title,
             state=t(f"mission.state.{v.state}"))


class MissionsPage(QWidget):
    mission_selected = Signal(str)  # chave
    accept_requested = Signal(str)
    complete_requested = Signal(str)
    cancel_requested = Signal(str)
    archive_requested = Signal(str)
    step_toggled = Signal(str, int)  # uuid, etapa
    new_requested = Signal()

    def __init__(self, group: str) -> None:
        super().__init__()
        self.group = group
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        page_header(root, t(f"{group}.title"), t(f"{group}.subtitle"))

        top = QHBoxLayout()
        self.summary = QLabel(objectName="muted")
        top.addWidget(self.summary)
        top.addStretch(1)
        self.new_btn = QPushButton(t("missions.new"))
        self.new_btn.setVisible(group == "missions")
        top.addWidget(self.new_btn)
        root.addLayout(top)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.list = QListWidget(objectName="plainList")
        self.list.setMinimumWidth(320)
        split.addWidget(self.list)

        detail = QFrame(objectName="panel")
        detail.setMinimumWidth(440)
        d = QVBoxLayout(detail)
        d.setContentsMargins(18, 14, 18, 14)
        d.setSpacing(6)
        self.title = QLabel(t("missions.pick"), objectName="levelLabel")
        self.title.setWordWrap(True)
        self.state = QLabel(objectName="systemLine")
        self.body = QTextBrowser()
        self.body.setOpenExternalLinks(False)
        self.steps_label = QLabel(t("missions.steps"), objectName="sectionTitle")
        self.steps = QListWidget(objectName="plainList")
        self.steps.setMaximumHeight(150)
        buttons = QHBoxLayout()
        self.accept_btn = QPushButton(t("missions.accept"), objectName="primary")
        self.complete_btn = QPushButton(t("missions.complete"), objectName="primary")
        self.cancel_btn = QPushButton(t("missions.cancel"))
        self.archive_btn = QPushButton(t("missions.archive"))
        for b in (self.cancel_btn, self.archive_btn):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(self.accept_btn)
        buttons.addWidget(self.complete_btn)
        for w in (self.title, self.state, self.body, self.steps_label, self.steps):
            d.addWidget(w, 1 if w is self.body else 0)
        d.addLayout(buttons)
        split.addWidget(detail)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        root.addWidget(split, 1)

        self._views: list[MissionView] = []
        self._detail: MissionDetail | None = None
        self._filling = False
        self._clear_detail()
        self.list.currentRowChanged.connect(self._on_row)
        self.steps.itemChanged.connect(self._on_step)
        self.new_btn.clicked.connect(self.new_requested)
        self.accept_btn.clicked.connect(lambda: self._emit(self.accept_requested))
        self.complete_btn.clicked.connect(lambda: self._emit(self.complete_requested))
        self.cancel_btn.clicked.connect(lambda: self._emit(self.cancel_requested, need_mission=True))
        self.archive_btn.clicked.connect(lambda: self._emit(self.archive_requested, need_mission=True))

    # ------------------------------------------------------------------ dados
    @property
    def current_key(self) -> str | None:
        return self._detail.view.key if self._detail else None

    def show_missions(self, views: list[MissionView]) -> None:
        keep = self.current_key
        self._views = views
        self.list.blockSignals(True)
        self.list.clear()
        open_count = 0
        for v in views:
            item = QListWidgetItem(mission_line(v))
            item.setToolTip(mission_line(v) + "\n" + v.template.description)
            if v.state in ("completed", "expired", "cancelled", "locked"):
                item.setForeground(Qt.GlobalColor.gray)
            if v.state in ("accepted", "in_progress"):
                open_count += 1
            self.list.addItem(item)
        self.list.blockSignals(False)
        self.summary.setText(t("missions.summary", total=len(views), open=open_count))
        # A chave muda de "tpl:<id>" para o uuid quando a missão é aceita: procura pelos dois.
        index = next((i for i, v in enumerate(views) if v.key == keep), -1)
        if index < 0 and self._detail is not None:
            tid = self._detail.view.template.id
            index = next((i for i, v in enumerate(views) if v.template.id == tid and v.state != "archived"), -1)
        if index >= 0:
            self.list.setCurrentRow(index)  # dispara o recarregamento do detalhe
        else:
            self._clear_detail()

    def select_key(self, key: str) -> bool:
        for i, v in enumerate(self._views):
            if v.key == key:
                self.list.setCurrentRow(i)
                return True
        return False

    def keys(self) -> list[str]:
        return [v.key for v in self._views]

    def view_for(self, key: str) -> MissionView | None:
        return next((v for v in self._views if v.key == key), None)

    def show_detail(self, detail: MissionDetail) -> None:
        self._detail = detail
        v = detail.view
        tpl = v.template
        self.title.setText(tpl.title)
        self.state.setText(t("missions.state_line", kind=t(f"mission.kind.{tpl.kind}"),
                             state=t(f"mission.state.{v.state}"), difficulty="★" * tpl.difficulty))
        self.body.setHtml(self._html(detail))
        self._filling = True
        self.steps.clear()
        done = v.mission.steps_done if v.mission else frozenset()
        can_mark = v.can_complete
        for i, step in enumerate(tpl.steps):
            item = QListWidgetItem(step)
            flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if can_mark and i not in done:
                flags |= Qt.ItemFlag.ItemIsUserCheckable
            item.setFlags(flags)
            if can_mark or i in done:  # sem caixa de marcação enquanto a missão não foi aceita
                item.setCheckState(Qt.CheckState.Checked if i in done else Qt.CheckState.Unchecked)
            else:
                item.setText(f"•  {step}")
            self.steps.addItem(item)
        self._filling = False
        self.steps_label.setVisible(bool(tpl.steps))
        self.steps.setVisible(bool(tpl.steps))
        self.accept_btn.setVisible(v.can_accept)
        self.complete_btn.setVisible(v.can_complete)
        self.cancel_btn.setVisible(v.can_cancel)
        self.archive_btn.setVisible(v.can_archive)

    def _html(self, detail: MissionDetail) -> str:
        v = detail.view
        tpl = v.template
        parts = [f"<p>{escape(tpl.description)}</p>"]

        def section(title: str, lines: list[str] | tuple[str, ...]) -> None:
            if lines:
                items = "".join(f"<li>{escape(x)}</li>" for x in lines)
                parts.append(f"<p><b>{escape(title)}</b></p><ul>{items}</ul>")

        def para(title: str, text: str) -> None:
            if text:
                parts.append(f"<p><b>{escape(title)}</b><br>{escape(text)}</p>")

        para(t("missions.context"), tpl.context)
        para(t("missions.objective"), tpl.objective)
        if tpl.discipline_name:
            para(t("missions.discipline"), tpl.discipline_name)
        section(t("missions.skills"), detail.skill_names)
        if v.criteria:
            section(t("missions.requirements") if v.state == "locked" or tpl.kind != "daily"
                    else t("missions.daily_check"), v.criteria)
        section(t("missions.resources"), tpl.resources)
        para(t("missions.completion"), tpl.completion)
        rewards = [t("missions.reward_xp", xp=v.reward_xp)]
        rewards += [t("missions.reward_item", name=_ITEM_NAMES.get(c, c)) for c in v.reward_items]
        section(t("missions.rewards"), rewards)
        m = v.mission
        if m is not None and m.discovered_reason:
            para(t("missions.discovered"), m.discovered_reason)
        if m is not None and m.report:
            report = m.report
            lines = [str(report.get("text", ""))] if report.get("text") else []
            if report.get("link"):
                lines.append(t("missions.report_link", link=report["link"]))
            if report.get("rubric"):
                scores = ", ".join(f"{t(f'rubric.{k}')}: {n}" for k, n in report["rubric"].items())
                lines.append(t("missions.report_rubric", scores=scores))
            section(t("missions.report"), lines)
        if detail.attachments:
            section(t("missions.attachments"),
                    [f"{a.original_name} ({format_size(a.size)})" for a in detail.attachments])
        if detail.events:
            section(t("missions.history"), [
                f"{format_datetime(e.at)} — {t(f'mission.state.{e.to_state}')}" + (f": {e.note}" if e.note else "")
                for e in detail.events
            ])
        return "".join(parts)

    def _clear_detail(self) -> None:
        self._detail = None
        self.title.setText(t("missions.pick"))
        self.state.setText("")
        self.body.setHtml("")
        self.steps.clear()
        self.steps_label.hide()
        self.steps.hide()
        for b in (self.accept_btn, self.complete_btn, self.cancel_btn, self.archive_btn):
            b.hide()

    # ------------------------------------------------------------------ eventos
    def _on_row(self, row: int) -> None:
        if 0 <= row < len(self._views):
            self.mission_selected.emit(self._views[row].key)

    def _on_step(self, item: QListWidgetItem) -> None:
        if self._filling or self._detail is None or self._detail.view.mission is None:
            return
        if item.checkState() == Qt.CheckState.Checked:
            self.step_toggled.emit(self._detail.view.mission.uuid, self.steps.row(item))

    def _emit(self, signal, *, need_mission: bool = False) -> None:  # noqa: ANN001
        if self._detail is None:
            return
        v = self._detail.view
        if need_mission:
            if v.mission is not None:
                signal.emit(v.mission.uuid)
        else:
            signal.emit(v.key)
