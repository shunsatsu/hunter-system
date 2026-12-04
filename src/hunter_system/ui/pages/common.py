from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


def page_header(layout: QVBoxLayout, title: str, subtitle: str | None = None) -> None:
    layout.addWidget(QLabel(title, objectName="pageTitle"))
    if subtitle:
        sub = QLabel(subtitle, objectName="pageSubtitle")
        sub.setWordWrap(True)
        layout.addWidget(sub)


def set_state(label: QLabel, state: str) -> None:
    """Marca o rótulo como 'ok' ou 'bad' para o QSS colorir."""
    label.setProperty("state", state)
    label.style().unpolish(label)
    label.style().polish(label)


class PlaceholderPage(QWidget):
    def __init__(self, title: str, text: str) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        page_header(layout, title)
        body = QLabel(text, objectName="muted")
        body.setWordWrap(True)
        layout.addWidget(body)
        layout.addStretch(1)
