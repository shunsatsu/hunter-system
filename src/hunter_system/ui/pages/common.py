from __future__ import annotations

from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QLabel, QTableWidget, QVBoxLayout, QWidget


def make_table(headers: list[str]) -> QTableWidget:
    """Tabela somente leitura, seleção de linha única."""
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.horizontalHeader().setStretchLastSection(True)
    return table


def fit_columns(table: QTableWidget, max_width: int = 360) -> None:
    """Ajusta as colunas ao conteúdo (depois do tema aplicado), com folga para o padding."""
    table.resizeColumnsToContents()
    for col in range(table.columnCount() - 1):
        table.setColumnWidth(col, min(table.columnWidth(col) + 20, max_width))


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
