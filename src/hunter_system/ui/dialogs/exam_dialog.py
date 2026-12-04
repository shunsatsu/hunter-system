"""Exame de Reavaliação: critérios → teoria → desafios práticos → envio."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hunter_system.domain import exam
from hunter_system.i18n import t
from hunter_system.services.reevaluation_service import ChallengeAnswer, ExamPlan, ExamSubmission
from hunter_system.ui.dialogs.quiz_dialog import QuestionSteps


class ExamDialog(QDialog):
    INTRO, THEORY, PRACTICE = 0, 1, 2

    def __init__(self, plan: ExamPlan, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.plan = plan
        self.setWindowTitle(t("exam.window_title", rank=plan.target_rank))
        self.setMinimumSize(700, 520)
        root = QVBoxLayout(self)
        root.addWidget(QLabel(t("exam.heading", rank=plan.target_rank), objectName="systemTitle"))
        self.step_label = QLabel(objectName="muted")
        root.addWidget(self.step_label)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        intro = QWidget()
        iv = QVBoxLayout(intro)
        text = QLabel(t(
            "exam.intro", questions=len(plan.questions), challenges=len(plan.challenges),
            percent=round(exam.PASS_RATIO * 100), disciplines=", ".join(plan.disciplines),
        ))
        text.setWordWrap(True)
        iv.addWidget(text)
        iv.addStretch(1)
        self.stack.addWidget(intro)

        self.theory = QuestionSteps(plan.questions)
        self.stack.addWidget(self.theory)

        practice = QWidget()
        pv = QVBoxLayout(practice)
        pv.addWidget(QLabel(t("exam.practice_intro"), objectName="muted"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner_v = QVBoxLayout(inner)
        form = QFormLayout()
        inner_v.addLayout(form)
        inner_v.addStretch(1)  # mantém os desafios no topo, sem espaços esticados entre as linhas
        self.challenge_text: dict[int, QPlainTextEdit] = {}
        self.challenge_link: dict[int, QLineEdit] = {}
        for c in plan.challenges:
            title = QLabel(t("exam.challenge_title", skill=c.skill_name, discipline=c.discipline_name), objectName="sectionTitle")
            form.addRow(title)
            body = QLabel(c.text)
            body.setWordWrap(True)
            form.addRow(body)
            edit = QPlainTextEdit()
            edit.setMaximumHeight(90)
            edit.setPlaceholderText(t("exam.challenge_placeholder"))
            link = QLineEdit()
            link.setPlaceholderText("https://… (" + t("exam.optional") + ")")
            form.addRow(t("exam.what_you_did"), edit)
            form.addRow(t("exam.link"), link)
            self.challenge_text[c.skill_id] = edit
            self.challenge_link[c.skill_id] = link
        scroll.setWidget(inner)
        pv.addWidget(scroll, 1)
        self.stack.addWidget(practice)

        self.error = QLabel(objectName="error")
        self.error.setWordWrap(True)
        root.addWidget(self.error)
        buttons = QHBoxLayout()
        cancel = QPushButton(t("exam.cancel"))
        self.back_btn = QPushButton(t("quiz.back"))
        self.next_btn = QPushButton(t("quiz.next"), objectName="primary")
        buttons.addWidget(cancel)
        buttons.addStretch(1)
        buttons.addWidget(self.back_btn)
        buttons.addWidget(self.next_btn)
        root.addLayout(buttons)
        cancel.clicked.connect(self.reject)
        self.back_btn.clicked.connect(self.go_back)
        self.next_btn.clicked.connect(self.go_next)
        self._refresh()

    # navegação: a teoria avança pergunta a pergunta dentro da etapa THEORY
    def go_next(self) -> None:
        self.error.setText("")
        page = self.stack.currentIndex()
        if page == self.THEORY:
            current = self.theory.widgets[self.theory.index]
            if current.choice() is None:
                self.error.setText(t("quiz.err.choose"))
                return
            if self.theory.index < len(self.theory.widgets) - 1:
                self.theory.stack.setCurrentIndex(self.theory.index + 1)
                self._refresh()
                return
        if page == self.PRACTICE:
            empty = sum(1 for e in self.challenge_text.values() if not e.toPlainText().strip())
            if empty and self.error.property("warned") is not True:
                self.error.setText(t("exam.warn_empty", count=empty))
                self.error.setProperty("warned", True)
                return
            self.accept()
            return
        self.stack.setCurrentIndex(page + 1)
        self._refresh()

    def go_back(self) -> None:
        self.error.setText("")
        page = self.stack.currentIndex()
        if page == self.THEORY and self.theory.index > 0:
            self.theory.stack.setCurrentIndex(self.theory.index - 1)
        elif page > 0:
            self.stack.setCurrentIndex(page - 1)
        self._refresh()

    def _refresh(self) -> None:
        page = self.stack.currentIndex()
        labels = {self.INTRO: t("exam.step.intro"), self.THEORY: t("exam.step.theory"), self.PRACTICE: t("exam.step.practice")}
        self.step_label.setText(labels[page])
        self.back_btn.setEnabled(page > 0)
        if page == self.INTRO:
            self.next_btn.setText(t("exam.begin"))
        elif page == self.PRACTICE:
            self.next_btn.setText(t("exam.submit"))
        else:
            self.next_btn.setText(t("quiz.next"))

    def submission(self) -> ExamSubmission:
        return ExamSubmission(
            self.plan.reevaluation_uuid,
            self.theory.answers(),
            {sid: ChallengeAnswer(e.toPlainText(), self.challenge_link[sid].text()) for sid, e in self.challenge_text.items()},
        )
