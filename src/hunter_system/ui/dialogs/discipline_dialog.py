from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.persistence.progression_repo import Area


class DisciplineDialog(QDialog):
    def __init__(self, areas: list[Area], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("disciplines.dialog_title"))
        self.setMinimumWidth(420)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.area = QComboBox()
        for a in areas:
            self.area.addItem(a.name, a.id)
        self.name = QLineEdit()
        self.name.setMaxLength(60)
        form.addRow(t("disciplines.dialog_area"), self.area)
        form.addRow(t("disciplines.dialog_name"), self.name)
        root.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def result_value(self) -> tuple[int, str]:
        return int(self.area.currentData()), self.name.text()
