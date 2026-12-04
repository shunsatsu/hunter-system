from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QListWidget, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.persistence.audit import AuditEntry
from hunter_system.services.system_service import SystemStatus
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import page_header, set_state


class DashboardPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        page_header(layout, t("dashboard.title"), t("dashboard.subtitle"))

        # Fase 5: o que importa hoje, num relance.
        today = QFrame(objectName="panel")
        tg = QGridLayout(today)
        tg.setContentsMargins(20, 16, 20, 16)
        tg.setHorizontalSpacing(28)
        self.today: dict[str, tuple[QLabel, QLabel]] = {}
        for col, key in enumerate(("level", "missions", "reviews", "event", "unread")):
            value = QLabel("—", objectName="levelLabel" if key == "event" else "todayValue")
            caption = QLabel(t(f"dashboard.today.{key}"), objectName="fieldName")
            tg.addWidget(value, 0, col)
            tg.addWidget(caption, 1, col)
            tg.setColumnStretch(col, 1)
            self.today[key] = (value, caption)
        self.today_hint = QLabel(objectName="systemLine")
        self.today_hint.setWordWrap(True)
        tg.addWidget(self.today_hint, 2, 0, 1, 5)
        layout.addWidget(today)
        layout.addWidget(QLabel(t("dashboard.system"), objectName="sectionTitle"))

        panel = QFrame(objectName="panel")
        grid = QGridLayout(panel)
        grid.setContentsMargins(20, 16, 20, 16)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)

        self.values: dict[str, QLabel] = {}
        for row, key in enumerate(
            ("app_version", "schema", "integrity", "audit", "last_backup", "data_dir")
        ):
            grid.addWidget(QLabel(t(f"dashboard.{key}"), objectName="fieldName"), row, 0)
            value = QLabel(t("dashboard.loading"))
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(value, row, 1)
            self.values[key] = value
        grid.setColumnStretch(1, 1)
        layout.addWidget(panel)

        layout.addWidget(QLabel(t("dashboard.recent"), objectName="sectionTitle"))
        self.events = QListWidget(objectName="events")
        layout.addWidget(self.events, 1)

    # ------------------------------------------------------------------ hoje
    def show_character(self, ov) -> None:  # noqa: ANN001 — CharacterOverview
        value, caption = self.today["level"]
        if not ov.awakened:
            value.setText("—")
            self.today_hint.setText(t("dashboard.today.awaken"))
            return
        value.setText(t("dashboard.today.level_value", level=ov.level.level, rank=ov.rank or "—"))
        caption.setText(t("dashboard.today.level_caption", xp=ov.xp_today))
        self.today_hint.setText("")

    def show_missions(self, views) -> None:  # noqa: ANN001 — list[MissionView]
        daily = [v for v in views if v.template.kind == "daily"]
        open_daily = [v for v in daily if v.state in ("accepted", "in_progress")]
        done = sum(1 for v in daily if v.state == "completed")
        self.today["missions"][0].setText(t("dashboard.today.missions_value", done=done, total=len(daily)))
        self.today["missions"][0].setToolTip(chr(10).join(v.template.title for v in open_daily))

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
