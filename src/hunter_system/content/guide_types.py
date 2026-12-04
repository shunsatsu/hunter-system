"""Tipos compartilhados dos guias de estudo por disciplina."""

from __future__ import annotations

from dataclasses import dataclass

from hunter_system.content.study_sources import Source

PT, EN = "pt-BR", "en"
MS = "Microsoft Learn"


@dataclass(frozen=True)
class Guide:
    summary: str
    topics: tuple[str, ...]  # ordem sugerida de estudo
    first_step: str  # exercício prático para começar
    sources: tuple[Source, ...]
    courses: tuple[str, ...] = ()  # chaves do CATALOG (study_sources.py)


def S(title: str, url: str, provider: str, language: str = PT) -> Source:  # noqa: N802
    return Source(title, url, provider, language)
