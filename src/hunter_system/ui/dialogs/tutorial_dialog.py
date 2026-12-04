"""Janela de tutorial: passo a passo de uma tela, com Anterior/Próximo.

Não é modal: você pode olhar a tela por trás enquanto lê. A caixa "Mostrar tutoriais
automaticamente" liga/desliga os tutoriais da primeira visita (o mesmo ajuste de Configurações).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from hunter_system.content.tutorials import Tutorial
from hunter_system.i18n import t


class TutorialDialog(QDialog):
    auto_changed = Signal(bool)  # nova escolha de "mostrar automaticamente"

    def __init__(self, tutorial: Tutorial, auto_enabled: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("tutorial.window_title", name=tutorial.title))
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMinimumWidth(520)
        self._tutorial = tutorial
        self._index = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(10)
        self.heading = QLabel(objectName="sectionTitle")
        self.heading.setWordWrap(True)
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.TextFormat.PlainText)
        self.body.setMinimumHeight(110)
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.counter = QLabel(objectName="muted")
        layout.addWidget(self.heading)
        layout.addWidget(self.body, 1)
        layout.addWidget(self.counter)
        self.auto = QCheckBox(t("tutorial.auto"))
        self.auto.setChecked(auto_enabled)
        layout.addWidget(self.auto)
        buttons = QHBoxLayout()
        self.prev_btn = QPushButton(t("tutorial.prev"))
        self.next_btn = QPushButton(t("tutorial.next"), objectName="primary")
        self.close_btn = QPushButton(t("tutorial.close"))
        buttons.addWidget(self.close_btn)
        buttons.addStretch(1)
        buttons.addWidget(self.prev_btn)
        buttons.addWidget(self.next_btn)
        layout.addLayout(buttons)
        self.prev_btn.clicked.connect(lambda: self._go(-1))
        self.next_btn.clicked.connect(self._next)
        self.close_btn.clicked.connect(self.close)
        self.auto.toggled.connect(self.auto_changed)
        self._show_step()

    @property
    def index(self) -> int:
        return self._index

    def _go(self, delta: int) -> None:
        self._index = max(0, min(len(self._tutorial.steps) - 1, self._index + delta))
        self._show_step()

    def _next(self) -> None:
        if self._index >= len(self._tutorial.steps) - 1:
            self.close()
        else:
            self._go(1)

    def _show_step(self) -> None:
        step = self._tutorial.steps[self._index]
        total = len(self._tutorial.steps)
        self.heading.setText(step.title)
        self.body.setText(step.text)
        self.counter.setText(t("tutorial.counter", n=self._index + 1, total=total))
        self.prev_btn.setEnabled(self._index > 0)
        last = self._index == total - 1
        self.next_btn.setText(t("tutorial.finish") if last else t("tutorial.next"))
