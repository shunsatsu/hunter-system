from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from hunter_system.bootstrap.settings import RETENTION_MAX, RETENTION_MIN, Settings
from hunter_system.i18n import t
from hunter_system.services.progression_service import DAILY_CAP_MAX
from hunter_system.ui.pages.common import page_header


class SettingsPage(QWidget):
    save_requested = Signal(object)  # Settings
    daily_cap_save_requested = Signal(int)

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(10)
        page_header(layout, t("settings.title"), t("settings.subtitle"))

        layout.addWidget(QLabel(t("settings.section.visual"), objectName="sectionTitle"))
        self.animations = QCheckBox(t("settings.animations"))
        self.reduce_effects = QCheckBox(t("settings.reduce_effects"))
        layout.addWidget(self.animations)
        layout.addWidget(self.reduce_effects)

        layout.addWidget(QLabel(t("settings.section.backup"), objectName="sectionTitle"))
        self.auto_backup = QCheckBox(t("settings.auto_backup"))
        layout.addWidget(self.auto_backup)
        row = QHBoxLayout()
        row.addWidget(QLabel(t("settings.retention")))
        self.retention = QSpinBox()
        self.retention.setRange(RETENTION_MIN, RETENTION_MAX)
        row.addWidget(self.retention)
        row.addStretch(1)
        layout.addLayout(row)
        hint = QLabel(t("settings.retention_hint"), objectName="muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.save_btn = QPushButton(t("settings.save"), objectName="primary")
        buttons = QHBoxLayout()
        buttons.addWidget(self.save_btn)
        buttons.addStretch(1)
        layout.addSpacing(8)
        layout.addLayout(buttons)

        # Progressão: guardada no banco e auditada (não no settings.json).
        layout.addSpacing(12)
        layout.addWidget(QLabel(t("settings.section.progression"), objectName="sectionTitle"))
        cap_row = QHBoxLayout()
        cap_row.addWidget(QLabel(t("settings.daily_cap")))
        self.daily_cap = QSpinBox()
        self.daily_cap.setRange(0, DAILY_CAP_MAX)
        self.daily_cap.setSingleStep(50)
        self.daily_cap.setSpecialValueText(t("settings.daily_cap_none"))
        self.daily_cap.setEnabled(False)
        cap_row.addWidget(self.daily_cap)
        self.cap_btn = QPushButton(t("settings.daily_cap_save"))
        self.cap_btn.setEnabled(False)
        cap_row.addWidget(self.cap_btn)
        cap_row.addStretch(1)
        layout.addLayout(cap_row)
        cap_hint = QLabel(t("settings.daily_cap_hint"), objectName="muted")
        cap_hint.setWordWrap(True)
        layout.addWidget(cap_hint)
        layout.addStretch(1)

        self.save_btn.clicked.connect(lambda: self.save_requested.emit(self.current()))
        self.cap_btn.clicked.connect(lambda: self.daily_cap_save_requested.emit(self.daily_cap.value()))
        self.set_settings(settings)

    def set_daily_cap(self, value: int) -> None:
        self.daily_cap.setValue(value)
        self.daily_cap.setEnabled(True)
        self.cap_btn.setEnabled(True)

    def set_settings(self, s: Settings) -> None:
        self.animations.setChecked(s.animations_enabled)
        self.reduce_effects.setChecked(s.reduce_effects)
        self.auto_backup.setChecked(s.auto_backup_daily)
        self.retention.setValue(s.backup_retention)

    def current(self) -> Settings:
        return Settings(
            animations_enabled=self.animations.isChecked(),
            reduce_effects=self.reduce_effects.isChecked(),
            auto_backup_daily=self.auto_backup.isChecked(),
            backup_retention=self.retention.value(),
        )
