"""Detalhe da disciplina (prompt mestre, seção 10): nível, habilidades, conteúdos,
avaliações, histórico, lacunas e próximos objetivos."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.services.learning_service import DisciplineDetail
from hunter_system.ui.formatting import format_datetime, format_day
from hunter_system.ui.pages.common import fit_columns, make_table
from hunter_system.ui.study_view import discipline_html, skill_study_html


class DisciplineDetailDialog(QDialog):
    def __init__(self, detail: DisciplineDetail, parent: QWidget | None = None,
                 on_study: Callable[[str, str], None] | None = None) -> None:
        super().__init__(parent)
        d = detail
        self._detail = detail
        self._on_study = on_study
        self.setWindowTitle(d.discipline.name)
        self.setMinimumSize(760, 560)
        root = QVBoxLayout(self)

        panel = QFrame(objectName="panel")
        p = QVBoxLayout(panel)
        p.setContentsMargins(20, 14, 20, 14)
        p.addWidget(QLabel(d.discipline.name, objectName="systemTitle"))
        lines = [
            t("detail.level", level=d.level.level, xp=d.level.total_xp, into=d.level.xp_into_level, need=d.level.xp_for_next),
            t("detail.contents", studied=d.contents_studied, total=d.contents_total),
            t("detail.self", value=t(f"assess.{d.self_assessment}") if d.self_assessment is not None else "—"),
        ]
        for line in lines:
            p.addWidget(QLabel(line))
        if d.next_objectives:
            objectives = ", ".join(v.skill.name for v in d.next_objectives)
            label = QLabel(t("detail.next", names=objectives), objectName="systemLine")
            label.setWordWrap(True)
            p.addWidget(label)
        root.addWidget(panel)

        tabs = QTabWidget()
        self.skills = make_table([t(f"detail.skills.col.{c}") for c in ("name", "category", "state", "evidence")])
        for v in d.skills:
            self._row(self.skills, (v.skill.name, v.skill.category, t(f"skill.state.{v.state.code}"), str(v.max_evidence_level)))
        tabs.addTab(self.skills, t("detail.tab.skills", n=len(d.skills)))

        attempts = make_table([t(f"detail.att.col.{c}") for c in ("date", "skill", "score", "result")])
        for name, a in d.attempts:
            self._row(attempts, (format_datetime(a.finished_at), name, f"{a.correct}/{a.total}",
                                 t("detail.passed") if a.passed else t("detail.failed")))
        tabs.addTab(attempts, t("detail.tab.assessments", n=len(d.attempts)))

        activities = make_table([t(f"detail.act.col.{c}") for c in ("date", "title", "xp")])
        for a in d.activities:
            xp = f"{a.xp_awarded}" + (t("detail.reversed") if a.reversed_at else "")
            self._row(activities, (format_day(a.occurred_on), a.title, xp))
        tabs.addTab(activities, t("detail.tab.history", n=len(d.activities)))

        gaps = make_table([t(f"detail.gap.col.{c}") for c in ("skill", "reason")])
        for g in d.gaps:
            self._row(gaps, (g.skill_name or "—", g.reason))
        tabs.addTab(gaps, t("detail.tab.gaps", n=len(d.gaps)))
        for table in (self.skills, attempts, activities, gaps):
            fit_columns(table, 300)
        root.addWidget(tabs, 1)
        note = QLabel(t("detail.note"), objectName="muted")
        note.setWordWrap(True)
        root.addWidget(note)
        self.study_btn = QPushButton(t("detail.study_discipline"), objectName="primary")
        self.study_skill_btn = QPushButton(t("detail.study_skill"))
        self.study_skill_btn.setEnabled(False)
        self.study_btn.setEnabled(on_study is not None)
        self.study_btn.clicked.connect(self.study_discipline)
        self.study_skill_btn.clicked.connect(self.study_selected_skill)
        self.skills.itemSelectionChanged.connect(
            lambda: self.study_skill_btn.setEnabled(on_study is not None and self._selected_skill() is not None))
        self.skills.cellDoubleClicked.connect(lambda *_: self.study_selected_skill())
        ok = QPushButton(t("form.ok"))
        ok.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addWidget(self.study_btn)
        row.addWidget(self.study_skill_btn)
        row.addStretch(1)
        row.addWidget(ok)
        root.addLayout(row)

    def _selected_skill(self):  # noqa: ANN202 — SkillView | None
        model = self.skills.selectionModel()
        rows = model.selectedRows() if model else []
        if not rows or rows[0].row() >= len(self._detail.skills):
            return None
        return self._detail.skills[rows[0].row()]

    def study_discipline(self) -> None:
        if self._on_study is None:
            return
        d = self._detail.discipline
        names = tuple(v.skill.name for v in self._detail.skills)
        self._on_study(d.name, discipline_html(d.name, d.code, names))

    def study_selected_skill(self) -> None:
        view = self._selected_skill()
        if view is not None and self._on_study is not None:
            self._on_study(view.skill.name, skill_study_html(view.skill))

    @staticmethod
    def _row(table, cells: tuple[str, ...]) -> None:  # noqa: ANN001
        r = table.rowCount()
        table.insertRow(r)
        for col, text in enumerate(cells):
            table.setItem(r, col, QTableWidgetItem(text))
