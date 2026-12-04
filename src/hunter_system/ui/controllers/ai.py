"""Agente de IA (Fase 6): liga a página ao AIService.

Pedidos à IA rodam na thread própria do serviço; a interface só recebe o resultado. Erros de
conexão ou resposta inválida viram texto explicativo na página, nunca travam o app.
"""

from __future__ import annotations

import logging

from hunter_system.domain import ai as rules
from hunter_system.errors import HunterError
from hunter_system.i18n import t
from hunter_system.ai.providers import AIProviderError
from hunter_system.services.ai_service import AIAnswer, AIRequest
from hunter_system.ui.controllers.base import Controller
from hunter_system.ui.dialogs.ai_dialog import AIConfigResult

log = logging.getLogger(__name__)


def describe(exc: BaseException) -> str | None:
    """Mensagem compreensível para erros esperados; None = erro inesperado."""
    if isinstance(exc, (HunterError, AIProviderError)):
        return str(exc)
    return None


class AIController(Controller):
    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.ai

    @property
    def page(self):  # noqa: ANN201
        return self.w.ai_page

    def refresh(self) -> None:
        self.run(self.svc.status(), self.page.show_status)
        self.run(self.w.services.learning.skills(), self.page.show_skills)
        self.run(self.svc.suggestions(), self.page.show_suggestions)

    def _fail(self, what: str):  # noqa: ANN202
        def handler(exc: BaseException) -> None:
            self.page.set_busy(False)
            text = describe(exc)
            if text is None:
                log.error("%s falhou", what, exc_info=exc)
                text = self.w._describe(exc)
            else:
                log.info("%s: %s", what, text)
            self.page.show_failure(text)
            self.w.statusBar().showMessage(text, 10000)
            self.refresh()
            self.w.ai_finished.emit(False)

        return handler

    # ------------------------------------------------------------------ configuração
    def configure(self) -> None:
        def with_status(status) -> None:  # noqa: ANN001
            result = self.w._ask_ai_config(status.config, status.has_key)
            if result is not None:
                self._apply(result)

        self.run(self.svc.status(), with_status)

    def _apply(self, result: AIConfigResult) -> None:
        def saved(config: rules.AIConfig) -> None:
            if result.key is not None or result.remove_key:
                self.run(self.svc.set_api_key(config.provider if config.enabled else self._key_owner(result),
                                              result.key), lambda _ok: None, self.failure("Chave de IA"))
            external = config.enabled and not rules.is_local(config.endpoint)
            has_consent = external and not rules.needs_consent(config)
            if external and result.consent != has_consent:
                self.run(self.svc.set_consent(result.consent), lambda _c: self._done(t("ai.saved")),
                         self.failure("Consentimento de IA", self.w.ai_finished))
            else:
                self._done(t("ai.saved"))

        self.run(self.svc.save_config(result.config), saved, self.failure("Configuração de IA", self.w.ai_finished))

    @staticmethod
    def _key_owner(result: AIConfigResult) -> str:
        return result.config.provider if result.config.enabled else "openai_compat"

    def _done(self, message: str) -> None:
        self.w.statusBar().showMessage(message, 6000)
        self.refresh()
        self.w.ai_finished.emit(True)

    # ------------------------------------------------------------------ conexão
    def test(self) -> None:
        self.page.set_busy(True, t("ai.testing"))

        def ok(models: list[str]) -> None:
            self.page.set_busy(False)
            config = self.svc.config()
            lines = [t("ai.models", count=len(models))]
            if config.model and models and config.model not in models:
                lines.append(t("ai.model_missing", model=config.model))
            self.w.notify("result", t("ai.connected"), lines, priority="normal", origin="ai")
            self._done(t("ai.connected"))

        self.run(self.svc.test_connection(), ok, self._fail("Teste de conexão da IA"))

    def disconnect(self) -> None:
        def ok(message: str) -> None:
            self.page.set_busy(False)
            self.w.notify("result", t("ai.disconnected"), [message], priority="normal", origin="ai")
            self._done(t("ai.disconnected"))

        self.page.set_busy(True, t("ai.disconnecting"))
        self.run(self.svc.disconnect(), ok, self._fail("Desconexão da IA"))

    # ------------------------------------------------------------------ pedidos
    def ask(self, request: AIRequest) -> None:
        self.page.set_busy(True, t("ai.working"))

        def ok(answer: AIAnswer) -> None:
            self.page.set_busy(False)
            self.page.show_answer(answer)
            self._done(t("ai.answered"))

        self.run(self.svc.ask(request), ok, self._fail("Pedido à IA"))

    def import_quiz(self, suggestion_uuid: str, skill_id: int | None) -> None:
        if skill_id is None:
            self.w._show_error(t("ai.import_need_skill"))
            return
        if not self.w._confirm(t("ai.import_title"), t("ai.import_confirm")):
            return

        def ok(count: int) -> None:
            self.w.notify("result", t("ai.imported", count=count), [t("ai.imported_note")], priority="normal",
                          origin="ai")
            self.w.learning.refresh()
            self._done(t("ai.imported", count=count))

        self.run(self.svc.accept_quiz(suggestion_uuid, skill_id), ok,
                 self.failure("Importação de perguntas da IA", self.w.ai_finished))

    def dismiss(self, suggestion_uuid: str) -> None:
        self.run(self.svc.dismiss(suggestion_uuid), lambda _ok: self._done(t("ai.dismissed")),
                 self.failure("Descartar sugestão", self.w.ai_finished))
