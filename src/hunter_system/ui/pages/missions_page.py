"""Página de missões (diárias, principais, secundárias, especiais, ocultas) e de Dungeons/Boss.

A mesma classe serve aos dois grupos: a lista à esquerda e o detalhe à direita,
com etapas marcáveis e os botões de ciclo de vida (aceitar, concluir, cancelar,
arquivar). A página só emite sinais; o controlador de prática decide o resto.
"""

from __future__ import annotations

from html import escape

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.content.practice_seed import ITEMS
from hunter_system.i18n import t
from hunter_system.services.practice_service import MissionDetail, MissionView
from hunter_system.ui.formatting import format_datetime, format_size
from hunter_system.ui.widgets.rpg import (
    Chips,
    GateCircle,
    RewardTag,
    RpgWindow,
    StagePath,
    bare_page,
    clear_layout,
    section_label,
)
from hunter_system.ui.widgets.rpg_delegates import (
    DATA_ROLE,
    DungeonCardDelegate,
    MissionRowDelegate,
    mission_rank,
)

_ITEM_NAMES = {i.code: i.name for i in ITEMS}

# filtros em chips: chave → estados/tipos que entram
MISSION_FILTERS = ("all", "daily", "main", "side", "special")
DUNGEON_FILTERS = ("open", "locked", "done", "all")
OPEN_STATES = ("available", "accepted", "in_progress")


def mission_line(v: MissionView) -> str:
    return t("missions.item", kind=t(f"mission.kind.{v.template.kind}"), title=v.template.title,
             state=t(f"mission.state.{v.state}"))


def passes(group: str, key: str, v: MissionView) -> bool:
    """A missão aparece no filtro escolhido?"""
    if key == "all":
        return True
    if group == "dungeons":
        return {"open": v.state in OPEN_STATES, "locked": v.state == "locked",
                "done": v.state == "completed"}.get(key, True)
    if key == "special":
        return v.template.kind in ("special", "hidden")
    return v.template.kind == key


class MissionsPage(QWidget):
    """v0.8.0: janelas do Sistema — lista (linhas ou cartões de portal) + detalhe (modelo aprovado)."""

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
        dungeons = group == "dungeons"
        root = bare_page(self)

        # lista ----------------------------------------------------------------
        filters = DUNGEON_FILTERS if dungeons else MISSION_FILTERS
        self.chips = Chips([(k, t(f"{group}.filter.{k}")) for k in filters])
        top = QHBoxLayout()
        self.summary = QLabel(objectName="muted")
        top.addWidget(self.summary)
        top.addStretch(1)
        self.new_btn = QPushButton(t("missions.new"))
        self.new_btn.setVisible(not dungeons)
        top.addWidget(self.new_btn)
        self.list = QListWidget(objectName="rpgList")
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        if dungeons:
            self.list.setViewMode(QListView.ViewMode.IconMode)
            self.list.setResizeMode(QListView.ResizeMode.Adjust)
            self.list.setMovement(QListView.Movement.Static)
            self.list.setUniformItemSizes(True)
            self.list.setItemDelegate(DungeonCardDelegate(self.list))
        else:
            self.list.setItemDelegate(MissionRowDelegate(self.list))
        self.list.setMinimumWidth(360)
        left = RpgWindow(t(f"{group}.window"))
        left.body.addWidget(self.chips)
        left.body.addLayout(top)
        left.body.addWidget(self.list, 1)
        root.addWidget(left, 3)

        # detalhe --------------------------------------------------------------
        right = RpgWindow(t(f"{group}.detail_window"))
        right.setMinimumWidth(400)
        d = right.body
        head = QHBoxLayout()
        head.setSpacing(14)
        self.rank_circle = GateCircle("E")
        self.rank_circle.setVisible(False)
        head.addWidget(self.rank_circle)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.title = QLabel(t("missions.pick"), objectName="detailTitle")
        self.title.setWordWrap(True)
        self.state = QLabel(objectName="detailState")
        self.state.setWordWrap(True)
        titles.addWidget(self.title)
        titles.addWidget(self.state)
        head.addLayout(titles, 1)
        d.addLayout(head)
        self.path = StagePath()
        self.path.setVisible(False)
        d.addWidget(self.path)
        self.steps_label = section_label(t("missions.steps"))
        self.steps = QListWidget(objectName="stepList")
        self.steps.setMaximumHeight(170)
        d.addWidget(self.steps_label)
        d.addWidget(self.steps)
        self.rewards_label = section_label(t("missions.rewards"))
        self.rewards = QHBoxLayout()
        self.rewards.setSpacing(8)
        d.addWidget(self.rewards_label)
        d.addLayout(self.rewards)
        self.body = QTextBrowser(objectName="detailBody")
        self.body.setOpenExternalLinks(False)
        d.addWidget(self.body, 1)
        buttons = QHBoxLayout()
        self.accept_btn = QPushButton(t("missions.accept").upper(), objectName="primary")
        self.complete_btn = QPushButton(t("missions.complete").upper(), objectName="primary")
        self.cancel_btn = QPushButton(t("missions.cancel").upper())
        self.archive_btn = QPushButton(t("missions.archive").upper())
        buttons.addWidget(self.accept_btn)
        buttons.addWidget(self.complete_btn)
        buttons.addWidget(self.cancel_btn)
        buttons.addWidget(self.archive_btn)
        buttons.addStretch(1)
        d.addLayout(buttons)
        root.addWidget(right, 2)

        self._views: list[MissionView] = []
        self._detail: MissionDetail | None = None
        self._filling = False
        self._clear_detail()
        self.list.currentRowChanged.connect(self._on_row)
        self.steps.itemChanged.connect(self._on_step)
        self.chips.changed.connect(lambda _k: self._apply_filter())
        self.new_btn.clicked.connect(self.new_requested)
        self.accept_btn.clicked.connect(lambda: self._emit(self.accept_requested))
        self.complete_btn.clicked.connect(lambda: self._emit(self.complete_requested))
        self.cancel_btn.clicked.connect(lambda: self._emit(self.cancel_requested, need_mission=True))
        self.archive_btn.clicked.connect(lambda: self._emit(self.archive_requested, need_mission=True))

    # ------------------------------------------------------------------ dados
    @property
    def current_key(self) -> str | None:
        return self._detail.view.key if self._detail else None

    def rescaled(self) -> None:
        if self.group == "dungeons":
            self.list.setGridSize(DungeonCardDelegate.card_size())
        self.list.doItemsLayout()

    def show_missions(self, views: list[MissionView]) -> None:
        keep = self.current_key
        self._views = views
        self.list.blockSignals(True)
        self.list.clear()
        if self.group == "dungeons":
            self.list.setGridSize(DungeonCardDelegate.card_size())
        open_count = 0
        for v in views:
            item = QListWidgetItem(mission_line(v))
            item.setData(DATA_ROLE, v)
            item.setToolTip(mission_line(v) + "\n" + v.template.description)
            if self.group == "dungeons":
                item.setSizeHint(QSize(DungeonCardDelegate.card_size()))
            if v.state in OPEN_STATES[1:]:
                open_count += 1
            self.list.addItem(item)
        self.list.blockSignals(False)
        self.summary.setText(t("missions.summary", total=len(views), open=open_count))
        counts = {k: sum(passes(self.group, k, v) for v in views) for k in self.chips.buttons}
        for k, n in counts.items():
            self.chips.set_label(k, f"{t(f'{self.group}.filter.{k}')} ({n})")
        if counts.get(self.chips.current(), 0) == 0 and self.chips.current() != "all":
            self.chips.set_current("all")  # nada nesse filtro: mostra tudo em vez de uma lista vazia
        self._apply_filter(select=False)
        # A chave muda de "tpl:<id>" para o uuid quando a missão é aceita: procura pelos dois.
        index = next((i for i, v in enumerate(views) if v.key == keep), -1)
        if index < 0 and self._detail is not None:
            tid = self._detail.view.template.id
            index = next((i for i, v in enumerate(views) if v.template.id == tid and v.state != "archived"), -1)
        if index < 0 and keep is None:
            index = next((i for i in range(len(views)) if not self.list.isRowHidden(i)), -1)
        if index >= 0:
            self._reveal(index)
            self.list.setCurrentRow(index)  # dispara o recarregamento do detalhe
        else:
            self._clear_detail()

    def _apply_filter(self, select: bool = True) -> None:  # noqa: ARG002
        key = self.chips.current()
        for i, v in enumerate(self._views):
            self.list.setRowHidden(i, not passes(self.group, key, v))

    def _reveal(self, index: int) -> None:
        """Se a linha estiver escondida pelo filtro, volta para "Todas"."""
        if self.list.isRowHidden(index):
            self.chips.set_current("all")
            self._apply_filter()

    def visible_keys(self) -> list[str]:
        return [v.key for i, v in enumerate(self._views) if not self.list.isRowHidden(i)]

    def select_key(self, key: str) -> bool:
        for i, v in enumerate(self._views):
            if v.key == key:
                self._reveal(i)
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
        dungeon = self.group == "dungeons"
        self.rank_circle.rank = mission_rank(v)
        self.rank_circle.setVisible(dungeon)
        self.rank_circle.update()
        done_steps = v.mission.steps_done if v.mission else frozenset()
        if v.state == "completed":
            done_steps = frozenset(range(len(tpl.steps)))
        self.path.set_stages(len(tpl.steps) if dungeon else 0, done_steps, boss=tpl.kind == "boss")
        clear_layout(self.rewards)
        tags = [t("missions.reward_xp", xp=v.reward_xp)] if v.reward_xp else []
        tags += [_ITEM_NAMES.get(c, c) for c in v.reward_items]
        for tag in tags:
            self.rewards.addWidget(RewardTag(tag))
        self.rewards.addStretch(1)
        self.rewards_label.setVisible(bool(tags))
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
        self.rank_circle.hide()
        self.path.set_stages(0, frozenset())
        clear_layout(self.rewards)
        self.rewards_label.hide()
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
