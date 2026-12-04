"""Formulários da Fase 4. Só coletam dados; o serviço de prática valida e decide."""

from __future__ import annotations

import uuid
from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from hunter_system.domain import missions as rules
from hunter_system.i18n import t
from hunter_system.persistence.learning_repo import SkillRow
from hunter_system.persistence.progression_repo import Discipline
from hunter_system.services.practice_service import (
    CompletionInput,
    CourseInput,
    CourseView,
    MissionDetail,
    MissionInput,
    ProjectInput,
    ProjectView,
)
from hunter_system.ui.dialogs.learning_dialogs import _discipline_combo, _FormDialog, _text_edit

MAX_FILES = 10


class FileList(QWidget):
    """Lista de arquivos a anexar (cópias vão para a pasta de anexos do Sistema)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget(objectName="plainList")
        self.list.setMaximumHeight(90)
        row = QHBoxLayout()
        self.add_btn = QPushButton(t("files.add"))
        self.remove_btn = QPushButton(t("files.remove"))
        row.addWidget(self.add_btn)
        row.addWidget(self.remove_btn)
        row.addStretch(1)
        lay.addWidget(self.list)
        lay.addLayout(row)
        self.add_btn.clicked.connect(self._pick)
        self.remove_btn.clicked.connect(lambda: self.list.takeItem(self.list.currentRow()))

    def _pick(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(self, t("files.pick"))
        self.add_paths([Path(n) for n in names])

    def add_paths(self, paths: list[Path]) -> None:
        current = set(self.paths())
        for p in paths:
            if p not in current and self.list.count() < MAX_FILES:
                current.add(p)
                item = QListWidgetItem(p.name)
                item.setToolTip(str(p))
                item.setData(Qt.ItemDataRole.UserRole, str(p))
                self.list.addItem(item)

    def paths(self) -> tuple[Path, ...]:
        return tuple(Path(self.list.item(i).data(Qt.ItemDataRole.UserRole)) for i in range(self.list.count()))


def _skill_list(skills: list[SkillRow], selected: set[int]) -> QListWidget:
    widget = QListWidget(objectName="plainList")
    widget.setMaximumHeight(140)
    for s in sorted(skills, key=lambda s: (s.discipline_name.lower(), s.name.lower())):
        item = QListWidgetItem(f"{s.discipline_name} — {s.name}")
        item.setData(Qt.ItemDataRole.UserRole, s.id)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if s.id in selected else Qt.CheckState.Unchecked)
        widget.addItem(item)
    return widget


def _checked_ids(widget: QListWidget) -> tuple[int, ...]:
    return tuple(
        int(widget.item(i).data(Qt.ItemDataRole.UserRole))
        for i in range(widget.count())
        if widget.item(i).checkState() == Qt.CheckState.Checked
    )


# ------------------------------------------------------------------ conclusão de missão
class CompletionDialog(_FormDialog):
    def __init__(self, detail: MissionDetail, parent: QWidget | None = None) -> None:
        tpl = detail.view.template
        super().__init__(t("completion.window_title", title=tpl.title), parent, width=560)
        self._uuid = detail.view.mission.uuid if detail.view.mission else ""
        self._needs_report = tpl.kind in rules.REPORT_KINDS
        self._boss = tpl.kind == "boss"
        intro = QLabel(tpl.completion or t("completion.intro"), objectName="muted")
        intro.setWordWrap(True)
        self.form.addRow(intro)
        self.report = _text_edit(130)
        self.report.setPlaceholderText(t("completion.report_placeholder"))
        label = t("completion.report_required", n=rules.REPORT_MIN_CHARS) if self._needs_report else t("completion.report")
        self.form.addRow(label, self.report)
        self.link = QLineEdit()
        self.link.setPlaceholderText("https://…")
        self.form.addRow(t("completion.link"), self.link)
        self.files = FileList()
        self.form.addRow(t("completion.files"), self.files)
        self.scores: dict[str, QSpinBox] = {}
        if self._boss:
            self.form.addRow(QLabel(t("completion.rubric"), objectName="sectionTitle"))
            for dim in rules.RUBRIC_DIMENSIONS:
                box = QSpinBox()
                box.setRange(1, 5)
                box.setValue(3)
                box.setToolTip(t(f"rubric.{dim}.hint"))
                self.scores[dim] = box
                self.form.addRow(t(f"rubric.{dim}"), box)
        note = t("completion.boss_note", avg=rules.RUBRIC_PASS_AVERAGE, min=rules.RUBRIC_MIN_EACH) if self._boss \
            else t("completion.note")
        self.finish_layout(note)
        self.save_btn.setText(t("completion.submit"))

    def validate(self) -> str | None:
        text = self.report.toPlainText().strip()
        if self._needs_report and len(text) < rules.REPORT_MIN_CHARS:
            return t("completion.report_short", n=rules.REPORT_MIN_CHARS)
        link = self.link.text().strip()
        if link and not link.lower().startswith(("http://", "https://")):
            return t("completion.bad_link")
        return None

    def result_input(self) -> CompletionInput:
        return CompletionInput(
            mission_uuid=self._uuid,
            report=self.report.toPlainText().strip(),
            link=self.link.text().strip(),
            attachments=self.files.paths(),
            rubric={k: b.value() for k, b in self.scores.items()} if self._boss else None,
        )


# ------------------------------------------------------------------ missão personalizada
class MissionDialog(_FormDialog):
    def __init__(self, disciplines: list[Discipline], parent: QWidget | None = None) -> None:
        super().__init__(t("mission_form.window_title"), parent)
        self._request_id = str(uuid.uuid4())
        self.kind = QComboBox()
        for kind in rules.USER_KINDS:
            self.kind.addItem(t(f"mission.kind.{kind}"), kind)
        self.kind.setCurrentIndex(rules.USER_KINDS.index("side"))
        self.form.addRow(t("mission_form.kind"), self.kind)
        self.title = QLineEdit()
        self.title.setMaxLength(120)
        self.form.addRow(t("mission_form.title"), self.title)
        self.description = _text_edit(90)
        self.form.addRow(t("mission_form.description"), self.description)
        self.discipline = _discipline_combo(disciplines, None, optional=True)
        self.form.addRow(t("mission_form.discipline"), self.discipline)
        self.difficulty = QSpinBox()
        self.difficulty.setRange(1, 5)
        self.difficulty.setValue(2)
        self.form.addRow(t("mission_form.difficulty"), self.difficulty)
        self.steps = _text_edit(110)
        self.steps.setPlaceholderText(t("mission_form.steps_placeholder"))
        self.form.addRow(t("mission_form.steps"), self.steps)
        self.finish_layout(t("mission_form.note"))

    def _step_lines(self) -> tuple[str, ...]:
        return tuple(line.strip() for line in self.steps.toPlainText().splitlines() if line.strip())

    def validate(self) -> str | None:
        if len(self.title.text().strip()) < 3:
            return t("mission_form.title_short")
        if len(self._step_lines()) > 12:
            return t("mission_form.too_many_steps")
        return None

    def result_input(self) -> MissionInput:
        return MissionInput(
            request_id=self._request_id,
            kind=self.kind.currentData(),
            title=self.title.text().strip(),
            description=self.description.toPlainText().strip(),
            steps=self._step_lines(),
            discipline_id=self.discipline.currentData(),
            difficulty=self.difficulty.value(),
        )


# ------------------------------------------------------------------ projetos
class ProjectDialog(_FormDialog):
    def __init__(self, skills: list[SkillRow], existing: ProjectView | None = None, parent: QWidget | None = None) -> None:
        super().__init__(t("project_form.edit_title") if existing else t("project_form.new_title"), parent, width=600)
        p = existing.project if existing else None
        self._uuid = p.uuid if p else None
        self.name = QLineEdit(p.name if p else "")
        self.name.setMaxLength(120)
        self.form.addRow(t("project_form.name"), self.name)
        self.description = _text_edit(80)
        self.form.addRow(t("project_form.description"), self.description)
        self.technologies = QLineEdit(p.technologies if p else "")
        self.form.addRow(t("project_form.technologies"), self.technologies)
        self.objectives = _text_edit(60)
        self.form.addRow(t("project_form.objectives"), self.objectives)
        self.competencies = QLineEdit(p.competencies if p else "")
        self.form.addRow(t("project_form.competencies"), self.competencies)
        self.repository = QLineEdit(p.repository if p else "")
        self.repository.setPlaceholderText("https://…")
        self.form.addRow(t("project_form.repository"), self.repository)
        self.documentation = QLineEdit(p.documentation if p else "")
        self.form.addRow(t("project_form.documentation"), self.documentation)
        if p:
            self.description.setPlainText(p.description)
            self.objectives.setPlainText(p.objectives)
        self.skills = _skill_list(skills, {s.id for s in existing.skills} if existing else set())
        self.form.addRow(t("project_form.skills"), self.skills)
        self.steps = _text_edit(90)
        self.steps.setPlaceholderText(t("project_form.steps_placeholder"))
        if existing:
            self.steps.setPlainText("\n".join(s.title for s in existing.steps))
        self.form.addRow(t("project_form.steps"), self.steps)
        self.finish_layout(t("project_form.note"))

    def validate(self) -> str | None:
        if len(self.name.text().strip()) < 3:
            return t("project_form.name_short")
        repo = self.repository.text().strip()
        if repo and not repo.lower().startswith(("http://", "https://")):
            return t("completion.bad_link")
        return None

    def result_input(self) -> ProjectInput:
        return ProjectInput(
            name=self.name.text().strip(),
            description=self.description.toPlainText().strip(),
            technologies=self.technologies.text().strip(),
            objectives=self.objectives.toPlainText().strip(),
            competencies=self.competencies.text().strip(),
            repository=self.repository.text().strip(),
            documentation=self.documentation.text().strip(),
            skill_ids=_checked_ids(self.skills),
            steps=tuple(x.strip() for x in self.steps.toPlainText().splitlines() if x.strip()),
            project_uuid=self._uuid,
        )


class DeliveryDialog(_FormDialog):
    """Conclusão de projeto: resumo da entrega + anexos opcionais."""

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        super().__init__(t("delivery.window_title", name=name), parent)
        self.summary = _text_edit(130)
        self.summary.setPlaceholderText(t("delivery.placeholder"))
        self.form.addRow(t("delivery.summary", n=rules.REPORT_MIN_CHARS), self.summary)
        self.files = FileList()
        self.form.addRow(t("completion.files"), self.files)
        self.finish_layout(t("delivery.note"))
        self.save_btn.setText(t("delivery.submit"))

    def validate(self) -> str | None:
        if len(self.summary.toPlainText().strip()) < rules.REPORT_MIN_CHARS:
            return t("completion.report_short", n=rules.REPORT_MIN_CHARS)
        return None

    def result_value(self) -> tuple[str, tuple[Path, ...]]:
        return self.summary.toPlainText().strip(), self.files.paths()


# ------------------------------------------------------------------ cursos
def _date_edit(value: str | None, today: date) -> tuple[QCheckBox, QDateEdit]:
    check = QCheckBox(t("course_form.has_date"))
    edit = QDateEdit()
    edit.setCalendarPopup(True)
    edit.setDisplayFormat("dd/MM/yyyy")
    edit.setMaximumDate(QDate(today.year, today.month, today.day))
    day = date.fromisoformat(value) if value else today
    edit.setDate(QDate(day.year, day.month, day.day))
    check.setChecked(value is not None)
    edit.setEnabled(value is not None)
    check.toggled.connect(edit.setEnabled)
    return check, edit


def _row(*widgets: QWidget) -> QWidget:
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    for w in widgets:
        lay.addWidget(w)
    lay.addStretch(1)
    return box


class CourseDialog(_FormDialog):
    def __init__(self, disciplines: list[Discipline], skills: list[SkillRow], today: date,
                 existing: CourseView | None = None, parent: QWidget | None = None,
                 prefill: CourseInput | None = None) -> None:
        super().__init__(t("course_form.edit_title") if existing else t("course_form.new_title"), parent, width=600)
        c = existing.course if existing else None
        self._uuid = c.uuid if c else None
        self.name = QLineEdit(c.name if c else "")
        self.name.setMaxLength(160)
        self.form.addRow(t("course_form.name"), self.name)
        self.kind = QComboBox()
        for k in rules.COURSE_KINDS:
            self.kind.addItem(t(f"course.kind.{k}"), k)
        self.state = QComboBox()
        for s in rules.COURSE_STATES:
            self.state.addItem(t(f"course.state.{s}"), s)
        if c:
            self.kind.setCurrentIndex(rules.COURSE_KINDS.index(c.kind))
            self.state.setCurrentIndex(rules.COURSE_STATES.index(c.state))
        self.form.addRow(t("course_form.kind"), self.kind)
        self.form.addRow(t("course_form.state"), self.state)
        self.institution = QLineEdit(c.institution if c else "")
        self.form.addRow(t("course_form.institution"), self.institution)
        self.platform = QLineEdit(c.platform if c else "")
        self.form.addRow(t("course_form.platform"), self.platform)
        self.discipline = _discipline_combo(disciplines, c.discipline_id if c else None, optional=True)
        self.form.addRow(t("course_form.discipline"), self.discipline)
        self.started_check, self.started = _date_edit(c.started_on if c else None, today)
        self.form.addRow(t("course_form.started"), _row(self.started_check, self.started))
        self.finished_check, self.finished = _date_edit(c.finished_on if c else None, today)
        self.form.addRow(t("course_form.finished"), _row(self.finished_check, self.finished))
        self.hours = QSpinBox()
        self.hours.setRange(0, 5000)
        self.hours.setSpecialValueText(t("course_form.no_hours"))
        self.hours.setValue(c.hours or 0 if c else 0)
        self.form.addRow(t("course_form.hours"), self.hours)
        self.link = QLineEdit(c.link if c else "")
        self.link.setPlaceholderText("https://…")
        self.form.addRow(t("course_form.link"), self.link)
        self.description = _text_edit(70)
        if c:
            self.description.setPlainText(c.description)
        self.form.addRow(t("course_form.description"), self.description)
        self.skills = _skill_list(skills, {s.id for s in existing.skills} if existing else set())
        self.form.addRow(t("course_form.skills"), self.skills)
        if c is None and prefill is not None:
            self._apply_prefill(prefill)
        self.finish_layout(t("course_form.note"))

    def _apply_prefill(self, p: CourseInput) -> None:
        """Pré-preenche um curso novo (ex.: vindo do catálogo). Você ainda revisa e confirma."""
        self.name.setText(p.name)
        self.kind.setCurrentIndex(max(self.kind.findData(p.kind), 0))
        self.state.setCurrentIndex(max(self.state.findData(p.state), 0))
        self.institution.setText(p.institution)
        self.platform.setText(p.platform)
        index = self.discipline.findData(p.discipline_id)
        if index >= 0:
            self.discipline.setCurrentIndex(index)
        self.hours.setValue(p.hours or 0)
        self.link.setText(p.link)
        self.description.setPlainText(p.description)

    def validate(self) -> str | None:
        if len(self.name.text().strip()) < 3:
            return t("course_form.name_short")
        if self.state.currentData() == "completed" and not self.finished_check.isChecked():
            return t("course_form.need_finish")
        link = self.link.text().strip()
        if link and not link.lower().startswith(("http://", "https://")):
            return t("completion.bad_link")
        return None

    def result_input(self) -> CourseInput:
        def day(check: QCheckBox, edit: QDateEdit) -> date | None:
            if not check.isChecked():
                return None
            q = edit.date()
            return date(q.year(), q.month(), q.day())

        return CourseInput(
            name=self.name.text().strip(),
            kind=self.kind.currentData(),
            state=self.state.currentData(),
            institution=self.institution.text().strip(),
            platform=self.platform.text().strip(),
            discipline_id=self.discipline.currentData(),
            started_on=day(self.started_check, self.started),
            finished_on=day(self.finished_check, self.finished),
            hours=self.hours.value() or None,
            link=self.link.text().strip(),
            description=self.description.toPlainText().strip(),
            skill_ids=_checked_ids(self.skills),
            course_uuid=self._uuid,
        )
