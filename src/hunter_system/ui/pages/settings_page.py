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
from hunter_system.ui.pages.common import page_header


class SettingsPage(QWidget):
    save_requested = Signal(object)  # Settings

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
        layout.addStretch(1)

        self.save_btn.clicked.connect(lambda: self.save_requested.emit(self.current()))
        self.set_settings(settings)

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
