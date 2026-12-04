"""Segurança avançada (Fase 7): liga a página ao SecurityService."""

from __future__ import annotations

from pathlib import Path

from hunter_system.clock import utc_now
from hunter_system.errors import HunterError
from hunter_system.i18n import t
from hunter_system.services.security_service import ReviewItem
from hunter_system.ui.controllers.base import Controller
from hunter_system.ui.formatting import format_datetime


class SecurityController(Controller):
    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.security

    @property
    def page(self):  # noqa: ANN201
        return self.w.security_page

    def _ok(self, show, message: str | None = None):  # noqa: ANN001, ANN202
        def handler(value) -> None:  # noqa: ANN001
            self.page.set_busy(False)
            show(value)
            if message:
                self.w.statusBar().showMessage(message, 6000)
            self.w.security_finished.emit(True)

        return handler

    def _fail(self, what: str):  # noqa: ANN202
        def handler(exc: BaseException) -> None:
            self.page.set_busy(False)
            self.failure(what, self.w.security_finished)(exc)

        return handler

    def _start(self, future, show, what: str, message: str | None = None) -> None:  # noqa: ANN001
        self.page.set_busy(True)
        self.run(future, self._ok(show, message), self._fail(what))

    # ------------------------------------------------------------------ integridade
    def check_integrity(self) -> None:
        def show(report) -> None:  # noqa: ANN001
            self.page.show_integrity(report)
            if report.status == "error":
                failed = [t(f"security.check.{c.code}") for c in report.checks if c.status == "error"]
                self.w.notify("system", t("security.integrity_alert"), [", ".join(failed), t("security.recover_hint")],
                              priority="important", origin="system")

        self._start(self.svc.check_integrity(), show, "Verificação de integridade", t("security.checked"))

    def tamper_drill(self) -> None:
        if not self.w._confirm(t("security.drill"), t("security.drill_confirm")):
            return
        self._start(self.svc.tamper_drill(), self.page.show_drill, "Teste de adulteração", t("security.drill_done"))

    # ------------------------------------------------------------------ auditoria
    def load_audit(self, query: str = "") -> None:
        self._start(self.svc.audit_page(query), self.page.show_audit, "Leitura da auditoria")

    def export_audit(self) -> None:
        default = f"auditoria-{utc_now().astimezone():%Y%m%d-%H%M%S}.json"
        target = self.w._pick_save_file(t("security.audit_export"), str(self.w._paths.exports / default),
                                        t("security.json_filter"))
        if target is None:
            return
        self._start(self.svc.export_audit(target), lambda p: self.w._show_info(t("security.exported", path=str(p))),
                    "Exportação da auditoria")

    # ------------------------------------------------------------------ backups
    def verify_backups(self) -> None:
        self._start(self.svc.verify_backups(), self.page.show_backups, "Verificação de backups", t("security.verified"))

    def export_backup(self, source: Path) -> None:
        folder = self.w._pick_folder(t("security.export_backup"))
        if folder is None:
            return
        self._start(self.svc.export_backup(source, folder),
                    lambda p: self.w._show_info(t("security.backup_copied", path=str(p))), "Cópia de backup")

    def recover(self) -> None:
        def chosen(info) -> None:  # noqa: ANN001
            self.page.set_busy(False)
            if info is None:
                self.w._show_error(t("security.no_valid_backup"))
                self.w.security_finished.emit(False)
                return
            text = t("security.recover_confirm", name=info.path.name, date=format_datetime(info.created_at))
            if self.w._confirm(t("security.recover"), text):
                self.w.backup.run_restore(info.path, then_startup=False)
            self.w.security_finished.emit(True)

        self.page.set_busy(True)
        self.run(self.svc.latest_valid_backup(), chosen, self._fail("Recuperação"))

    # ------------------------------------------------------------------ permissões
    def review(self) -> None:
        self._start(self.svc.permission_review(), self.page.show_review, "Revisão de permissões")

    def review_action(self, item: ReviewItem) -> None:
        ai = self.w.services.ai
        try:
            if item.action == "revoke_consent":
                if not self.w._confirm(t("security.action.revoke_consent"), t("security.revoke_confirm", host=item.arg)):
                    return
                future = ai.revoke_consent(item.arg)
            elif item.action == "remove_key":
                if not self.w._confirm(t("security.action.remove_key"),
                                       t("security.remove_key_confirm", provider=item.arg)):
                    return
                future = ai.set_api_key(item.arg, None)
            else:
                return
        except HunterError as exc:
            self.w._show_error(str(exc))
            return

        def done(_value) -> None:  # noqa: ANN001
            self.page.set_busy(False)
            self.w.ai.refresh()
            self.review()

        self.page.set_busy(True)
        self.run(future, done, self._fail("Ação de permissão"))
