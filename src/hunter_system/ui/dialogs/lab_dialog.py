"""Diálogo de um laboratório: editor de SQL ou Python, respostas exatas, ou roteiro com relatório.

O diálogo só coleta o envio; quem corrige e registra é o LabService.
"""

from __future__ import annotations

import uuid
from html import escape

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.content.labs import Lab
from hunter_system.i18n import t
from hunter_system.services.lab_grader import Grade
from hunter_system.services.lab_service import LabSubmission


def _mono() -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setPointSize(max(font.pointSize(), 10))
    return font


class LabDialog(QDialog):
    def __init__(self, lab: Lab, draft: LabSubmission | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lab = lab
        self.setWindowTitle(t("labs.dialog_title", title=lab.title))
        self.resize(820, 700)
        layout = QVBoxLayout(self)

        intro = QTextBrowser()
        intro.setMaximumHeight(170)
        hints = "".join(f"<li>{escape(h)}</li>" for h in lab.hints)
        intro.setHtml(
            f"<p><b>{escape(t('labs.scenario'))}</b> {escape(lab.scenario)}</p>"
            f"<p><b>{escape(t('labs.task'))}</b> {escape(lab.task)}</p>"
            + (f"<p><b>{escape(t('labs.hints'))}</b></p><ul>{hints}</ul>" if hints else "")
        )
        layout.addWidget(intro)

        self.editor: QPlainTextEdit | None = None
        self.answers: list[QLineEdit] = []
        self.checks: list[QCheckBox] = []
        self.report: QPlainTextEdit | None = None

        if lab.kind in ("sql", "python"):
            label = t("labs.sql_label") if lab.kind == "sql" else t("labs.python_label")
            layout.addWidget(QLabel(label))
            self.editor = QPlainTextEdit()
            self.editor.setFont(_mono())
            self.editor.setTabStopDistance(4 * self.editor.fontMetrics().horizontalAdvance(" "))
            initial = draft.text if draft is not None and draft.text else lab.starter
            self.editor.setPlainText(initial)
            layout.addWidget(self.editor, 1)
            if lab.kind == "python":
                note = QLabel(t("labs.python_note"), objectName="muted")
                note.setWordWrap(True)
                layout.addWidget(note)
        elif lab.kind == "answer":
            box = QWidget()
            form = QFormLayout(box)
            for i, item in enumerate(lab.items):
                field = QLineEdit()
                if draft is not None and i < len(draft.answers):
                    field.setText(draft.answers[i])
                prompt = QLabel(f"{i + 1}. {item.prompt}")
                prompt.setWordWrap(True)
                form.addRow(prompt)
                form.addRow(field)
                self.answers.append(field)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(box)
            layout.addWidget(scroll, 1)
            note = QLabel(t("labs.answer_note"), objectName="muted")
            note.setWordWrap(True)
            layout.addWidget(note)
        else:
            layout.addWidget(QLabel(t("labs.checklist")))
            for i, step in enumerate(lab.checklist):
                check = QCheckBox(step)
                if draft is not None and i < len(draft.checked):
                    check.setChecked(draft.checked[i])
                layout.addWidget(check)
                self.checks.append(check)
            layout.addWidget(QLabel(t("labs.report", hint=lab.report_hint)))
            self.report = QPlainTextEdit()
            self.report.setPlaceholderText(lab.report_hint)
            if draft is not None:
                self.report.setPlainText(draft.text)
            layout.addWidget(self.report, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("labs.submit"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(t("labs.cancel"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def submission(self) -> LabSubmission:
        text = ""
        if self.editor is not None:
            text = self.editor.toPlainText()
        elif self.report is not None:
            text = self.report.toPlainText()
        return LabSubmission(
            attempt_uuid=str(uuid.uuid4()), lab_key=self.lab.key, text=text,
            answers=tuple(f.text() for f in self.answers), checked=tuple(c.isChecked() for c in self.checks),
        )


def result_html(lab: Lab, grade: Grade, extra: list[str]) -> str:
    """Resultado da correção: veredito, linhas explicativas, prévia do SQL e XP/evidência."""
    verdict = t("labs.passed") if grade.passed else t("labs.failed")
    color = "#3fb950" if grade.passed else "#f85149"
    parts = [f"<h2 style='color:{color}'>{escape(verdict)}</h2>",
             f"<p>{escape(t('labs.score', score=grade.score, total=grade.total))}</p>"]
    parts += [f"<p>{escape(line).replace(chr(10), '<br>')}</p>" for line in grade.lines]
    if grade.preview:
        head, *rows = grade.preview
        parts.append(f"<p><b>{escape(t('labs.preview'))}</b></p><table border='1' cellpadding='4' cellspacing='0'>")
        parts.append("<tr>" + "".join(f"<th>{escape(c)}</th>" for c in head) + "</tr>")
        parts += ["<tr>" + "".join(f"<td>{escape(v)}</td>" for v in r) + "</tr>" for r in rows]
        parts.append("</table>")
    if extra:
        parts.append("<ul>" + "".join(f"<li>{escape(x)}</li>" for x in extra) + "</ul>")
    if not grade.passed:
        parts.append(f"<p style='color:gray'>{escape(t('labs.retry'))}</p>")
    return "".join(parts)
