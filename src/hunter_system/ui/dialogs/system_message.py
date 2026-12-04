"""Mensagem do Sistema: painel com título em destaque (ex.: [ NÍVEL AUMENTADO ]).

Versão simples da Fase 2. Animações e o estilo holográfico completo chegam na Fase 5.
"""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFrame, QLabel, QVBoxLayout, QWidget

from hunter_system.i18n import t


class SystemMessageDialog(QDialog):
    def __init__(self, title: str, lines: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("app.title"))
        self.setMinimumWidth(420)
        outer = QVBoxLayout(self)
        panel = QFrame(objectName="panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(8)
        heading = QLabel(title, objectName="systemTitle")
        layout.addWidget(heading)
        for line in lines:
            label = QLabel(line)
            label.setWordWrap(True)
            layout.addWidget(label)
        outer.addWidget(panel)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        outer.addWidget(buttons)
