from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from hunter_system.bootstrap.settings import (
    ACCENT_COLORS,
    BACKGROUNDS,
    BORDER_STYLES,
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
from hunter_system.ui.sound import CUSTOM_NAMES
from hunter_system.ui.theme import ACCENT_HUES, palette


class SettingsPage(QWidget):
    save_requested = Signal(object)  # Settings
    daily_cap_save_requested = Signal(int)
    practice_save_requested = Signal(object)  # PracticeSettings
    tutorials_reset_requested = Signal()
    sound_test_requested = Signal(int)  # volume
    sounds_folder_requested = Signal()  # pedir a pasta de sons personalizados

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(10)
        page_header(layout, t("settings.title"), t("settings.subtitle"))

        layout.addWidget(QLabel(t("settings.section.appearance"), objectName="sectionTitle"))
        # fundo animado
        layout.addWidget(QLabel(t("settings.background")))
        self.background = self._choices(layout, BACKGROUNDS, "settings.background", tips=True)
        # cor
        layout.addWidget(QLabel(t("settings.accent")))
        colors = QHBoxLayout()
        colors.setSpacing(8)
        self.accent = QButtonGroup(self)
        self.accent.setExclusive(True)
        self._accent_buttons: dict[str, QPushButton] = {}
        for name in ACCENT_COLORS:
            b = QPushButton(objectName="swatch" if name != "custom" else "choice")
            b.setCheckable(True)
            b.setToolTip(t(f"settings.accent.{name}"))
            if name == "custom":
                b.setText(t("settings.accent.custom"))
            else:
                b.setFixedSize(46, 30)
                b.setStyleSheet(f"QPushButton#swatch {{ background: {palette(ACCENT_HUES[name]).accent}; }}")
            self.accent.addButton(b)
            self._accent_buttons[name] = b
            colors.addWidget(b)
        colors.addStretch(1)
        layout.addLayout(colors)
        self.rgb_box = QWidget()
        rgb = QGridLayout(self.rgb_box)
        rgb.setContentsMargins(0, 0, 0, 0)
        rgb.addWidget(QLabel(t("settings.accent_rgb")), 0, 0, 1, 3)
        self.rgb: list[QSlider] = []
        self._rgb_spins: list[QSpinBox] = []
        for i, letter in enumerate("RGB"):
            rgb.addWidget(QLabel(letter), i + 1, 0)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 255)
            spin = QSpinBox()
            spin.setRange(0, 255)
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            slider.valueChanged.connect(self._rgb_changed)
            rgb.addWidget(slider, i + 1, 1)
            rgb.addWidget(spin, i + 1, 2)
            self.rgb.append(slider)
            self._rgb_spins.append(spin)
        self.rgb_preview = QLabel(objectName="swatch")
        self.rgb_preview.setFixedSize(64, 64)
        rgb.addWidget(self.rgb_preview, 1, 3, 3, 1)
        self.rgb_hex = QLabel(objectName="muted")
        rgb.addWidget(self.rgb_hex, 4, 3)
        rgb.setColumnStretch(1, 1)
        self.rgb_box.setMaximumWidth(560)
        layout.addWidget(self.rgb_box)
        self.accent.buttonToggled.connect(lambda *_: self.rgb_box.setVisible(self._accent_buttons["custom"].isChecked()))
        # contorno das janelas
        layout.addWidget(QLabel(t("settings.border")))
        self.border = self._choices(layout, BORDER_STYLES, "settings.border")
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
        self.font_scale.setToolTip(t("settings.font_scale_tip"))
        font_row.addWidget(self.font_scale)
        font_row.addStretch(1)
        layout.addLayout(font_row)
        ahint = QLabel(t("settings.appearance_hint"), objectName="muted")
        ahint.setWordWrap(True)
        layout.addWidget(ahint)

        layout.addWidget(QLabel(t("settings.section.notifications"), objectName="sectionTitle"))
        nrow = QHBoxLayout()
        nrow.addWidget(QLabel(t("settings.notifications_mode")))
        self.notifications_mode = QComboBox()
        self.notifications_mode.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.notifications_mode.setMinimumContentsLength(38)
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
        self.sound_typing = QCheckBox(t("settings.sound_typing"))
        layout.addWidget(self.sound_typing)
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
        frow = QHBoxLayout()
        frow.addWidget(QLabel(t("settings.sounds_folder")))
        self.sounds_folder = QLabel(objectName="muted")
        self.sounds_folder.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        frow.addWidget(self.sounds_folder, 1)
        self.sounds_folder_btn = QPushButton(t("settings.sounds_folder_pick"))
        self.sounds_folder_clear_btn = QPushButton(t("settings.sounds_folder_clear"))
        frow.addWidget(self.sounds_folder_btn)
        frow.addWidget(self.sounds_folder_clear_btn)
        layout.addLayout(frow)
        names = ", ".join(f"{n}.wav" for k, n in CUSTOM_NAMES.items())
        fhint = QLabel(t("settings.sounds_folder_hint", names=names), objectName="muted")
        fhint.setWordWrap(True)
        layout.addWidget(fhint)
        shint = QLabel(t("settings.sounds_hint"), objectName="muted")
        shint.setWordWrap(True)
        layout.addWidget(shint)
        self.sounds.toggled.connect(self._sounds_toggled)
        self._folder = ""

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
        self.sounds_folder_btn.clicked.connect(self.sounds_folder_requested)
        self.sounds_folder_clear_btn.clicked.connect(lambda: self.set_sounds_folder(""))
        self.cap_btn.clicked.connect(lambda: self.daily_cap_save_requested.emit(self.daily_cap.value()))
        self.practice_btn.clicked.connect(lambda: self.practice_save_requested.emit(self.current_practice()))
        self.set_settings(settings)

    # ------------------------------------------------------------ auxiliares (v0.6.0)
    def _choices(self, layout: QVBoxLayout, keys: tuple[str, ...], prefix: str, tips: bool = False) -> QButtonGroup:
        row = QHBoxLayout()
        row.setSpacing(8)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for key in keys:
            b = QPushButton(t(f"{prefix}.{key}"), objectName="choice")
            b.setCheckable(True)
            b.setProperty("key", key)
            if tips:
                b.setToolTip(t(f"{prefix}.{key}_tip"))
            group.addButton(b)
            row.addWidget(b)
        row.addStretch(1)
        layout.addLayout(row)
        return group

    @staticmethod
    def _select(group: QButtonGroup, key: str) -> None:
        for b in group.buttons():
            if b.property("key") == key:
                b.setChecked(True)
                return
        group.buttons()[0].setChecked(True)

    @staticmethod
    def _selected(group: QButtonGroup) -> str:
        b = group.checkedButton() or group.buttons()[0]
        return str(b.property("key"))

    def _rgb_changed(self, *_args) -> None:  # noqa: ANN002
        color = self.custom_color()
        self.rgb_preview.setStyleSheet(f"QLabel#swatch {{ background: {color}; border: 1px solid #ffffff; }}")
        self.rgb_hex.setText(color.upper())

    def custom_color(self) -> str:
        r, g, b = (s.value() for s in self.rgb)
        return f"#{r:02x}{g:02x}{b:02x}"

    def accent_choice(self) -> str:
        for name, b in self._accent_buttons.items():
            if b.isChecked():
                return name
        return "azul"

    def set_accent(self, name: str, custom: str) -> None:
        self._accent_buttons.get(name, self._accent_buttons["azul"]).setChecked(True)
        for slider, i in zip(self.rgb, (1, 3, 5), strict=True):
            slider.setValue(int(custom[i:i + 2], 16))
        self._rgb_changed()
        self.rgb_box.setVisible(name == "custom")

    def set_sounds_folder(self, folder: str) -> None:
        self._folder = folder
        self.sounds_folder.setText(folder or t("settings.sounds_folder_none"))
        self.sounds_folder_clear_btn.setEnabled(bool(folder))

    def _sounds_toggled(self, on: bool) -> None:
        for w in (self.sound_interface, self.sound_volume, self.sound_typing, self.sounds_folder_btn):
            w.setEnabled(on)
        self.sounds_folder_clear_btn.setEnabled(on and bool(self._folder))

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
        self.sound_typing.setChecked(s.sound_typing)
        self._select(self.background, s.background)
        self._select(self.border, s.border_style)
        self.set_accent(s.accent_color, s.custom_color)
        self.set_sounds_folder(s.sounds_folder)
        self._sounds_toggled(s.sounds_enabled)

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
            background=self._selected(self.background),
            accent_color=self.accent_choice(),
            custom_color=self.custom_color(),
            border_style=self._selected(self.border),
            sound_typing=self.sound_typing.isChecked(),
            sounds_folder=self._folder,
        )
