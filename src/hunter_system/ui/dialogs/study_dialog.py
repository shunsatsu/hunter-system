"""Diálogo "Estudar": material de revisão do SYSTEM + fontes oficiais + cursos relacionados.

Links não abrem sozinhos: o clique é repassado para a janela (mesmo caminho do botão "Abrir link").
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout, QWidget

from hunter_system.i18n import t


class StudyDialog(QDialog):
    def __init__(self, title: str, html: str, open_url: Callable[[str], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("study.title", name=title))
        self.resize(760, 640)
        layout = QVBoxLayout(self)
        self.browser = QTextBrowser()
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.anchorClicked.connect(lambda url: self._open(url, open_url))
        self.browser.setHtml(html)
        layout.addWidget(self.browser, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(t("tutorial.close"))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _open(url: QUrl, open_url: Callable[[str], None]) -> None:
        if url.scheme() in ("http", "https"):
            open_url(url.toString())
