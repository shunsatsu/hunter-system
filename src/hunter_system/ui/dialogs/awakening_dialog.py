"""Assistente do Despertar (7 etapas). Só coleta dados; quem grava é o ProgressionService."""

from __future__ import annotations

import uuid

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.services.progression_service import AwakeningInput, Catalog

STEPS = 7


def _step_page(message: str) -> tuple[QWidget, QVBoxLayout]:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 8, 0, 0)
    msg = QLabel(message, objectName="systemLine")
    msg.setWordWrap(True)
    layout.addWidget(msg)
    return page, layout


class AwakeningDialog(QDialog):
    def __init__(self, catalog: Catalog, initial_name: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._request_id = str(uuid.uuid4())
        self._assessment: dict[int, int] = {}
        self._combos: dict[int, QComboBox] = {}
        self.setWindowTitle(t("awakening.window_title"))
        self.resize(640, 560)

        root = QVBoxLayout(self)
        root.addWidget(QLabel(t("awakening.header"), objectName="systemTitle"))
        self.step_label = QLabel(objectName="muted")
        root.addWidget(self.step_label)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.error = QLabel(objectName="error")
        self.error.setWordWrap(True)
        root.addWidget(self.error)

        # 1. nome
        page, lay = _step_page(t("awakening.s1.msg"))
        form = QFormLayout()
        self.name = QLineEdit(initial_name)
        self.name.setMaxLength(40)
        form.addRow(t("awakening.s1.name"), self.name)
        lay.addLayout(form)
        lay.addStretch(1)
        self.stack.addWidget(page)

        # 2. objetivos
        page, lay = _step_page(t("awakening.s2.msg"))
        form = QFormLayout()
        self.goals: dict[str, QLineEdit] = {}
        for horizon in ("short", "medium", "long"):
            edit = QLineEdit()
            edit.setMaxLength(300)
            self.goals[horizon] = edit
            form.addRow(t(f"character.goal.{horizon}"), edit)
        lay.addLayout(form)
        lay.addStretch(1)
        self.stack.addWidget(page)

        # 3. áreas
        page, lay = _step_page(t("awakening.s3.msg"))
        self.area_checks: dict[str, QCheckBox] = {}
        for area in catalog.areas:
            box = QCheckBox(area.name)
            self.area_checks[area.code] = box
            lay.addWidget(box)
        lay.addStretch(1)
        self.stack.addWidget(page)

        # 4. autoavaliação (montada ao entrar na etapa)
        page, lay = _step_page(t("awakening.s4.msg"))
        self.assess_scroll = QScrollArea()
        self.assess_scroll.setWidgetResizable(True)
        lay.addWidget(self.assess_scroll, 1)
        self.stack.addWidget(page)

        # 5. experiência
        page, lay = _step_page(t("awakening.s5.msg"))
        self.technologies = QPlainTextEdit()
        self.courses = QPlainTextEdit()
        self.projects = QPlainTextEdit()
        for key, edit in (("tech", self.technologies), ("courses", self.courses), ("projects", self.projects)):
            lay.addWidget(QLabel(t(f"awakening.s5.{key}")))
            edit.setMaximumHeight(80)
            lay.addWidget(edit)
        self.stack.addWidget(page)

        # 6. disponibilidade
        page, lay = _step_page(t("awakening.s6.msg"))
        form = QFormLayout()
        self.hours = QSpinBox()
        self.hours.setRange(0, 168)
        self.hours.setValue(5)
        self.days = QSpinBox()
        self.days.setRange(0, 7)
        self.days.setValue(3)
        form.addRow(t("awakening.s6.hours"), self.hours)
        form.addRow(t("awakening.s6.days"), self.days)
        lay.addLayout(form)
        lay.addStretch(1)
        self.stack.addWidget(page)

        # 7. resumo
        page, lay = _step_page(t("awakening.s7.msg"))
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)
        lay.addStretch(1)
        self.stack.addWidget(page)

        buttons = QHBoxLayout()
        self.postpone_btn = QPushButton(t("awakening.postpone"))
        self.back_btn = QPushButton(t("awakening.back"))
        self.next_btn = QPushButton(t("awakening.next"), objectName="primary")
        buttons.addWidget(self.postpone_btn)
        buttons.addStretch(1)
        buttons.addWidget(self.back_btn)
        buttons.addWidget(self.next_btn)
        root.addLayout(buttons)

        self.postpone_btn.clicked.connect(self.reject)
        self.back_btn.clicked.connect(self.go_back)
        self.next_btn.clicked.connect(self.go_next)
        self._show_step(0)

    # navegação ------------------------------------------------------------
    @property
    def step(self) -> int:
        return self.stack.currentIndex()

    def go_next(self) -> None:
        problem = self._validate(self.step)
        if problem:
            self.error.setText(problem)
            return
        if self.step == 3:
            self._store_assessment()
        if self.step == STEPS - 1:
            self.accept()
            return
        self._show_step(self.step + 1)

    def go_back(self) -> None:
        if self.step == 3:
            self._store_assessment()
        if self.step > 0:
            self._show_step(self.step - 1)

    def _show_step(self, index: int) -> None:
        self.error.clear()
        if index == 3:
            self._build_assessment()
        if index == STEPS - 1:
            self.summary.setText(self._summary_text())
        self.stack.setCurrentIndex(index)
        self.step_label.setText(t("awakening.step", n=index + 1, total=STEPS))
        self.back_btn.setEnabled(index > 0)
        self.next_btn.setText(t("awakening.finish") if index == STEPS - 1 else t("awakening.next"))

    def _validate(self, index: int) -> str | None:
        if index == 0 and not self.name.text().strip():
            return t("awakening.err.name")
        if index == 1 and not any(e.text().strip() for e in self.goals.values()):
            return t("awakening.err.goals")
        if index == 2 and not self.selected_areas():
            return t("awakening.err.areas")
        return None

    # autoavaliação --------------------------------------------------------
    def selected_areas(self) -> tuple[str, ...]:
        return tuple(code for code, box in self.area_checks.items() if box.isChecked())

    def _build_assessment(self) -> None:
        container = QWidget()
        layout = QVBoxLayout(container)
        self._combos = {}
        areas = {a.code: a for a in self._catalog.areas}
        for code in self.selected_areas():
            area = areas[code]
            layout.addWidget(QLabel(area.name, objectName="sectionTitle"))
            form = QFormLayout()
            for d in self._catalog.by_area(area.id):
                combo = QComboBox()
                for level in range(5):
                    combo.addItem(t(f"assess.{level}"), level)
                combo.setCurrentIndex(self._assessment.get(d.id, 0))
                self._combos[d.id] = combo
                form.addRow(d.name, combo)
            layout.addLayout(form)
        layout.addStretch(1)
        self.assess_scroll.setWidget(container)

    def _store_assessment(self) -> None:
        for discipline_id, combo in self._combos.items():
            self._assessment[discipline_id] = int(combo.currentData())

    def _current_assessment(self) -> dict[int, int]:
        allowed = {d.id for code in self.selected_areas() for a in self._catalog.areas if a.code == code
                   for d in self._catalog.by_area(a.id)}
        return {k: v for k, v in self._assessment.items() if k in allowed}

    def _summary_text(self) -> str:
        names = {a.code: a.name for a in self._catalog.areas}
        goals = [e.text().strip() for e in self.goals.values() if e.text().strip()]
        return t(
            "awakening.summary",
            name=self.name.text().strip(),
            goals="; ".join(goals),
            areas=", ".join(names[c] for c in self.selected_areas()),
            assessed=sum(1 for v in self._current_assessment().values() if v > 0),
            hours=self.hours.value(),
            days=self.days.value(),
        )

    # resultado ------------------------------------------------------------
    def result_input(self) -> AwakeningInput:
        return AwakeningInput(
            request_id=self._request_id,
            name=self.name.text(),
            goals={h: e.text() for h, e in self.goals.items()},
            interest_area_codes=self.selected_areas(),
            self_assessment=self._current_assessment(),
            technologies=self.technologies.toPlainText(),
            courses=self.courses.toPlainText(),
            projects=self.projects.toPlainText(),
            weekly_hours=self.hours.value(),
            weekly_days=self.days.value(),
        )
