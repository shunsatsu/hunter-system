from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.services.progression_service import CharacterOverview
from hunter_system.ui.widgets.rpg import RpgWindow
from hunter_system.ui.widgets.status_window import StatusWindow


class CharacterPage(QWidget):
    """v0.8.0: a janela STATUS do modelo A3 + objetivos (antes: textos e tabela simples)."""

    awaken_requested = Signal()
    activity_requested = Signal()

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
        root = QVBoxLayout(inner)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(16)

        # Estado "Despertar pendente"
        self.pending = RpgWindow(t("character.pending_title"))
        text = QLabel(t("character.pending_text"))
        text.setWordWrap(True)
        self.pending.body.addWidget(text)
        self.start_btn = QPushButton(t("character.start_awakening"), objectName="primary")
        row = QHBoxLayout()
        row.addWidget(self.start_btn)
        row.addStretch(1)
        self.pending.body.addLayout(row)
        root.addWidget(self.pending)

        # Estado normal
        self.content = QWidget()
        c = QVBoxLayout(self.content)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(16)
        actions = QHBoxLayout()
        actions.addStretch(1)
        self.redo_btn = QPushButton(t("character.redo_awakening"))
        self.activity_btn = QPushButton(t("character.register_activity"), objectName="primary")
        actions.addWidget(self.redo_btn)
        actions.addWidget(self.activity_btn)
        c.addLayout(actions)

        self.status = StatusWindow(details=True)
        c.addWidget(self.status)
        c.addWidget(QLabel(t("character.attr_disclaimer"), objectName="muted"))

        self.goals_window = RpgWindow(t("character.goals"))
        self.goals = QLabel()
        self.goals.setWordWrap(True)
        self.goals_window.body.addWidget(self.goals)
        c.addWidget(self.goals_window)
        c.addStretch(1)
        root.addWidget(self.content)
        root.addStretch(1)

        self.start_btn.clicked.connect(self.awaken_requested)
        self.redo_btn.clicked.connect(self.awaken_requested)
        self.activity_btn.clicked.connect(self.activity_requested)
        self.content.hide()

    @property
    def animate(self) -> bool:
        return self.status.xp_bar.animate

    @animate.setter
    def animate(self, value: bool) -> None:
        self.status.xp_bar.animate = value

    def show_overview(self, ov: CharacterOverview) -> None:
        self.pending.setVisible(not ov.awakened)
        self.content.setVisible(ov.awakened)
        if not ov.awakened:
            return
        self.status.show_overview(ov)
        self.goals.setText(
            "\n".join(f"{t('character.goal.' + h)}: {text}" for h, text in ov.goals) or "—"
        )

    def show_profile(self, profile) -> None:  # noqa: ANN001 — Profile (Fase 4)
        self.status.show_profile(profile)

    def show_collection(self, collection) -> None:  # noqa: ANN001 — Collection
        self.status.show_collection(collection)

    # usados pelos testes e pelo tutorial
    def level_value(self) -> int:
        return self.status.level_number.level()

    def rank_value(self) -> str:
        return self.status.rank_hex.rank()

    def title_text(self) -> str:
        return self.status.title_value.text()

    def attribute_value(self, code: str) -> str:
        return self.status.attribute_value(code)
