"""Página "Agente de IA" (Fase 6): estado da conexão, pedidos e sugestões pendentes.

A página só coleta e exibe. Tudo que a IA devolve aparece rotulado como sugestão; nada é gravado
sem uma ação sua (importar perguntas passa pelas validações do serviço de aprendizagem).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.domain import ai as rules
from hunter_system.i18n import t
from hunter_system.persistence.learning_repo import SkillRow
from hunter_system.services.ai_service import AIAnswer, AIRequest, AIStatus, AISuggestion, _summary
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import page_header, set_state

SKILL_TASKS = ("exercise", "quiz", "interview")


class AIPage(QWidget):
    configure_requested = Signal()
    test_requested = Signal()
    disconnect_requested = Signal()
    ask_requested = Signal(object)  # AIRequest
    import_requested = Signal(str, object)  # uuid, skill_id | None
    dismiss_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        page_header(layout, t("ai.title"), t("ai.subtitle"))

        # Estado da conexão ---------------------------------------------------
        status_box = QFrame(objectName="panel")
        sb = QVBoxLayout(status_box)
        self.status_label = QLabel(objectName="muted")
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.state_label = QLabel()
        sb.addWidget(self.state_label)
        sb.addWidget(self.status_label)
        row = QHBoxLayout()
        self.config_btn = QPushButton(t("ai.configure"))
        self.test_btn = QPushButton(t("ai.test"))
        self.disconnect_btn = QPushButton(t("ai.disconnect"))
        for b in (self.config_btn, self.test_btn, self.disconnect_btn):
            row.addWidget(b)
        row.addStretch(1)
        sb.addLayout(row)
        layout.addWidget(status_box)

        split = QSplitter(Qt.Orientation.Horizontal)
        # Pedido + resposta -----------------------------------------------------
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        form = QHBoxLayout()
        self.task_combo = QComboBox()
        for task in rules.TASKS:
            self.task_combo.addItem(t(f"ai.task.{task}"), task)
        self.skill_combo = QComboBox()
        self.skill_combo.setMinimumWidth(220)
        self.questions = QSpinBox()
        self.questions.setRange(1, 10)
        self.questions.setValue(3)
        self.questions.setPrefix(t("ai.questions_prefix"))
        form.addWidget(self.task_combo)
        form.addWidget(self.skill_combo, 1)
        form.addWidget(self.questions)
        lv.addLayout(form)
        self.task_hint = QLabel(objectName="muted")
        self.task_hint.setWordWrap(True)
        lv.addWidget(self.task_hint)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText(t("ai.text_placeholder"))
        self.text.setMaximumHeight(120)
        lv.addWidget(self.text)
        send_row = QHBoxLayout()
        self.send_btn = QPushButton(t("ai.send"), objectName="primary")
        self.busy_label = QLabel(objectName="muted")
        send_row.addWidget(self.send_btn)
        send_row.addWidget(self.busy_label, 1)
        lv.addLayout(send_row)
        self.answer_meta = QLabel(objectName="muted")
        self.answer_meta.setWordWrap(True)
        lv.addWidget(self.answer_meta)
        self.answer = QTextBrowser()
        self.answer.setPlaceholderText(t("ai.answer_placeholder"))
        lv.addWidget(self.answer, 1)
        split.addWidget(left)

        # Sugestões pendentes -------------------------------------------------
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.addWidget(QLabel(t("ai.suggestions"), objectName="sectionTitle"))
        self.suggestions = QListWidget(objectName="plainList")
        self.suggestions.setWordWrap(True)
        self.suggestions.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rv.addWidget(self.suggestions, 1)
        self.suggestion_view = QTextBrowser()
        rv.addWidget(self.suggestion_view, 1)
        srow = QHBoxLayout()
        self.import_btn = QPushButton(t("ai.import"))
        self.dismiss_btn = QPushButton(t("ai.dismiss"))
        srow.addWidget(self.import_btn)
        srow.addWidget(self.dismiss_btn)
        srow.addStretch(1)
        rv.addLayout(srow)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        layout.addWidget(split, 1)

        self.config_btn.clicked.connect(self.configure_requested)
        self.test_btn.clicked.connect(self.test_requested)
        self.disconnect_btn.clicked.connect(self.disconnect_requested)
        self.send_btn.clicked.connect(self._emit_ask)
        self.task_combo.currentIndexChanged.connect(self._update_form)
        self.suggestions.currentItemChanged.connect(self._on_suggestion)
        self.import_btn.clicked.connect(self._emit_import)
        self.dismiss_btn.clicked.connect(self._emit_dismiss)
        self._status: AIStatus | None = None
        self._busy = False
        self._update_form()
        self._on_suggestion(None)

    # ------------------------------------------------------------------ dados
    def show_status(self, status: AIStatus) -> None:
        self._status = status
        c = status.config
        if not c.enabled:
            self.state_label.setText(t("ai.state.off"))
            set_state(self.state_label, "bad")
            lines = [t("ai.off_explain")]
        else:
            external = not rules.is_local(c.endpoint)
            if status.needs_consent:
                self.state_label.setText(t("ai.state.consent"))
                set_state(self.state_label, "bad")
            elif status.connected_models is not None:
                self.state_label.setText(t("ai.state.connected", count=len(status.connected_models)))
                set_state(self.state_label, "ok")
            else:
                self.state_label.setText(t("ai.state.ready"))
                set_state(self.state_label, "ok")
            lines = [
                t("ai.line.provider", provider=t(f"ai.provider.{c.provider}"), model=c.model),
                t("ai.line.endpoint", endpoint=c.endpoint,
                  where=t("ai.where.external") if external else t("ai.where.local")),
                t("ai.line.key", state=t("ai.key.saved") if status.has_key else t("ai.key.none")),
                t("ai.line.usage", used=status.used_today, limit=c.daily_requests),
            ]
        if status.config_warning:
            lines.append(status.config_warning)
        self.status_label.setText("\n".join(lines))
        self._update_buttons()

    def show_skills(self, skills: list[SkillRow]) -> None:
        current = self.skill_combo.currentData()
        self.skill_combo.clear()
        self.skill_combo.addItem(t("ai.no_skill"), None)
        for s in sorted(skills, key=lambda s: (s.discipline_name.lower(), s.name.lower())):
            self.skill_combo.addItem(f"{s.discipline_name} — {s.name}", s.id)
        index = self.skill_combo.findData(current)
        self.skill_combo.setCurrentIndex(max(index, 0))

    def show_answer(self, answer: AIAnswer) -> None:
        where = t("ai.where.external") if answer.external else t("ai.where.local")
        self.answer_meta.setText(t("ai.answer_meta", model=answer.model, seconds=f"{answer.duration_ms / 1000:.1f}",
                                   where=where))
        self.answer.setPlainText(answer.text)

    def show_failure(self, text: str) -> None:
        self.answer_meta.setText(t("ai.failed"))
        self.answer.setPlainText(text)

    def show_suggestions(self, items: list[AISuggestion]) -> None:
        wanted = self.selected_suggestion()
        self.suggestions.clear()
        for s in items:
            label = t(f"ai.task.{s.task}") + (f" · {s.skill_name}" if s.skill_name else "")
            item = QListWidgetItem(f"{label}\n{format_datetime(s.created_at)}")
            item.setData(Qt.ItemDataRole.UserRole, s)
            self.suggestions.addItem(item)
            if wanted is not None and s.uuid == wanted.uuid:
                self.suggestions.setCurrentItem(item)
        if self.suggestions.currentItem() is None:
            self._on_suggestion(None)

    def set_busy(self, busy: bool, text: str = "") -> None:
        self._busy = busy
        self.busy_label.setText(text)
        self._update_buttons()

    # ------------------------------------------------------------------ interno
    def selected_suggestion(self) -> AISuggestion | None:
        item = self.suggestions.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def current_request(self) -> AIRequest:
        return AIRequest(self.task_combo.currentData(), self.text.toPlainText().strip(), self.skill_combo.currentData(),
                         self.questions.value())

    def _emit_ask(self) -> None:
        self.ask_requested.emit(self.current_request())

    def _emit_import(self) -> None:
        s = self.selected_suggestion()
        if s is not None:
            self.import_requested.emit(s.uuid, s.skill_id if s.skill_id is not None else self.skill_combo.currentData())

    def _emit_dismiss(self) -> None:
        s = self.selected_suggestion()
        if s is not None:
            self.dismiss_requested.emit(s.uuid)

    def _update_form(self) -> None:
        task = self.task_combo.currentData()
        self.questions.setVisible(task == "quiz")
        self.task_hint.setText(t(f"ai.hint.{task}"))
        self._update_buttons()

    def _on_suggestion(self, item: QListWidgetItem | None, _prev: QListWidgetItem | None = None) -> None:
        s = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        if s is None:
            self.suggestion_view.setPlainText(t("ai.suggestion_empty"))
        else:
            self.suggestion_view.setPlainText(t("ai.suggestion_label") + "\n\n" + _summary(s.task, s.payload))
        self._update_buttons()

    def _update_buttons(self) -> None:
        enabled = self._status is not None and self._status.config.enabled
        allowed = enabled and not (self._status.needs_consent if self._status else True)
        self.send_btn.setEnabled(allowed and not self._busy)
        self.test_btn.setEnabled(allowed and not self._busy)
        self.disconnect_btn.setEnabled(enabled and not self._busy)
        s = self.selected_suggestion()
        self.import_btn.setEnabled(s is not None and s.task == "quiz" and not self._busy)
        self.dismiss_btn.setEnabled(s is not None and not self._busy)
