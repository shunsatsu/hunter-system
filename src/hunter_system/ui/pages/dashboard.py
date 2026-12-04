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
