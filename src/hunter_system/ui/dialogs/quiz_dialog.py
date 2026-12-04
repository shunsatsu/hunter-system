"""Questionário, revisão e a parte teórica do exame: uma pergunta por vez.

A interface só coleta as escolhas. Quem corrige é o serviço (as respostas certas
nem chegam a este diálogo).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.services.learning_service import AnswerFeedback, PlannedQuestion


class QuestionWidget(QWidget):
    def __init__(self, number: int, total: int, question: PlannedQuestion, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.question = question
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(t("quiz.counter", n=number, total=total), objectName="muted"))
        prompt = QLabel(question.prompt, objectName="levelLabel")
        prompt.setWordWrap(True)
        layout.addWidget(prompt)
        self.group = QButtonGroup(self)
        self.buttons: list[QRadioButton] = []
        for i, option in enumerate(question.options):
            radio = QRadioButton(option)
            self.group.addButton(radio, i)
            self.buttons.append(radio)
            layout.addWidget(radio)
        layout.addStretch(1)

    def choice(self) -> int | None:
        chosen = self.group.checkedId()
        return chosen if chosen >= 0 else None

    def choose(self, index: int) -> None:
        self.buttons[index].setChecked(True)


class QuestionSteps(QWidget):
    """Sequência de perguntas com Voltar/Próxima (usada pelo questionário e pelo exame)."""

    def __init__(self, questions: tuple[PlannedQuestion, ...], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        self.widgets = [QuestionWidget(i + 1, len(questions), q) for i, q in enumerate(questions)]
        for w in self.widgets:
            self.stack.addWidget(w)
        layout.addWidget(self.stack, 1)

    @property
    def index(self) -> int:
        return self.stack.currentIndex()

    def answers(self) -> dict[int, int]:
        return {w.question.id: c for w in self.widgets if (c := w.choice()) is not None}

    def unanswered(self) -> int:
        return sum(1 for w in self.widgets if w.choice() is None)

    def answer_all(self, choices: dict[int, int]) -> None:
        for w in self.widgets:
            if w.question.id in choices:
                w.choose(choices[w.question.id])


class QuizDialog(QDialog):
    def __init__(self, title: str, questions: tuple[PlannedQuestion, ...], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(620, 420)
        root = QVBoxLayout(self)
        root.addWidget(QLabel(title, objectName="systemTitle"))
        self.steps = QuestionSteps(questions)
        root.addWidget(self.steps, 1)
        self.error = QLabel(objectName="error")
        root.addWidget(self.error)
        buttons = QHBoxLayout()
        cancel = QPushButton(t("quiz.cancel"))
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

    def go_back(self) -> None:
        self.steps.stack.setCurrentIndex(max(0, self.steps.index - 1))
        self._refresh()

    def go_next(self) -> None:
        current = self.steps.widgets[self.steps.index]
        if current.choice() is None:
            self.error.setText(t("quiz.err.choose"))
            return
        if self.steps.index == len(self.steps.widgets) - 1:
            self.accept()
            return
        self.steps.stack.setCurrentIndex(self.steps.index + 1)
        self._refresh()

    def _refresh(self) -> None:
        self.error.setText("")
        last = self.steps.index == len(self.steps.widgets) - 1
        self.back_btn.setEnabled(self.steps.index > 0)
        self.next_btn.setText(t("quiz.finish") if last else t("quiz.next"))

    def answers(self) -> dict[int, int]:
        return self.steps.answers()


class FeedbackDialog(QDialog):
    """Resultado com cada pergunta: sua resposta, a certa e a explicação."""

    def __init__(
        self, title: str, summary: list[str], feedback: tuple[AnswerFeedback, ...], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("app.title"))
        self.setMinimumSize(640, 480)
        root = QVBoxLayout(self)
        panel = QFrame(objectName="panel")
        p = QVBoxLayout(panel)
        p.setContentsMargins(20, 16, 20, 16)
        p.addWidget(QLabel(title, objectName="systemTitle"))
        for line in summary:
            label = QLabel(line)
            label.setWordWrap(True)
            p.addWidget(label)
        root.addWidget(panel)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        for i, fb in enumerate(feedback, start=1):
            q = fb.question
            mark = "✓" if fb.correct else "✗"
            head = QLabel(f"{mark} {i}. {q.prompt}", objectName="sectionTitle")
            head.setWordWrap(True)
            lay.addWidget(head)
            lines = [t("quiz.your_answer", text=q.options[fb.chosen_index])]
            if not fb.correct:
                lines.append(t("quiz.right_answer", text=q.options[q.correct_index]))
            if q.explanation:
                lines.append(q.explanation)
            body = QLabel("\n".join(lines), objectName="muted" if fb.correct else "")
            body.setWordWrap(True)
            lay.addWidget(body)
        lay.addStretch(1)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)
        ok = QPushButton(t("form.ok"), objectName="primary")
        ok.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(ok)
        root.addLayout(row)
