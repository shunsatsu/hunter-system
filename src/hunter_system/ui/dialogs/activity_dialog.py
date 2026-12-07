"""Formulário de registro de atividade. Só coleta dados; o serviço decide o XP."""

from __future__ import annotations

import uuid
from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from hunter_system.content.trophies import topics_for
from hunter_system.i18n import t
from hunter_system.persistence.progression_repo import RewardRule
from hunter_system.services.progression_service import BACKDATE_DAYS, ActivityInput, Catalog, CharacterOverview


class ActivityDialog(QDialog):
    def __init__(
        self,
        rules: list[RewardRule],
        catalog: Catalog,
        overview: CharacterOverview,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._request_id = str(uuid.uuid4())
        self._today = overview.today
        self.setWindowTitle(t("activity.window_title"))
        self.setMinimumWidth(520)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.rule = QComboBox()
        for r in rules:
            self.rule.addItem(t("activity.type_item", name=r.name, xp=r.xp), r.code)
        default = self.rule.findData("study_module")
        self.rule.setCurrentIndex(max(default, 0))
        form.addRow(t("activity.type"), self.rule)

        self.discipline = QComboBox()
        self.discipline.setEditable(True)
        self.discipline.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.discipline.addItem(t("activity.no_discipline"), None)
        for d in sorted(catalog.disciplines, key=lambda d: d.name.lower()):
            self.discipline.addItem(t("activity.discipline_item", name=d.name, area=d.area_name), d.id)
        completer = self.discipline.completer()
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        form.addRow(t("activity.discipline"), self.discipline)

        self._codes = {d.id: d.code for d in catalog.disciplines}
        self.topic = QComboBox()
        self.topic.setToolTip(t("activity.topic_hint"))
        form.addRow(t("activity.topic"), self.topic)
        self.discipline.currentIndexChanged.connect(self._fill_topics)
        self._fill_topics()

        self.title = QLineEdit()
        self.title.setMaxLength(200)
        self.title.setPlaceholderText(t("activity.title_placeholder"))
        form.addRow(t("activity.title"), self.title)

        self.date = QDateEdit()
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd/MM/yyyy")
        today = QDate(self._today.year, self._today.month, self._today.day)
        self.date.setDateRange(today.addDays(-BACKDATE_DAYS), today)
        self.date.setDate(today)
        form.addRow(t("activity.date"), self.date)

        self.duration = QSpinBox()
        self.duration.setRange(0, 1440)
        self.duration.setSpecialValueText(t("activity.duration_none"))
        form.addRow(t("activity.duration"), self.duration)

        self.notes = QPlainTextEdit()
        self.notes.setMaximumHeight(90)
        form.addRow(t("activity.notes"), self.notes)
        root.addLayout(form)

        cap_text = (
            t("activity.cap_info", xp=overview.xp_today, cap=overview.daily_cap)
            if overview.daily_cap
            else t("activity.cap_info_none")
        )
        info = QLabel(f"{cap_text}\n{t('activity.disclaimer')}", objectName="muted")
        info.setWordWrap(True)
        root.addWidget(info)
        self.error = QLabel(objectName="error")
        root.addWidget(self.error)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(t("activity.cancel"))
        self.save_btn = QPushButton(t("activity.save"), objectName="primary")
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_btn)
        root.addLayout(buttons)
        cancel.clicked.connect(self.reject)
        self.save_btn.clicked.connect(self._try_accept)

    def _fill_topics(self) -> None:
        self.topic.clear()
        self.topic.addItem(t("activity.topic_none"), None)
        _ok, discipline_id = self._discipline_id()
        for key, name in topics_for(self._codes.get(discipline_id, "")) if discipline_id else ():
            self.topic.addItem(name, key)
        self.topic.setEnabled(self.topic.count() > 1)

    def select_discipline(self, discipline_id: int | None) -> None:
        self.discipline.setCurrentIndex(self.discipline.findData(discipline_id))

    def _discipline_id(self) -> tuple[bool, int | None]:
        index = self.discipline.findText(self.discipline.currentText())
        if index < 0:
            return False, None
        return True, self.discipline.itemData(index)

    def _try_accept(self) -> None:
        if not self.title.text().strip():
            self.error.setText(t("activity.err.title"))
            return
        ok, _ = self._discipline_id()
        if not ok:
            self.error.setText(t("activity.err.discipline"))
            return
        self.accept()

    def result_input(self) -> ActivityInput:
        _, discipline_id = self._discipline_id()
        qd = self.date.date()
        occurred = date(qd.year(), qd.month(), qd.day())
        return ActivityInput(
            request_id=self._request_id,
            rule_code=str(self.rule.currentData()),
            title=self.title.text(),
            occurred_on=occurred,
            discipline_id=discipline_id,
            notes=self.notes.toPlainText(),
            duration_min=self.duration.value() or None,
            topic=self.topic.currentData() if discipline_id is not None else None,
        )
