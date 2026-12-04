from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.services.progression_service import CharacterOverview


class CharacterPage(QWidget):
    awaken_requested = Signal()
    activity_requested = Signal()
    animate = True  # barra de XP animada (desligada com animações off ou efeitos reduzidos)

    def __init__(self) -> None:
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(12)

        # Estado "Despertar pendente"
        self.pending = QFrame(objectName="panel")
        p = QVBoxLayout(self.pending)
        p.setContentsMargins(24, 20, 24, 20)
        p.addWidget(QLabel(t("character.pending_title"), objectName="systemTitle"))
        text = QLabel(t("character.pending_text"))
        text.setWordWrap(True)
        p.addWidget(text)
        self.start_btn = QPushButton(t("character.start_awakening"), objectName="primary")
        row = QHBoxLayout()
        row.addWidget(self.start_btn)
        row.addStretch(1)
        p.addLayout(row)
        root.addWidget(self.pending)

        # Estado normal
        self.content = QWidget()
        c = QVBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(12)

        header = QHBoxLayout()
        self.name = QLabel(objectName="pageTitle")
        self.rank = QLabel(objectName="rankBadge")
        header.addWidget(self.name)
        header.addSpacing(12)
        header.addWidget(self.rank)
        header.addSpacing(12)
        self.profile = QLabel(objectName="systemLine")
        header.addWidget(self.profile)
        header.addStretch(1)
        self.activity_btn = QPushButton(t("character.register_activity"), objectName="primary")
        self.redo_btn = QPushButton(t("character.redo_awakening"))
        header.addWidget(self.redo_btn)
        header.addWidget(self.activity_btn)
        c.addLayout(header)

        level_panel = QFrame(objectName="panel")
        lp = QVBoxLayout(level_panel)
        lp.setContentsMargins(20, 16, 20, 16)
        self.level = QLabel(objectName="levelLabel")
        self.xp_bar = QProgressBar(objectName="xpBar")
        self.xp_bar.setFormat(t("character.xp_bar"))
        self.total = QLabel(objectName="muted")
        self.today = QLabel(objectName="muted")
        for w in (self.level, self.xp_bar, self.total, self.today):
            lp.addWidget(w)
        c.addWidget(level_panel)

        c.addWidget(QLabel(t("character.attributes"), objectName="sectionTitle"))
        attr_panel = QFrame(objectName="panel")
        self.attr_grid = QGridLayout(attr_panel)
        self.attr_grid.setContentsMargins(20, 16, 20, 16)
        self.attr_grid.setHorizontalSpacing(24)
        self.attr_labels: dict[str, tuple[QLabel, QLabel]] = {}
        c.addWidget(attr_panel)
        disclaimer = QLabel(t("character.attr_disclaimer"), objectName="muted")
        c.addWidget(disclaimer)

        c.addWidget(QLabel(t("character.goals"), objectName="sectionTitle"))
        self.goals = QLabel()
        self.goals.setWordWrap(True)
        c.addWidget(self.goals)
        c.addStretch(1)
        root.addWidget(self.content)

        self.start_btn.clicked.connect(self.awaken_requested)
        self.redo_btn.clicked.connect(self.awaken_requested)
        self.activity_btn.clicked.connect(self.activity_requested)
        self.content.hide()

    def show_overview(self, ov: CharacterOverview) -> None:
        self.pending.setVisible(not ov.awakened)
        self.content.setVisible(ov.awakened)
        if not ov.awakened:
            return
        self.name.setText(ov.name or "")
        self.rank.setText(t("character.rank", rank=ov.rank) if ov.rank else t("character.no_rank"))
        lvl = ov.level
        self.level.setText(t("character.level", level=lvl.level))
        same_level = self.xp_bar.maximum() == lvl.xp_for_next and getattr(self, "_shown_level", None) == lvl.level
        start = self.xp_bar.value() if same_level else 0
        self._shown_level = lvl.level
        self.xp_bar.setRange(0, lvl.xp_for_next)
        if self.animate and start != lvl.xp_into_level and self.isVisible():
            anim = QPropertyAnimation(self.xp_bar, b"value", self.xp_bar)
            anim.setDuration(600)
            anim.setStartValue(start)
            anim.setEndValue(lvl.xp_into_level)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        else:
            self.xp_bar.setValue(lvl.xp_into_level)
        self.total.setText(
            t("character.total_xp", xp=lvl.total_xp, remaining=lvl.xp_remaining, next=lvl.level + 1)
        )
        self.today.setText(
            t("character.today", xp=ov.xp_today, cap=ov.daily_cap)
            if ov.daily_cap
            else t("character.today_nocap", xp=ov.xp_today)
        )

        for row, a in enumerate(ov.attributes):
            if a.code not in self.attr_labels:
                name_label = QLabel(a.name, objectName="fieldName")
                value_label = QLabel(objectName="attrValue")
                self.attr_grid.addWidget(name_label, row // 2, (row % 2) * 2)
                self.attr_grid.addWidget(value_label, row // 2, (row % 2) * 2 + 1)
                self.attr_labels[a.code] = (name_label, value_label)
            name_label, value_label = self.attr_labels[a.code]
            value_label.setText(str(a.value))
            if a.derived:
                tip = t("character.attr_tooltip_derived", description=a.description)
            else:
                tip = t(
                    "character.attr_tooltip",
                    description=a.description,
                    points=a.points,
                    sources=", ".join(a.sources) or "—",
                )
            name_label.setToolTip(tip)
            value_label.setToolTip(tip)

        self.goals.setText(
            "\n".join(f"{t('character.goal.' + h)}: {text}" for h, text in ov.goals) or "—"
        )

    def show_profile(self, profile) -> None:  # noqa: ANN001 — Profile (Fase 4)
        parts = []
        if profile.title:
            parts.append(t("character.title_equipped", title=profile.title))
        if profile.badge:
            parts.append(t("character.badge_equipped", badge=profile.badge))
        self.profile.setText("  ·  ".join(parts))
        color = profile.frame_color or ""
        self.name.setStyleSheet(f"border-bottom: 2px solid {color}; padding-bottom: 2px;" if color else "")

    def attribute_value(self, code: str) -> str:
        return self.attr_labels[code][1].text()
