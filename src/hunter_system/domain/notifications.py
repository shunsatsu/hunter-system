"""Notificações do Sistema: tipos, prioridades e como cada uma é apresentada (Fase 5).

Regras puras (sem Qt, sem banco):
- cada tipo tem ícone, prioridade padrão e cor de destaque;
- a apresentação depende da prioridade e do modo escolhido pelo usuário;
- prioridade "important" pode ocupar a área central por alguns segundos; "normal" vira um aviso
  discreto no canto; "low" vai só para o histórico (com contador de não lidas).
"""

from __future__ import annotations

from dataclasses import dataclass

PRIORITIES: tuple[str, ...] = ("low", "normal", "important")
MODES: tuple[str, ...] = ("all", "important", "silent")
ORIGINS: tuple[str, ...] = ("system", "progression", "learning", "practice", "ai")
ACCENTS: tuple[str, ...] = ("accent", "accent_2", "gold", "success", "danger")


@dataclass(frozen=True)
class KindDef:
    icon: str
    priority: str
    accent: str


KINDS: dict[str, KindDef] = {
    "awakening_completed": KindDef("◈", "important", "accent"),
    "level_up": KindDef("▲", "important", "gold"),
    "rank_up": KindDef("♛", "important", "gold"),
    "skill_available": KindDef("◇", "normal", "accent"),
    "skill_unlocked": KindDef("◆", "important", "accent"),
    "skill_mastered": KindDef("✦", "important", "gold"),
    "skill_lost": KindDef("▽", "normal", "danger"),
    "mission_unlocked": KindDef("✉", "normal", "accent_2"),
    "hidden_discovered": KindDef("✧", "important", "accent_2"),
    "mission_completed": KindDef("✔", "normal", "success"),
    "dungeon_cleared": KindDef("⚔", "important", "success"),
    "boss_cleared": KindDef("☠", "important", "gold"),
    "boss_failed": KindDef("✖", "important", "danger"),
    "project_completed": KindDef("⚙", "important", "success"),
    "achievement_unlocked": KindDef("★", "normal", "gold"),
    "trophy_unlocked": KindDef("✪", "normal", "gold"),
    "title_obtained": KindDef("♜", "normal", "accent_2"),
    "item_obtained": KindDef("◎", "low", "accent"),
    "event_available": KindDef("✺", "normal", "accent_2"),
    "event_completed": KindDef("✺", "normal", "success"),
    "reevaluation_available": KindDef("⚑", "important", "gold"),
    "result": KindDef("●", "normal", "accent"),
    "system": KindDef("■", "low", "accent"),
}


def kind_def(kind: str) -> KindDef:
    """Tipo desconhecido vira "system" (nunca derruba a interface)."""
    return KINDS.get(kind, KINDS["system"])


def check_priority(priority: str) -> str:
    if priority not in PRIORITIES:
        raise ValueError(f"Prioridade inválida: {priority}")
    return priority


def presentation(priority: str, mode: str) -> str | None:
    """Onde mostrar: "central", "toast" ou None (só histórico).

    - all: important → central; normal → toast; low → histórico.
    - important: só as importantes aparecem (na área central).
    - silent: nada aparece; tudo fica no histórico.
    """
    check_priority(priority)
    if mode not in MODES:
        raise ValueError(f"Modo de notificação inválido: {mode}")
    if mode == "silent":
        return None
    if priority == "important":
        return "central"
    if mode == "all" and priority == "normal":
        return "toast"
    return None


def central_seconds(lines: int, reduce_effects: bool = False) -> float:
    """Tempo na área central: 5 s + 1,2 s por linha (máx. 14 s)."""
    return min(14.0, 5.0 + 1.2 * max(0, lines))
