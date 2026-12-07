"""Página "Segurança" (Fase 7): integridade, auditoria, backups avançados e permissões."""

from __future__ import annotations

import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from hunter_system.i18n import t
from hunter_system.persistence.integrity import IntegrityReport
from hunter_system.persistence.tamper_drill import DrillReport
from hunter_system.services.security_service import AuditPage, BackupCheck, ReviewItem
from hunter_system.ui.formatting import format_datetime
from hunter_system.ui.pages.common import fit_columns, make_table, page_header, set_state
from hunter_system.ui.theme import current_tokens

_ICON = {"ok": "✔", "warning": "⚠", "error": "✖"}
_COLOR_KEY = {"ok": "success", "warning": "gold", "error": "danger"}


def _status_item(status: str) -> QTableWidgetItem:
    item = QTableWidgetItem(f"{_ICON[status]} {t(f'security.status.{status}')}")
    item.setForeground(QColor(getattr(current_tokens(), _COLOR_KEY[status])))
    return item


def _fill(table: QTableWidget, rows: list[tuple[QTableWidgetItem | str, ...]], data: list[object]) -> None:
    table.setRowCount(0)
    for values, payload in zip(rows, data, strict=True):
        r = table.rowCount()
        table.insertRow(r)
        for c, value in enumerate(values):
            cell = value if isinstance(value, QTableWidgetItem) else QTableWidgetItem(value)
            cell.setData(Qt.ItemDataRole.UserRole, payload)
            cell.setToolTip(cell.text())
            table.setItem(r, c, cell)
    fit_columns(table)


def _selected(table: QTableWidget) -> object | None:
    rows = table.selectionModel().selectedRows()
    return table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None


def _intro(text: str) -> QLabel:
    label = QLabel(text, objectName="muted")
    label.setWordWrap(True)
    return label


class SecurityPage(QWidget):
    integrity_requested = Signal()
    drill_requested = Signal()
    audit_requested = Signal(str)
    audit_export_requested = Signal()
    backups_verify_requested = Signal()
    backup_export_requested = Signal(object)  # Path
    recover_requested = Signal()
    review_requested = Signal()
    review_action_requested = Signal(object)  # ReviewItem

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        page_header(layout, t("security.title"), t("security.subtitle"))
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self._pending = 0  # pedidos em andamento (podem ser vários ao abrir a página)

        # Integridade ---------------------------------------------------------
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.addWidget(_intro(t("security.integrity_intro")))
        row = QHBoxLayout()
        self.check_btn = QPushButton(t("security.check"), objectName="primary")
        self.drill_btn = QPushButton(t("security.drill"))
        row.addWidget(self.check_btn)
        row.addWidget(self.drill_btn)
        row.addStretch(1)
        v.addLayout(row)
        self.integrity_state = QLabel()
        v.addWidget(self.integrity_state)
        self.checks = make_table([t("security.col.status"), t("security.col.check"), t("security.col.result")])
        v.addWidget(self.checks, 2)
        self.check_detail = QTextBrowser()
        self.check_detail.setPlaceholderText(t("security.detail_placeholder"))
        v.addWidget(self.check_detail, 1)
        self.tabs.addTab(tab, t("security.tab.integrity"))

        # Auditoria -----------------------------------------------------------
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.addWidget(_intro(t("security.audit_intro")))
        row = QHBoxLayout()
        self.audit_query = QLineEdit()
        self.audit_query.setPlaceholderText(t("security.audit_search"))
        self.audit_search_btn = QPushButton(t("security.search"))
        self.audit_export_btn = QPushButton(t("security.audit_export"))
        row.addWidget(self.audit_query, 1)
        row.addWidget(self.audit_search_btn)
        row.addWidget(self.audit_export_btn)
        v.addLayout(row)
        self.audit_state = QLabel()
        v.addWidget(self.audit_state)
        self.audit = make_table([t("security.col.date"), t("security.col.event"), t("security.col.origin"),
                                 t("security.col.details")])
        v.addWidget(self.audit, 1)
        self.tabs.addTab(tab, t("security.tab.audit"))

        # Backups -------------------------------------------------------------
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.addWidget(_intro(t("security.backups_intro")))
        row = QHBoxLayout()
        self.verify_btn = QPushButton(t("security.verify_backups"), objectName="primary")
        self.export_btn = QPushButton(t("security.export_backup"))
        self.recover_btn = QPushButton(t("security.recover"))
        for b in (self.verify_btn, self.export_btn, self.recover_btn):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)
        self.backups = make_table([t("security.col.status"), t("security.col.file"), t("security.col.date"),
                                   t("security.col.result")])
        v.addWidget(self.backups, 1)
        self.tabs.addTab(tab, t("security.tab.backups"))

        # Permissões ----------------------------------------------------------
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.addWidget(_intro(t("security.review_intro")))
        row = QHBoxLayout()
        self.review_btn = QPushButton(t("security.review"), objectName="primary")
        self.action_btn = QPushButton(t("security.action"))
        row.addWidget(self.review_btn)
        row.addWidget(self.action_btn)
        row.addStretch(1)
        v.addLayout(row)
        self.review = make_table([t("security.col.status"), t("security.col.item"), t("security.col.result")])
        v.addWidget(self.review, 1)
        self.tabs.addTab(tab, t("security.tab.permissions"))

        self.check_btn.clicked.connect(self.integrity_requested)
        self.drill_btn.clicked.connect(self.drill_requested)
        self.audit_search_btn.clicked.connect(lambda: self.audit_requested.emit(self.audit_query.text()))
        self.audit_query.returnPressed.connect(lambda: self.audit_requested.emit(self.audit_query.text()))
        self.audit_export_btn.clicked.connect(self.audit_export_requested)
        self.verify_btn.clicked.connect(self.backups_verify_requested)
        self.export_btn.clicked.connect(self._emit_export)
        self.recover_btn.clicked.connect(self.recover_requested)
        self.review_btn.clicked.connect(self.review_requested)
        self.action_btn.clicked.connect(self._emit_action)
        self.checks.itemSelectionChanged.connect(self._show_check_detail)
        self.backups.itemSelectionChanged.connect(self._update_buttons)
        self.review.itemSelectionChanged.connect(self._update_buttons)
        self._update_buttons()

    # ------------------------------------------------------------------ dados
    def show_integrity(self, report: IntegrityReport) -> None:
        self.integrity_state.setText(t(f"security.overall.{report.status}"))
        set_state(self.integrity_state, "ok" if report.status == "ok" else "bad")
        _fill(self.checks, [(_status_item(c.status), t(f"security.check.{c.code}"), c.summary) for c in report.checks],
              list(report.checks))
        self.check_detail.clear()

    def show_drill(self, report: DrillReport) -> None:
        applicable = [r for r in report.results if r.applicable]
        detected = sum(1 for r in applicable if r.detected)
        status = "ok" if report.all_detected and report.copies_removed else "error"
        self.integrity_state.setText(t("security.drill_summary", detected=detected, total=len(applicable),
                                       removed=t("security.removed_yes") if report.copies_removed
                                       else t("security.removed_no")))
        set_state(self.integrity_state, "ok" if status == "ok" else "bad")
        rows = []
        for r in report.results:
            s = "warning" if not r.applicable else "ok" if r.detected else "error"
            label = t("security.drill_detected") if r.detected else t("security.drill_na") if not r.applicable \
                else t("security.drill_missed")
            rows.append((_status_item(s), t(f"security.scenario.{r.code}"), f"{label} — {r.detail}"))
        _fill(self.checks, rows, list(report.results))
        self.check_detail.setPlainText(t("security.drill_note"))

    def show_audit(self, page: AuditPage) -> None:
        self.audit_state.setText(t("security.chain_ok" if page.chain_ok else "security.chain_bad", shown=len(page.entries),
                                   total=page.total))
        set_state(self.audit_state, "ok" if page.chain_ok else "bad")
        rows = [(format_datetime(e.occurred_at), e.event_type, e.origin,
                 json.dumps(e.payload, ensure_ascii=False)[:300]) for e in page.entries]
        _fill(self.audit, rows, list(page.entries))

    def show_backups(self, checks: list[BackupCheck]) -> None:
        rows = [(_status_item("ok" if c.ok else "error"), c.path.name,
                 format_datetime(c.info.created_at) if c.info else "—", c.detail) for c in checks]
        _fill(self.backups, rows, list(checks))
        self._update_buttons()

    def show_review(self, items: list[ReviewItem]) -> None:
        _fill(self.review, [(_status_item(i.status), i.title, i.detail) for i in items], list(items))
        self._update_buttons()

    @property
    def _busy(self) -> bool:
        return self._pending > 0

    def set_busy(self, busy: bool) -> None:
        self._pending = self._pending + 1 if busy else max(0, self._pending - 1)
        self._update_buttons()

    # ------------------------------------------------------------------ interno
    def _show_check_detail(self) -> None:
        item = _selected(self.checks)
        details = getattr(item, "details", None)
        if details is not None:
            self.check_detail.setPlainText("\n".join(details) if details else t("security.no_details"))

    def selected_backup(self) -> BackupCheck | None:
        item = _selected(self.backups)
        return item if isinstance(item, BackupCheck) else None

    def selected_review(self) -> ReviewItem | None:
        item = _selected(self.review)
        return item if isinstance(item, ReviewItem) else None

    def _emit_export(self) -> None:
        b = self.selected_backup()
        if b is not None:
            self.backup_export_requested.emit(b.path)

    def _emit_action(self) -> None:
        item = self.selected_review()
        if item is not None and item.action:
            self.review_action_requested.emit(item)

    def _update_buttons(self) -> None:
        idle = not self._busy
        for b in (self.check_btn, self.drill_btn, self.verify_btn, self.recover_btn, self.review_btn,
                  self.audit_export_btn, self.audit_search_btn):
            b.setEnabled(idle)
        backup = self.selected_backup()
        self.export_btn.setEnabled(idle and backup is not None and backup.ok)
        item = self.selected_review()
        self.action_btn.setEnabled(idle and item is not None and item.action is not None)
        self.action_btn.setText(t(f"security.action.{item.action}") if item is not None and item.action
                                else t("security.action"))
