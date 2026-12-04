"""Formulários da Fase 3. Só coletam dados; os serviços validam e decidem."""

from __future__ import annotations

import uuid
from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from hunter_system.domain import skills as rules
from hunter_system.i18n import t
from hunter_system.persistence.learning_repo import SkillRow, TrackRow
from hunter_system.persistence.progression_repo import Discipline
from hunter_system.services.learning_service import (
    CONTENT_KINDS,
    ContentInput,
    EvidenceInput,
    GapInput,
    QuestionInput,
    SkillInput,
    TrackInput,
)


class _FormDialog(QDialog):
    """Base: formulário + linha de erro + Cancelar/Salvar."""

    def __init__(self, title: str, parent: QWidget | None = None, width: int = 520) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(width)
        self.root = QVBoxLayout(self)
        self.form = QFormLayout()
        self.root.addLayout(self.form)

    def finish_layout(self, note: str | None = None) -> None:
        if note:
            label = QLabel(note, objectName="muted")
            label.setWordWrap(True)
            self.root.addWidget(label)
        self.error = QLabel(objectName="error")
        self.error.setWordWrap(True)
        self.root.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(t("form.cancel"))
        self.save_btn = QPushButton(t("form.save"), objectName="primary")
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_btn)
        self.root.addLayout(buttons)
        cancel.clicked.connect(self.reject)
        self.save_btn.clicked.connect(self._try_accept)

    def validate(self) -> str | None:
        return None

    def _try_accept(self) -> None:
        problem = self.validate()
        if problem:
            self.error.setText(problem)
            return
        self.accept()


def _text_edit(height: int = 80) -> QPlainTextEdit:
    edit = QPlainTextEdit()
    edit.setMaximumHeight(height)
    return edit


def _discipline_combo(disciplines: list[Discipline], selected: int | None, *, optional: bool = False) -> QComboBox:
    combo = QComboBox()
    if optional:
        combo.addItem(t("form.none"), None)
    for d in sorted(disciplines, key=lambda d: d.name.lower()):
        combo.addItem(f"{d.name} — {d.area_name}", d.id)
    index = combo.findData(selected)
    combo.setCurrentIndex(index if index >= 0 else 0)
    return combo


# ------------------------------------------------------------------ evidência
class EvidenceDialog(_FormDialog):
    def __init__(self, skill: SkillRow, today: date, parent: QWidget | None = None) -> None:
        super().__init__(t("evidence.window_title", skill=skill.name), parent)
        self._request_id = str(uuid.uuid4())
        self._skill = skill
        self.kind = QComboBox()
        for kind in rules.USER_EVIDENCE_KINDS:
            self.kind.addItem(t("evidence.kind_item", kind=t(f"evidence.kind.{kind}"), level=rules.EVIDENCE_KINDS[kind]), kind)
        self.form.addRow(t("evidence.kind"), self.kind)
        self.description = _text_edit(110)
        self.description.setPlaceholderText(t("evidence.description_placeholder"))
        self.form.addRow(t("evidence.description"), self.description)
        self.link = QLineEdit()
        self.link.setPlaceholderText("https://…")
        self.link.setMaxLength(500)
        self.form.addRow(t("evidence.link"), self.link)
        self.date = QDateEdit()
        self.date.setCalendarPopup(True)
        self.date.setDisplayFormat("dd/MM/yyyy")
        qtoday = QDate(today.year, today.month, today.day)
        self.date.setMaximumDate(qtoday)
        self.date.setDate(qtoday)
        self.form.addRow(t("evidence.date"), self.date)
        self.finish_layout(t("evidence.note"))

    def validate(self) -> str | None:
        return t("evidence.err.description") if not self.description.toPlainText().strip() else None

    def result_input(self) -> EvidenceInput:
        d = self.date.date()
        return EvidenceInput(
            self._request_id, self._skill.id, self.kind.currentData(), self.description.toPlainText(),
            date(d.year(), d.month(), d.day()), self.link.text(),
        )


# ------------------------------------------------------------------ habilidade
class SkillDialog(_FormDialog):
    def __init__(
        self, disciplines: list[Discipline], skills: list[SkillRow], discipline_id: int | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(t("skill_form.window_title"), parent, width=560)
        self._skills = skills
        self.discipline = _discipline_combo(disciplines, discipline_id)
        self.form.addRow(t("skill_form.discipline"), self.discipline)
        self.name = QLineEdit()
        self.name.setMaxLength(80)
        self.form.addRow(t("skill_form.name"), self.name)
        self.category = QComboBox()
        self.category.setEditable(True)
        self.form.addRow(t("skill_form.category"), self.category)
        self.difficulty = QSpinBox()
        self.difficulty.setRange(*rules.DIFFICULTY_RANGE)
        self.difficulty.setValue(2)
        self.form.addRow(t("skill_form.difficulty"), self.difficulty)
        self.description = _text_edit()
        self.form.addRow(t("skill_form.description"), self.description)
        self.challenge = _text_edit()
        self.challenge.setPlaceholderText(t("skill_form.challenge_placeholder"))
        self.form.addRow(t("skill_form.challenge"), self.challenge)
        self.prereqs = QListWidget(objectName="plainList")
        self.prereqs.setMaximumHeight(150)
        self.form.addRow(t("skill_form.prereqs"), self.prereqs)
        self.finish_layout(t("skill_form.note"))
        self.discipline.currentIndexChanged.connect(lambda _: self._fill_for_discipline())
        self._fill_for_discipline()

    def _fill_for_discipline(self) -> None:
        disc = self.discipline.currentData()
        local = [s for s in self._skills if s.discipline_id == disc]
        self.category.clear()
        for cat in dict.fromkeys(s.category for s in local):
            self.category.addItem(cat)
        self.category.setEditText(local[0].category if local else "")
        self.prereqs.clear()
        for s in local:
            item = QListWidgetItem(s.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            item.setData(Qt.ItemDataRole.UserRole, s.id)
            self.prereqs.addItem(item)

    def check_prerequisite(self, skill_id: int) -> None:
        for i in range(self.prereqs.count()):
            item = self.prereqs.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == skill_id:
                item.setCheckState(Qt.CheckState.Checked)

    def validate(self) -> str | None:
        if not self.name.text().strip():
            return t("skill_form.err.name")
        if not self.category.currentText().strip():
            return t("skill_form.err.category")
        return None

    def result_input(self) -> SkillInput:
        group = tuple(
            self.prereqs.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.prereqs.count())
            if self.prereqs.item(i).checkState() == Qt.CheckState.Checked
        )
        return SkillInput(
            self.discipline.currentData(), self.name.text(), self.category.currentText(), self.difficulty.value(),
            self.description.toPlainText(), self.challenge.toPlainText(), (group,) if group else (),
        )


# ------------------------------------------------------------------ pergunta
class QuestionDialog(_FormDialog):
    OPTIONS = 4

    def __init__(self, skill: SkillRow, parent: QWidget | None = None) -> None:
        super().__init__(t("question_form.window_title", skill=skill.name), parent, width=600)
        self._skill = skill
        self.prompt = _text_edit(90)
        self.form.addRow(t("question_form.prompt"), self.prompt)
        self.correct_group = QButtonGroup(self)
        self.options: list[QLineEdit] = []
        for i in range(self.OPTIONS):
            row = QHBoxLayout()
            radio = QRadioButton()
            radio.setToolTip(t("question_form.mark_correct"))
            self.correct_group.addButton(radio, i)
            edit = QLineEdit()
            edit.setMaxLength(300)
            edit.setPlaceholderText(t("question_form.option_placeholder", n=i + 1))
            row.addWidget(radio)
            row.addWidget(edit, 1)
            self.options.append(edit)
            self.form.addRow(t("question_form.option", n=i + 1), row)
        self.correct_group.button(0).setChecked(True)
        self.explanation = _text_edit(70)
        self.form.addRow(t("question_form.explanation"), self.explanation)
        self.finish_layout(t("question_form.note"))

    def validate(self) -> str | None:
        if not self.prompt.toPlainText().strip():
            return t("question_form.err.prompt")
        filled = [e.text().strip() for e in self.options if e.text().strip()]
        if len(filled) < 2:
            return t("question_form.err.options")
        if not self.options[self.correct_group.checkedId()].text().strip():
            return t("question_form.err.correct")
        return None

    def result_input(self) -> QuestionInput:
        chosen = self.correct_group.checkedId()
        filled = [(i, e.text()) for i, e in enumerate(self.options) if e.text().strip()]
        correct = next(n for n, (i, _) in enumerate(filled) if i == chosen)
        return QuestionInput(
            self._skill.id, self.prompt.toPlainText(), tuple(text for _, text in filled), correct,
            self.explanation.toPlainText(),
        )


# ------------------------------------------------------------------ trilha e conteúdo
class TrackDialog(_FormDialog):
    def __init__(self, disciplines: list[Discipline], parent: QWidget | None = None) -> None:
        super().__init__(t("track_form.window_title"), parent)
        self.name = QLineEdit()
        self.name.setMaxLength(80)
        self.form.addRow(t("track_form.name"), self.name)
        self.discipline = _discipline_combo(disciplines, None, optional=True)
        self.form.addRow(t("track_form.discipline"), self.discipline)
        self.description = _text_edit()
        self.form.addRow(t("track_form.description"), self.description)
        self.finish_layout()

    def validate(self) -> str | None:
        return t("track_form.err.name") if not self.name.text().strip() else None

    def result_input(self) -> TrackInput:
        return TrackInput(self.name.text(), self.description.toPlainText(), self.discipline.currentData())


class ContentDialog(_FormDialog):
    def __init__(
        self, tracks: list[TrackRow], disciplines: list[Discipline], skills: list[SkillRow],
        track_id: int | None, parent: QWidget | None = None,
    ) -> None:
        super().__init__(t("content_form.window_title"), parent, width=560)
        self._skills = skills
        self.track = QComboBox()
        self.track.addItem(t("form.none"), None)
        for tr in tracks:
            self.track.addItem(tr.name, tr.id)
        self.track.setCurrentIndex(max(self.track.findData(track_id), 0))
        self.form.addRow(t("content_form.track"), self.track)
        default_disc = next((tr.discipline_id for tr in tracks if tr.id == track_id), None)
        self.discipline = _discipline_combo(disciplines, default_disc)
        self.form.addRow(t("content_form.discipline"), self.discipline)
        self.skill = QComboBox()
        self.form.addRow(t("content_form.skill"), self.skill)
        self.title = QLineEdit()
        self.title.setMaxLength(200)
        self.form.addRow(t("content_form.title"), self.title)
        self.kind = QComboBox()
        for kind in CONTENT_KINDS:
            self.kind.addItem(t(f"content.kind.{kind}"), kind)
        self.form.addRow(t("content_form.kind"), self.kind)
        self.link = QLineEdit()
        self.link.setMaxLength(500)
        self.link.setPlaceholderText("https://…")
        self.form.addRow(t("content_form.link"), self.link)
        self.finish_layout()
        self.discipline.currentIndexChanged.connect(lambda _: self._fill_skills())
        self._fill_skills()

    def _fill_skills(self) -> None:
        disc = self.discipline.currentData()
        self.skill.clear()
        self.skill.addItem(t("form.none"), None)
        for s in self._skills:
            if s.discipline_id == disc:
                self.skill.addItem(s.name, s.id)

    def validate(self) -> str | None:
        return t("content_form.err.title") if not self.title.text().strip() else None

    def result_input(self) -> ContentInput:
        return ContentInput(
            self.discipline.currentData(), self.title.text(), self.kind.currentData(), self.track.currentData(),
            self.skill.currentData(), self.link.text(),
        )


# ------------------------------------------------------------------ dificuldade (lacuna manual)
class GapDialog(_FormDialog):
    def __init__(self, disciplines: list[Discipline], skills: list[SkillRow], parent: QWidget | None = None) -> None:
        super().__init__(t("gap_form.window_title"), parent)
        self._request_id = str(uuid.uuid4())
        self._skills = skills
        self.discipline = _discipline_combo(disciplines, None, optional=True)
        self.form.addRow(t("gap_form.discipline"), self.discipline)
        self.skill = QComboBox()
        self.form.addRow(t("gap_form.skill"), self.skill)
        self.text = _text_edit(100)
        self.text.setPlaceholderText(t("gap_form.placeholder"))
        self.form.addRow(t("gap_form.text"), self.text)
        self.finish_layout()
        self.discipline.currentIndexChanged.connect(lambda _: self._fill_skills())
        self._fill_skills()

    def _fill_skills(self) -> None:
        disc = self.discipline.currentData()
        self.skill.clear()
        self.skill.addItem(t("form.none"), None)
        for s in self._skills:
            if s.discipline_id == disc:
                self.skill.addItem(s.name, s.id)

    def validate(self) -> str | None:
        return t("gap_form.err.text") if not self.text.toPlainText().strip() else None

    def result_input(self) -> GapInput:
        return GapInput(self._request_id, self.text.toPlainText(), self.discipline.currentData(), self.skill.currentData())
