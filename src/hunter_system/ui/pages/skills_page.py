"""Página Habilidades: árvore visual por disciplina + painel de detalhes da habilidade."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hunter_system.domain.skills import SkillState
from hunter_system.i18n import t
from hunter_system.services.learning_service import SkillDetail, SkillDisciplines, SkillTree
from hunter_system.ui.formatting import format_day
from hunter_system.ui.pages.common import fit_columns, make_table
from hunter_system.ui.widgets.rpg import RpgWindow, bare_page, section_label
from hunter_system.ui.widgets.skill_tree import SkillTreeView, state_color


class SkillsPage(QWidget):
    discipline_changed = Signal(int)
    skill_selected = Signal(int)
    evidence_requested = Signal(int)
    quiz_requested = Signal(int)
    question_requested = Signal(int)
    reverse_evidence_requested = Signal(str, str)
    new_skill_requested = Signal(int)
    study_requested = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        root = bare_page(self)  # v0.8.0: janelas ÁRVORE DE HABILIDADES + HABILIDADE (modelo aprovado)
        tree_win = RpgWindow(t("skills.tree_window"))

        top = QHBoxLayout()
        top.addWidget(QLabel(t("skills.discipline")))
        self.discipline = QComboBox()
        self.discipline.setMinimumWidth(260)
        top.addWidget(self.discipline)
        legend = QLabel(
            "  ".join(
                f'<span style="color:{state_color(s)}">■</span> {t(f"skill.state.{s.code}")}' for s in SkillState
            ),
            objectName="muted",
        )
        legend.setTextFormat(Qt.TextFormat.RichText)
        top.addStretch(1)
        self.new_skill_btn = QPushButton(t("skills.new"))
        top.addWidget(self.new_skill_btn)
        tree_win.body.addLayout(top)
        self.tree = SkillTreeView()
        self.tree.setMinimumWidth(380)
        tree_win.body.addWidget(self.tree, 1)
        tree_win.body.addWidget(legend)
        root.addWidget(tree_win, 3)

        detail_win = RpgWindow(t("skills.detail_window"))
        detail_win.setMinimumWidth(460)
        detail = QWidget(objectName="rpgBody")
        detail_win.body.addWidget(detail, 1)
        outer = QVBoxLayout(detail)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget(objectName="pageInner")
        d = QVBoxLayout(inner)
        d.setContentsMargins(2, 2, 8, 2)
        d.setSpacing(6)
        self.name = QLabel(t("skills.pick"), objectName="detailTitle")
        self.name.setWordWrap(True)
        self.state = QLabel(objectName="detailState")
        self.meta = QLabel(objectName="muted")
        self.meta.setWordWrap(True)
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.prereqs = QLabel()
        self.prereqs.setWordWrap(True)
        self.prereqs.setTextFormat(Qt.TextFormat.PlainText)
        self.next_step = QLabel(objectName="systemLine")
        self.next_step.setWordWrap(True)
        self.challenge = QLabel()
        self.challenge.setWordWrap(True)
        for w in (self.name, self.state, self.meta, self.description, self.prereqs, self.next_step, self.challenge):
            d.addWidget(w)
        d.addWidget(section_label(t("skills.evidences")))
        self.evidences = make_table([t(f"skills.ev.col.{c}") for c in ("date", "kind", "status", "description")])
        self.evidences.setMinimumHeight(150)
        d.addWidget(self.evidences)
        note = QLabel(t("skills.evidence_note"), objectName="muted")
        note.setWordWrap(True)
        d.addWidget(note)
        d.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        actions = QVBoxLayout()
        actions.setContentsMargins(0, 8, 0, 0)
        row1 = QHBoxLayout()
        self.study_btn = QPushButton(t("skills.study"), objectName="primary")
        self.evidence_btn = QPushButton(t("skills.add_evidence"))
        self.quiz_btn = QPushButton(t("skills.quiz"))
        row1.addWidget(self.study_btn)
        row1.addWidget(self.evidence_btn)
        row2 = QHBoxLayout()
        self.reverse_btn = QPushButton(t("skills.reverse_evidence"))
        self.question_btn = QPushButton(t("skills.add_question"))
        row2.addWidget(self.quiz_btn)
        row2.addWidget(self.question_btn)
        row3 = QHBoxLayout()
        row3.addWidget(self.reverse_btn)
        row3.addStretch(1)
        actions.addLayout(row1)
        actions.addLayout(row2)
        actions.addLayout(row3)
        outer.addLayout(actions)
        root.addWidget(detail_win, 2)

        self._detail: SkillDetail | None = None
        self._set_actions_enabled(False)
        self.discipline.currentIndexChanged.connect(self._on_discipline)
        self.tree.skill_clicked.connect(self.skill_selected)
        self.evidences.itemSelectionChanged.connect(self._update_reverse)
        self.new_skill_btn.clicked.connect(lambda: self.new_skill_requested.emit(self.current_discipline() or 0))
        self.study_btn.clicked.connect(lambda: self._emit_for_skill(self.study_requested))
        self.evidence_btn.clicked.connect(lambda: self._emit_for_skill(self.evidence_requested))
        self.quiz_btn.clicked.connect(lambda: self._emit_for_skill(self.quiz_requested))
        self.question_btn.clicked.connect(lambda: self._emit_for_skill(self.question_requested))
        self.reverse_btn.clicked.connect(self._reverse_selected)

    # ------------------------------------------------------------------ dados
    def current_discipline(self) -> int | None:
        return self.discipline.currentData()

    def current_skill(self) -> int | None:
        return self._detail.view.skill.id if self._detail else None

    def show_disciplines(self, data: SkillDisciplines) -> None:
        current = self.current_discipline()
        self.discipline.blockSignals(True)
        self.discipline.clear()
        for d, count in data.disciplines:
            self.discipline.addItem(t("skills.discipline_item", name=d.name, count=count), d.id)
        index = self.discipline.findData(current) if current is not None else 0
        self.discipline.setCurrentIndex(max(index, 0))
        self.discipline.blockSignals(False)
        if self.current_discipline() is not None:
            self.discipline_changed.emit(self.current_discipline())

    def show_tree(self, tree: SkillTree) -> None:
        if tree.discipline.id != self.current_discipline():
            return
        self.tree.show_tree(
            [(v.skill.id, v.skill.name, v.state, v.skill.sort_order) for v in tree.skills], tree.depths, tree.edges()
        )
        if self._detail and self._detail.view.skill.discipline_id == tree.discipline.id:
            self.skill_selected.emit(self._detail.view.skill.id)

    def show_detail(self, detail: SkillDetail) -> None:
        self._detail = detail
        v = detail.view
        s = v.skill
        self.name.setText(s.name + (t("skills.custom") if s.is_custom else ""))
        self.state.setText(t("skills.state_line", state=t(f"skill.state.{v.state.code}"),
                             level=v.max_evidence_level))
        self.state.setStyleSheet(f"color: {state_color(v.state)};")
        self.meta.setText(t("skills.meta", discipline=s.discipline_name, category=s.category,
                            difficulty="★" * s.difficulty, questions=v.question_count))
        self.description.setText(s.description or t("skills.no_description"))
        if detail.prerequisite_names:
            groups = [" + ".join(g) for g in detail.prerequisite_names]
            text = t("skills.prereqs", groups=f"\n{t('skills.or')}\n".join(groups))
        else:
            text = t("skills.no_prereqs")
        if detail.dependents:
            text += "\n" + t("skills.dependents", names=", ".join(detail.dependents))
        self.prereqs.setText(text)
        self.next_step.setText(t(f"skills.next.{v.state.code}"))
        self.challenge.setText(t("skills.challenge", text=s.challenge) if s.challenge else "")
        self.evidences.setRowCount(0)
        for ev in detail.evidences:
            row = self.evidences.rowCount()
            self.evidences.insertRow(row)
            status = t("skills.ev.active") if ev.active else t("skills.ev.reversed", reason=ev.reversal_reason or "")
            # a descrição fica por último: é a coluna que estica no painel estreito
            cells = (format_day(ev.occurred_on), t(f"evidence.kind.{ev.kind}") + f" (N{ev.level})",
                     status, ev.description)
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, ev.uuid)
                item.setToolTip(ev.description + (f"\n{ev.link}" if ev.link else ""))
                self.evidences.setItem(row, col, item)
        fit_columns(self.evidences, 150)
        self._set_actions_enabled(True)
        locked = v.state == SkillState.LOCKED
        self.evidence_btn.setEnabled(not locked)
        self.quiz_btn.setEnabled(not locked and v.question_count > 0)
        self._update_reverse()

    # ------------------------------------------------------------------ ações
    def _on_discipline(self, _index: int) -> None:
        self._detail = None
        self._clear_detail()
        if self.current_discipline() is not None:
            self.discipline_changed.emit(self.current_discipline())

    def _clear_detail(self) -> None:
        self.name.setText(t("skills.pick"))
        for w in (self.state, self.meta, self.description, self.prereqs, self.next_step, self.challenge):
            w.setText("")
        self.evidences.setRowCount(0)
        self._set_actions_enabled(False)

    def _set_actions_enabled(self, enabled: bool) -> None:
        for b in (self.study_btn, self.evidence_btn, self.quiz_btn, self.question_btn, self.reverse_btn):
            b.setEnabled(enabled)

    def _emit_for_skill(self, signal: Signal) -> None:
        if self._detail:
            signal.emit(self._detail.view.skill.id)

    def _selected_evidence(self) -> tuple[str, str] | None:
        rows = self.evidences.selectionModel().selectedRows() if self.evidences.selectionModel() else []
        if not rows or self._detail is None:
            return None
        item = self.evidences.item(rows[0].row(), 2)
        ev = next(e for e in self._detail.evidences if e.uuid == item.data(Qt.ItemDataRole.UserRole))
        return (ev.uuid, ev.description) if ev.active and ev.source == "user" else None

    def _update_reverse(self) -> None:
        self.reverse_btn.setEnabled(self._selected_evidence() is not None)

    def _reverse_selected(self) -> None:
        chosen = self._selected_evidence()
        if chosen:
            self.reverse_evidence_requested.emit(*chosen)
