"""Central de notificações da janela (Fase 5).

Todos os controladores anunciam pelo método `notify`. Ele:
1. evita repetição (o mesmo aviso em menos de 30 s é ignorado; `dedupe_key` vale para sempre);
2. grava no histórico (NotificationService);
3. apresenta conforme prioridade e modo escolhido: área central, aviso discreto ou só histórico
   (nesse caso o título vai para a barra de status, para a ação do usuário nunca ficar sem resposta).
"""

from __future__ import annotations

import time

from hunter_system.domain import notifications as rules
from hunter_system.domain.skills import SkillState
from hunter_system.i18n import t
from hunter_system.services.notification_service import Notification, NotificationInput
from hunter_system.services.progression_service import ActivityResult
from hunter_system.services.skill_states import SkillChange
from hunter_system.ui.controllers.base import Controller
from hunter_system.ui.sound import sound_for_kind

REPEAT_WINDOW = 30.0

NOTICE_KINDS = {
    "item": "item_obtained",
    "special": "mission_unlocked",
    "hidden": "hidden_discovered",
    "event": "event_available",
    "achievement": "achievement_unlocked",
    "title": "title_obtained",
    "trophy": "trophy_unlocked",
}


def result_kind(activity: ActivityResult | None, changes, default: str = "result") -> str:  # noqa: ANN001
    """Escolhe o tipo mais relevante de um resultado (domínio > desbloqueio > nível > padrão)."""
    changes = list(changes or ())
    if any(c.after == SkillState.MASTERED for c in changes):
        return "skill_mastered"
    if any(c.after == SkillState.UNLOCKED and c.before < SkillState.UNLOCKED for c in changes):
        return "skill_unlocked"
    if activity is not None and not activity.duplicate and activity.leveled_up:
        return "level_up"
    return default


class NotificationController(Controller):
    def __init__(self, window) -> None:  # noqa: ANN001
        super().__init__(window)
        self._recent: dict[tuple, float] = {}
        page = window.notifications_page
        page.mark_all_requested.connect(self.mark_all_read)
        page.mark_requested.connect(self.mark_read)
        page.filter_changed.connect(lambda _unread: self.refresh())

    @property
    def svc(self):  # noqa: ANN201
        return self.w.services.notifications

    def refresh(self) -> None:
        page = self.w.notifications_page
        self.run(self.svc.history(unread_only=page.unread_only), page.show_history)
        self.run(self.svc.unread_count(), self.w._set_unread)

    # ------------------------------------------------------------------ anunciar
    def notify(self, kind: str, title: str, lines: list[str] | tuple[str, ...] = (), *, priority: str | None = None,
               origin: str = "system", dedupe_key: str | None = None) -> None:
        lines = tuple(str(x) for x in lines)
        priority = priority or rules.kind_def(kind).priority
        now = time.monotonic()
        key = (kind, title, lines)
        self._recent = {k: v for k, v in self._recent.items() if now - v < REPEAT_WINDOW}
        if key in self._recent:
            return
        self._recent[key] = now
        data = NotificationInput(kind, title, lines, priority, origin, dedupe_key)
        if dedupe_key is None:
            # Apresenta já (resposta imediata à ação); grava em segundo plano.
            self._present(kind, title, lines, priority)
            self.run(self.svc.publish(data), lambda _n: self._count())
            return

        def published(n: Notification | None) -> None:
            if n is not None:
                self._present(kind, title, lines, priority)
                self._count()

        self.run(self.svc.publish(data), published)

    def _present(self, kind: str, title: str, lines: tuple[str, ...], priority: str) -> None:
        where = rules.presentation(priority, self.w._store.current.notifications_mode)
        if where in ("central", "toast"):
            self.w._sound_event(sound_for_kind(kind, priority))
        if where == "central":
            self.w._show_system_message(title, list(lines), kind=kind)
        elif where == "toast":
            self.w._show_toast(title, list(lines), kind=kind)
        else:
            self.w.statusBar().showMessage(f"{rules.kind_def(kind).icon} {title}", 6000)

    def _count(self) -> None:
        self.run(self.svc.unread_count(), self.w._set_unread)
        if self.w.stack.currentWidget() is self.w.notifications_page:
            self.refresh()

    def announce_result(self, title: str, lines: list[str], activity: ActivityResult | None,
                        changes: tuple[SkillChange, ...] | list[SkillChange], *, default: str = "result",
                        origin: str = "system") -> None:
        self.notify(result_kind(activity, changes, default), title, lines, origin=origin)

    # ------------------------------------------------------------------ histórico
    def mark_read(self, notification_uuid: str) -> None:
        self.run(self.svc.mark_read(notification_uuid), lambda _n: self.refresh())

    def mark_all_read(self) -> None:
        def done(count: int) -> None:
            self.w.statusBar().showMessage(t("notifications.marked", count=count), 5000)
            self.refresh()

        self.run(self.svc.mark_all_read(), done)
