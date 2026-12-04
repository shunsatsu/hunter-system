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

from hunter_system.bootstrap.settings import (
    FONT_SCALE_MAX,
    FONT_SCALE_MIN,
    NOTIFICATION_MODES,
    RETENTION_MAX,
    RETENTION_MIN,
    TOAST_MAX,
    TOAST_MIN,
    VOLUME_MAX,
    VOLUME_MIN,
    Settings,
)
from hunter_system.i18n import t
from hunter_system.services.practice_service import PracticeSettings
from hunter_system.services.progression_service import DAILY_CAP_MAX
from hunter_system.ui.pages.common import page_header


class SettingsPage(QWidget):
    save_requested = Signal(object)  # Settings
    daily_cap_save_requested = Signal(int)
    practice_save_requested = Signal(object)  # PracticeSettings
    tutorials_reset_requested = Signal()
    sound_test_requested = Signal(int)  # volume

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
        font_row = QHBoxLayout()
        font_row.addWidget(QLabel(t("settings.font_scale")))
        self.font_scale = QSpinBox()
        self.font_scale.setRange(FONT_SCALE_MIN, FONT_SCALE_MAX)
        self.font_scale.setSingleStep(10)
        self.font_scale.setSuffix("%")
        font_row.addWidget(self.font_scale)
        font_row.addStretch(1)
        layout.addLayout(font_row)

        layout.addWidget(QLabel(t("settings.section.notifications"), objectName="sectionTitle"))
        nrow = QHBoxLayout()
        nrow.addWidget(QLabel(t("settings.notifications_mode")))
        self.notifications_mode = QComboBox()
        for mode in NOTIFICATION_MODES:
            self.notifications_mode.addItem(t(f"settings.notify_mode.{mode}"), mode)
        nrow.addWidget(self.notifications_mode)
        nrow.addSpacing(16)
        nrow.addWidget(QLabel(t("settings.toast_seconds")))
        self.toast_seconds = QSpinBox()
        self.toast_seconds.setRange(TOAST_MIN, TOAST_MAX)
        self.toast_seconds.setSuffix(" s")
        nrow.addWidget(self.toast_seconds)
        nrow.addStretch(1)
        layout.addLayout(nrow)
        nhint = QLabel(t("settings.notifications_hint"), objectName="muted")
        nhint.setWordWrap(True)
        layout.addWidget(nhint)

        layout.addWidget(QLabel(t("settings.section.tutorials"), objectName="sectionTitle"))
        trow = QHBoxLayout()
        self.tutorials = QCheckBox(t("settings.tutorials_enabled"))
        trow.addWidget(self.tutorials)
        trow.addStretch(1)
        self.tutorials_reset_btn = QPushButton(t("settings.tutorials_reset"))
        trow.addWidget(self.tutorials_reset_btn)
        layout.addLayout(trow)
        thint = QLabel(t("settings.tutorials_hint"), objectName="muted")
        thint.setWordWrap(True)
        layout.addWidget(thint)

        layout.addWidget(QLabel(t("settings.section.sounds"), objectName="sectionTitle"))
        self.sounds = QCheckBox(t("settings.sounds_enabled"))
        layout.addWidget(self.sounds)
        self.sound_interface = QCheckBox(t("settings.sound_interface"))
        layout.addWidget(self.sound_interface)
        srow = QHBoxLayout()
        srow.addWidget(QLabel(t("settings.sound_volume")))
        self.sound_volume = QSpinBox()
        self.sound_volume.setRange(VOLUME_MIN, VOLUME_MAX)
        self.sound_volume.setSingleStep(10)
        self.sound_volume.setSuffix(" %")
        srow.addWidget(self.sound_volume)
        srow.addStretch(1)
        self.sound_test_btn = QPushButton(t("settings.sound_test"))
        srow.addWidget(self.sound_test_btn)
        layout.addLayout(srow)
        shint = QLabel(t("settings.sounds_hint"), objectName="muted")
        shint.setWordWrap(True)
        layout.addWidget(shint)
        self.sounds.toggled.connect(lambda on: (self.sound_interface.setEnabled(on), self.sound_volume.setEnabled(on)))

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
        self.tutorials_reset_btn.clicked.connect(self.tutorials_reset_requested)
        self.sound_test_btn.clicked.connect(lambda: self.sound_test_requested.emit(self.sound_volume.value()))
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
        self.font_scale.setValue(s.font_scale)
        self.toast_seconds.setValue(s.toast_seconds)
        self.notifications_mode.setCurrentIndex(max(0, self.notifications_mode.findData(s.notifications_mode)))
        self.tutorials.setChecked(s.tutorials_enabled)
        self.sounds.setChecked(s.sounds_enabled)
        self.sound_interface.setChecked(s.sound_interface)
        self.sound_volume.setValue(s.sound_volume)
        self.sound_interface.setEnabled(s.sounds_enabled)
        self.sound_volume.setEnabled(s.sounds_enabled)

    def set_tutorials_enabled(self, enabled: bool) -> None:
        self.tutorials.setChecked(enabled)

    def current(self) -> Settings:
        return Settings(
            animations_enabled=self.animations.isChecked(),
            reduce_effects=self.reduce_effects.isChecked(),
            auto_backup_daily=self.auto_backup.isChecked(),
            backup_retention=self.retention.value(),
            notifications_mode=self.notifications_mode.currentData(),
            toast_seconds=self.toast_seconds.value(),
            font_scale=self.font_scale.value(),
            tutorials_enabled=self.tutorials.isChecked(),
            sounds_enabled=self.sounds.isChecked(),
            sound_volume=self.sound_volume.value(),
            sound_interface=self.sound_interface.isChecked(),
        )
