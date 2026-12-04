from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from hunter_system.bootstrap.settings import RETENTION_MAX, RETENTION_MIN, Settings
from hunter_system.i18n import t
from hunter_system.services.practice_service import PracticeSettings
from hunter_system.services.progression_service import DAILY_CAP_MAX
from hunter_system.ui.pages.common import page_header


class SettingsPage(QWidget):
    save_requested = Signal(object)  # Settings
    daily_cap_save_requested = Signal(int)
    practice_save_requested = Signal(object)  # PracticeSettings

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

        # Prática (Fase 4): também no banco e auditada.
        layout.addSpacing(12)
        layout.addWidget(QLabel(t("settings.section.practice"), objectName="sectionTitle"))
        prow = QHBoxLayout()
        prow.addWidget(QLabel(t("settings.daily_count")))
        self.daily_count = QSpinBox()
        self.daily_count.setRange(0, 5)
        self.daily_count.setSpecialValueText(t("settings.daily_count_none"))
        prow.addWidget(self.daily_count)
        prow.addSpacing(16)
        prow.addWidget(QLabel(t("settings.events_frequency")))
        self.events_frequency = QComboBox()
        for code in ("weekly", "biweekly", "off"):
            self.events_frequency.addItem(t(f"settings.frequency.{code}"), code)
        prow.addWidget(self.events_frequency)
        prow.addStretch(1)
        layout.addLayout(prow)
        self.hidden_enabled = QCheckBox(t("settings.hidden_enabled"))
        layout.addWidget(self.hidden_enabled)
        prow2 = QHBoxLayout()
        self.practice_btn = QPushButton(t("settings.practice_save"))
        prow2.addWidget(self.practice_btn)
        prow2.addStretch(1)
        layout.addLayout(prow2)
        practice_hint = QLabel(t("settings.practice_hint"), objectName="muted")
        practice_hint.setWordWrap(True)
        layout.addWidget(practice_hint)
        for w in (self.daily_count, self.events_frequency, self.hidden_enabled, self.practice_btn):
            w.setEnabled(False)
        layout.addStretch(1)

        self.save_btn.clicked.connect(lambda: self.save_requested.emit(self.current()))
        self.cap_btn.clicked.connect(lambda: self.daily_cap_save_requested.emit(self.daily_cap.value()))
        self.practice_btn.clicked.connect(lambda: self.practice_save_requested.emit(self.current_practice()))
        self.set_settings(settings)

    def set_daily_cap(self, value: int) -> None:
        self.daily_cap.setValue(value)
        self.daily_cap.setEnabled(True)
        self.cap_btn.setEnabled(True)

    def set_practice(self, value: PracticeSettings) -> None:
        self.daily_count.setValue(value.daily_count)
        self.hidden_enabled.setChecked(value.hidden_enabled)
        index = self.events_frequency.findData(value.events_frequency)
        self.events_frequency.setCurrentIndex(max(index, 0))
        for w in (self.daily_count, self.events_frequency, self.hidden_enabled, self.practice_btn):
            w.setEnabled(True)

    def current_practice(self) -> PracticeSettings:
        return PracticeSettings(self.daily_count.value(), self.hidden_enabled.isChecked(),
                                self.events_frequency.currentData())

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
