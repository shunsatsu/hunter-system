"""Base dos controladores da janela (decisão L10).

Cada controlador cuida de uma área (progressão, backup, aprendizagem, Reavaliação):
chama os serviços, abre diálogos pelos métodos-gancho da janela (`_ask_*`,
`_show_*`, `_confirm`) e atualiza as páginas. A janela fica só com a moldura,
a navegação e esses ganchos — que os testes substituem sem abrir janelas modais.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import Future
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import SignalInstance

from hunter_system.domain.attributes import BY_CODE as ATTRIBUTE_DEFS
from hunter_system.domain.skills import SkillState
from hunter_system.i18n import t
from hunter_system.services.progression_service import ActivityResult
from hunter_system.services.skill_states import SkillChange

if TYPE_CHECKING:
    from hunter_system.ui.main_window import MainWindow

log = logging.getLogger(__name__)


class Controller:
    def __init__(self, window: MainWindow) -> None:
        self.w = window

    def run(self, future: Future[Any], ok: Callable[[Any], None], fail: Callable[[BaseException], None] | None = None) -> None:
        self.w._call(future, ok, fail or self.w._on_background_error)

    def failure(self, what: str, signal: SignalInstance | None = None) -> Callable[[BaseException], None]:
        """Tratador de erro de uma ação do usuário: registra, mostra e sinaliza False."""

        def handler(exc: BaseException) -> None:
            log.error("%s falhou", what, exc_info=exc)
            self.w._show_error(self.w._describe(exc))
            if signal is not None:
                signal.emit(False)

        return handler


# ------------------------------------------------------------------ linhas de mensagem do Sistema
def attribute_lines(changes: dict[str, int]) -> list[str]:
    return [
        t("sys.attribute_line", name=ATTRIBUTE_DEFS[code].name, sign="+" if pts > 0 else "−", points=abs(pts))
        for code, pts in changes.items()
        if pts
    ]


def activity_lines(r: ActivityResult) -> list[str]:
    if r.duplicate:
        return [t("sys.duplicate")]
    lines = [t("sys.xp_line", xp=r.xp_awarded, rule=r.rule_name)]
    if r.capped:
        lines.append(t("sys.capped_partial", xp=r.xp_awarded, full=r.rule_xp) if r.xp_awarded else t("sys.capped_zero"))
    lines += attribute_lines(r.attribute_gains)
    if r.leveled_up:
        lines.append(t("sys.level_line", before=r.level_before, after=r.level_after))
    if r.discipline_leveled_up:
        lines.append(t("sys.discipline_level_line", discipline=r.discipline_name,
                       before=r.discipline_level_before, after=r.discipline_level_after))
    return lines


def skill_change_lines(changes: tuple[SkillChange, ...] | list[SkillChange]) -> list[str]:
    lines = []
    for ch in changes:
        if ch.after == SkillState.MASTERED:
            lines.append(t("sys.skill_mastered", name=ch.skill_name))
        elif ch.after == SkillState.UNLOCKED and ch.before < SkillState.UNLOCKED:
            lines.append(t("sys.skill_unlocked", name=ch.skill_name))
        elif ch.before == SkillState.LOCKED and ch.after > SkillState.LOCKED:
            lines.append(t("sys.skill_available", name=ch.skill_name))
        elif ch.after < ch.before and ch.before >= SkillState.UNLOCKED:
            lines.append(t("sys.skill_lost", name=ch.skill_name, state=t(f"skill.state.{ch.after.code}")))
    return lines


def headline(activity: ActivityResult | None, changes: tuple[SkillChange, ...] | list[SkillChange], default: str) -> str:
    if any(c.after == SkillState.MASTERED for c in changes):
        return t("sys.title_mastered")
    if any(c.after == SkillState.UNLOCKED and c.before < SkillState.UNLOCKED for c in changes):
        return t("sys.title_unlocked")
    if activity is not None and activity.leveled_up:
        return t("sys.level_up")
    return default
