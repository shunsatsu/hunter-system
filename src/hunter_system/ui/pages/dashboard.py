"""Painel (v0.8.0): as janelas do Sistema do modelo A3 — STATUS, MISSÃO DIÁRIA, PORTAIS — e o estado do app."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QScrollArea, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.persistence.audit import AuditEntry
from hunter_system.services.system_service import SystemStatus
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import set_state
from hunter_system.ui.widgets.rpg import GateRow, QuestRow, RewardTag, RpgWindow, clear_layout, s, section_label
from hunter_system.ui.widgets.status_window import StatusWindow

MAX_GATES = 4
MAX_LOCKED_GATES = 2
WIDE_MIN = 960  # abaixo desta largura (já com o zoom) as janelas ficam numa coluna só
RANK_BY_DIFFICULTY = "EDCBA"


def quest_progress(v) -> tuple[int, int]:  # noqa: ANN001 — MissionView
    """[feito/total] de uma missão: etapas marcadas, ou 1/1 quando concluída."""
    steps = len(v.template.steps)
    if v.state == "completed":
        return (steps, steps) if steps else (1, 1)
    if steps and v.mission is not None:
        return len(v.mission.steps_done), steps
    return 0, max(1, steps)


def lab_rank(minutes: int) -> str:
    return "E" if minutes <= 20 else "D" if minutes <= 40 else "C"


class DashboardPage(QWidget):
    lab_requested = Signal(str)  # chave do laboratório
    mission_requested = Signal(str)  # chave da dungeon/boss

    def __init__(self) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(objectName="pageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)
        inner = QWidget(objectName="pageInner")
        scroll.setWidget(inner)
        grid = QGridLayout(inner)
        grid.setContentsMargins(18, 14, 18, 14)
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(20)
        self._grid = grid
        self._wide: bool | None = None

        # STATUS -----------------------------------------------------------
        self.status = StatusWindow()
        self.awaken_hint = QLabel(t("dashboard.today.awaken"), objectName="systemLine")
        self.awaken_hint.setWordWrap(True)
        self.awaken_hint.hide()
        self.status.body.insertWidget(0, self.awaken_hint)

        # MISSÃO DIÁRIA ----------------------------------------------------
        self.quests_window = RpgWindow(t("dashboard.daily_window"))
        qb = self.quests_window.body
        qb.addWidget(QLabel(t("dashboard.daily_heading"), objectName="windowHeading"))
        self.quests = QVBoxLayout()
        self.quests.setSpacing(0)
        qb.addLayout(self.quests)
        qb.addWidget(section_label(t("dashboard.rewards")))
        self.rewards = QHBoxLayout()
        self.rewards.setSpacing(10)
        qb.addLayout(self.rewards)
        warn = QLabel(t("dashboard.daily_warn"), objectName="muted")
        warn.setWordWrap(True)
        qb.addWidget(warn)

        # PORTAIS ----------------------------------------------------------
        self.gates_window = RpgWindow(t("dashboard.gates_window"))
        self.gates = QVBoxLayout()
        self.gates.setSpacing(0)
        self.gates_window.body.addLayout(self.gates)
        self.gates_window.body.addStretch(1)

        # SISTEMA ----------------------------------------------------------
        self.system_window = system = RpgWindow(t("dashboard.system_window"))
        sb = system.body
        today = QHBoxLayout()
        today.setSpacing(28)
        self.today: dict[str, tuple[QLabel, QLabel]] = {}
        for key in ("level", "missions", "reviews", "event", "unread"):
            box = QVBoxLayout()
            box.setSpacing(0)
            value = QLabel("—", objectName="levelLabel" if key == "event" else "todayValue")
            caption = QLabel(t(f"dashboard.today.{key}"), objectName="fieldName")
            box.addWidget(value)
            box.addWidget(caption)
            today.addLayout(box, 1)
            self.today[key] = (value, caption)
        sb.addLayout(today)
        self.today_hint = self.awaken_hint  # compatibilidade: dica de Despertar pendente

        details = QGridLayout()
        details.setHorizontalSpacing(24)
        details.setVerticalSpacing(6)
        self.values: dict[str, QLabel] = {}
        for i, key in enumerate(("app_version", "schema", "integrity", "audit", "last_backup", "data_dir")):
            row, col = i // 2, (i % 2) * 2
            details.addWidget(QLabel(t(f"dashboard.{key}"), objectName="fieldName"), row, col)
            value = QLabel(t("dashboard.loading"))
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            details.addWidget(value, row, col + 1)
            self.values[key] = value
        details.setColumnStretch(1, 1)
        details.setColumnStretch(3, 1)
        sb.addWidget(section_label(t("dashboard.system")))
        sb.addLayout(details)
        sb.addWidget(section_label(t("dashboard.recent")))
        self.events = QListWidget(objectName="events")
        self.events.setMinimumHeight(110)
        self.events.setMaximumHeight(170)
        sb.addWidget(self.events)
        self._arrange(True)

        self._streak = 0
        self._daily: list = []
        self._labs: list = []
        self._dungeons: list = []
        self._render_quests()
        self._render_gates()

    # ------------------------------------------------------------------ disposição
    def _arrange(self, wide: bool) -> None:
        """Larga: STATUS à esquerda, MISSÃO DIÁRIA e PORTAIS à direita (modelo A3). Estreita: uma coluna."""
        if wide == self._wide:
            return
        self._wide = wide
        g = self._grid
        for w in (self.status, self.quests_window, self.gates_window, self.system_window):
            g.removeWidget(w)
        if wide:
            g.addWidget(self.status, 0, 0, 2, 1)
            g.addWidget(self.quests_window, 0, 1)
            g.addWidget(self.gates_window, 1, 1)
            g.addWidget(self.system_window, 2, 0, 1, 2)
            g.setColumnStretch(0, 125)
            g.setColumnStretch(1, 100)
        else:
            for row, w in enumerate((self.status, self.quests_window, self.gates_window, self.system_window)):
                g.addWidget(w, row, 0, 1, 2)
            g.setColumnStretch(0, 1)
            g.setColumnStretch(1, 0)
        for row in range(6):
            g.setRowStretch(row, 0)
        g.setRowStretch(5, 1)

    def rescaled(self) -> None:
        """O zoom mudou: a largura mínima para duas colunas também muda."""
        self._arrange(self.width() >= s(WIDE_MIN))

    def is_wide(self) -> bool:
        return bool(self._wide)

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802
        self._arrange(self.width() >= s(WIDE_MIN))
        super().resizeEvent(event)

    # ------------------------------------------------------------------ STATUS
    def show_character(self, ov) -> None:  # noqa: ANN001 — CharacterOverview
        value, caption = self.today["level"]
        self.awaken_hint.setVisible(not ov.awakened)
        if not ov.awakened:
            value.setText("—")
            return
        self.status.show_overview(ov)
        value.setText(t("dashboard.today.level_value", level=ov.level.level, rank=ov.rank or "—"))
        caption.setText(t("dashboard.today.level_caption", xp=ov.xp_today))
        if ov.streak != self._streak:
            self._streak = ov.streak
            self._render_rewards()

    def show_profile(self, profile) -> None:  # noqa: ANN001 — Profile
        self.status.show_profile(profile)

    def show_collection(self, collection) -> None:  # noqa: ANN001 — Collection
        self.status.show_collection(collection)

    # ------------------------------------------------------------------ MISSÃO DIÁRIA
    def show_missions(self, views) -> None:  # noqa: ANN001 — list[MissionView]
        daily = [v for v in views if v.template.kind == "daily" and v.state not in ("archived", "cancelled")]
        open_daily = [v for v in daily if v.state in ("accepted", "in_progress")]
        done = sum(1 for v in daily if v.state == "completed")
        self.today["missions"][0].setText(t("dashboard.today.missions_value", done=done, total=len(daily)))
        self.today["missions"][0].setToolTip(chr(10).join(v.template.title for v in open_daily))
        self._daily = daily
        self._render_quests()

    def _render_quests(self) -> None:
        clear_layout(self.quests)
        if not self._daily:
            empty = QLabel(t("dashboard.no_daily"), objectName="muted")
            empty.setWordWrap(True)
            self.quests.addWidget(empty)
        for v in self._daily:
            done, total = quest_progress(v)
            row = QuestRow(v.template.title, done, total)
            row.setToolTip(v.template.description)
            self.quests.addWidget(row)
        self._render_rewards()

    def _render_rewards(self) -> None:
        clear_layout(self.rewards)
        xp = sum(v.reward_xp for v in self._daily)
        items = sorted({i for v in self._daily for i in v.reward_items})
        if xp:
            self.rewards.addWidget(RewardTag(f"+{xp} XP"))
        for item in items[:2]:
            self.rewards.addWidget(RewardTag(item))
        self.rewards.addWidget(RewardTag(t("dashboard.streak", days=self._streak)))
        self.rewards.addStretch(1)

    def reward_texts(self) -> list[str]:
        return [w.text() for i in range(self.rewards.count()) if (w := self.rewards.itemAt(i).widget())]

    def quest_texts(self) -> list[str]:
        return [f"{w.title.text()} {w.count.text()}" for i in range(self.quests.count())
                if isinstance(w := self.quests.itemAt(i).widget(), QuestRow)]

    # ------------------------------------------------------------------ PORTAIS
    def show_labs(self, overview) -> None:  # noqa: ANN001 — LabOverview
        self._labs = [v for v in overview.labs if v.status == "due"]
        self._render_gates()

    def show_dungeons(self, views) -> None:  # noqa: ANN001 — list[MissionView]
        order = {"in_progress": 0, "accepted": 1, "available": 2, "locked": 3}  # bloqueadas mostram o requisito
        ready = sorted((v for v in views if v.state in order and v.state != "locked"), key=lambda v: order[v.state])
        locked = [v for v in views if v.state == "locked"][:MAX_LOCKED_GATES]
        self._dungeons = ready + locked
        self._render_gates()

    def _render_gates(self) -> None:
        clear_layout(self.gates)
        shown = 0
        for lab in self._labs[:2]:
            row = GateRow(lab_rank(lab.lab.minutes), t("dashboard.gate_lab", title=lab.lab.title),
                          t("dashboard.gate_lab_due", discipline=lab.discipline_name), t("dashboard.enter"))
            row.entered.connect(lambda k=lab.lab.key: self.lab_requested.emit(k))
            self.gates.addWidget(row)
            shown += 1
        for v in self._dungeons[: MAX_GATES - shown]:
            d = max(1, min(5, v.template.difficulty))
            kind = t("dashboard.gate_boss" if v.template.kind == "boss" else "dashboard.gate_dungeon",
                     title=v.template.title)
            sub = t(f"mission.state.{v.state}")
            done, total = quest_progress(v)
            if len(v.template.steps) and v.state in ("accepted", "in_progress"):
                sub += " · " + t("dashboard.gate_steps", done=done, total=total)
            if v.state == "locked" and v.criteria:
                sub += f" · {v.criteria[0]}"
            elif v.template.discipline_name:
                sub += f" · {v.template.discipline_name}"
            button = t("dashboard.view") if v.state == "locked" else t("dashboard.enter")
            row = GateRow(RANK_BY_DIFFICULTY[d - 1], kind, sub, button)
            row.entered.connect(lambda k=v.key: self.mission_requested.emit(k))
            self.gates.addWidget(row)
            shown += 1
        if not shown:
            empty = QLabel(t("dashboard.no_gates"), objectName="muted")
            empty.setWordWrap(True)
            self.gates.addWidget(empty)

    def gate_titles(self) -> list[str]:
        return [w.title.text() for i in range(self.gates.count())
                if isinstance(w := self.gates.itemAt(i).widget(), GateRow)]

    # ------------------------------------------------------------------ SISTEMA
    def show_reviews(self, summary) -> None:  # noqa: ANN001 — ReviewSummary
        self.today["reviews"][0].setText(str(summary.due))

    def show_event(self, overview) -> None:  # noqa: ANN001 — EventsOverview
        cur = overview.current
        self.today["event"][0].setText(cur.template.name if cur else "—")
        self.today["event"][0].setToolTip(cur.template.description if cur else "")

    def show_unread(self, count: int) -> None:
        self.today["unread"][0].setText(str(count))

    def show_status(self, status: SystemStatus) -> None:
        v = self.values
        v["app_version"].setText(status.app_version)
        v["schema"].setText(
            t("dashboard.schema_value", current=status.schema_version, latest=status.latest_schema_version)
        )
        if status.integrity_problems:
            v["integrity"].setText(t("dashboard.problem"))
            set_state(v["integrity"], "bad")
        else:
            v["integrity"].setText(t("dashboard.ok"))
            set_state(v["integrity"], "ok")
        if status.audit_problems:
            v["audit"].setText(t("dashboard.audit_bad", count=len(status.audit_problems)))
            v["audit"].setToolTip("\n".join(status.audit_problems))
            set_state(v["audit"], "bad")
        else:
            v["audit"].setText(t("dashboard.audit_ok", count=status.audit_events))
            v["audit"].setToolTip("")
            set_state(v["audit"], "ok")
        if status.last_backup is not None:
            v["last_backup"].setText(
                f"{format_datetime(status.last_backup.created_at)} — "
                f"{t('backup.reason.' + status.last_backup.reason)}"
            )
        else:
            v["last_backup"].setText(t("dashboard.no_backup"))
        v["data_dir"].setText(str(status.data_dir))

    def show_events(self, events: list[AuditEntry]) -> None:
        self.events.clear()
        for e in events:
            self.events.addItem(f"{format_datetime(e.occurred_at)}   {e.event_type}   ({e.origin})")
