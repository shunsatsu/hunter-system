"""Troféus por disciplina (v0.7.0): cada um ligado a um domínio concreto da disciplina.

Os troféus são gerados a partir do conteúdo que já vem com o app — nada aqui é inventado à parte:
- um por **tópico** do guia de estudo (5 a 8 por disciplina): acumule TOPIC_MINUTES minutos em
  atividades marcadas com esse tópico;
- um por **laboratório** aprovado (1 a 5 por disciplina);
- um por **habilidade dominada**, nas disciplinas que têm árvore de habilidades;
- os **marcos** de nível da disciplina (5, 10 e 20) e o **Mestre** (todos os outros troféus da disciplina).

Troféu não dá XP. O código de cada troféu é estável: muda só se o conteúdo de origem mudar de nome.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache

from hunter_system.content import catalog
from hunter_system.content.discipline_guides import GUIDES
from hunter_system.content.labs import LABS
from hunter_system.content.skills_seed import SEED

TOPIC_MINUTES = 60
LEVELS: tuple[tuple[int, str], ...] = ((5, "prata"), (10, "ouro"), (20, "platina"))
TIERS: tuple[str, ...] = ("bronze", "prata", "ouro", "platina")
KINDS: tuple[str, ...] = ("topic", "lab", "skill", "level", "master")

# Apresentação da escultura (ui/trophy_art.py). Os tipos sem número não se repetem dentro da disciplina
# enquanto houver apresentações livres; os marcos têm apresentação fixa (com o número).
FREE_STYLES: tuple[str, ...] = (
    "degrau", "chama", "degraus", "setas", "portal", "pergaminho", "placas", "orbitas",
    "redoma", "trio", "cristal", "estandarte", "anel",
)
LEVEL_STYLES = {5: "coluna", 10: "raios", 20: "asas"}


@dataclass(frozen=True)
class Trophy:
    code: str  # "disciplina:tipo:alvo"
    discipline: str  # código da disciplina (catalog.slugify)
    discipline_name: str
    area: str
    kind: str  # topic | lab | skill | level | master
    target: str  # chave do tópico / laboratório / habilidade, ou o nível
    name: str
    goal: str  # o que fazer para obter (texto mostrado na tela)
    tier: str
    style: str
    order: int


def topic_key(topic: str) -> str:
    return catalog.slugify(short_topic(topic))[:80]


def short_topic(topic: str) -> str:
    """'Processos e serviços (ps, kill, systemctl)' → 'Processos e serviços'."""
    text = re.sub(r"\s*\([^)]*\)", "", topic).strip(" .;:")
    return text or topic.strip()


def _disciplines() -> list[tuple[str, str, str]]:
    return [(catalog.slugify(name), name, area) for area, _area_name, names in catalog.AREAS for name in names]


@cache
def all_trophies() -> tuple[Trophy, ...]:
    out: list[Trophy] = []
    for code, name, area in _disciplines():
        items: list[tuple[str, str, str, str, str]] = []  # kind, target, name, goal, tier
        guide = GUIDES.get(code)
        seen: set[str] = set()
        for topic in guide.topics if guide else ():
            key = topic_key(topic)
            if not key or key in seen:
                continue
            seen.add(key)
            items.append(("topic", key, f"Domínio: {short_topic(topic)}",
                          f"Acumule {TOPIC_MINUTES} min de atividades marcadas com o tópico “{short_topic(topic)}”.", "bronze"))
        for lab in (lab for lab in LABS if lab.discipline == code):
            items.append(("lab", lab.key, f"Laboratório: {lab.title}", f"Seja aprovado no laboratório “{lab.title}”.", "prata"))
        for skill in SEED.get(code, ()):
            items.append(("skill", skill.key, f"Habilidade dominada: {skill.name}",
                          f"Domine a habilidade “{skill.name}” (questionário aprovado + laboratório ou projeto).", "ouro"))
        styles = iter(FREE_STYLES * 3)
        for pos, (kind, target, tname, goal, tier) in enumerate(items):
            out.append(Trophy(f"{code}:{kind}:{target}", code, name, area, kind, target, tname, goal, tier,
                              next(styles), pos))
        base = len(items)
        for k, (level, tier) in enumerate(LEVELS):
            out.append(Trophy(f"{code}:level:{level}", code, name, area, "level", str(level), f"Nível {level} em {name}",
                              f"Alcance o nível {level} na disciplina {name}.", tier, LEVEL_STYLES[level], base + k))
        out.append(Trophy(f"{code}:master", code, name, area, "master", "", f"Mestre em {name}",
                          f"Obtenha todos os outros troféus de {name}.", "platina", "mestre", base + len(LEVELS)))
    return tuple(out)


@cache
def by_code() -> dict[str, Trophy]:
    return {t.code: t for t in all_trophies()}


def for_discipline(code: str) -> tuple[Trophy, ...]:
    return tuple(t for t in all_trophies() if t.discipline == code)


def topics_for(discipline_code: str) -> tuple[tuple[str, str], ...]:
    """(chave, nome curto) dos tópicos que podem ser marcados numa atividade dessa disciplina."""
    guide = GUIDES.get(discipline_code)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for topic in guide.topics if guide else ():
        key = topic_key(topic)
        if key and key not in seen:
            seen.add(key)
            out.append((key, short_topic(topic)))
    return tuple(out)
