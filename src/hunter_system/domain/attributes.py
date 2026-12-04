"""Atributos do personagem (ADR-0004, decisão P4).

São indicadores de jogo, não medidas reais de inteligência ou capacidade.
Valor exibido = 10 + ⌊√pontos⌋ — cada ponto vale menos com o tempo.
Inteligência não recebe pontos: é a média de Conhecimento e Raciocínio lógico.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

BASE_VALUE = 10
DISCLAIMER = "Indicador de jogo, não medida real."


@dataclass(frozen=True)
class AttributeDef:
    code: str
    name: str
    description: str
    derived: bool = False


ATTRIBUTES: tuple[AttributeDef, ...] = (
    AttributeDef("intelligence", "Inteligência", "Média de Conhecimento e Raciocínio lógico.", derived=True),
    AttributeDef("knowledge", "Conhecimento", "Estudo de conteúdos e avaliações teóricas."),
    AttributeDef("logic", "Raciocínio lógico", "Avaliações e desafios que exigem raciocínio."),
    AttributeDef("problem_solving", "Resolução de problemas", "Aplicar conhecimento em situações práticas."),
    AttributeDef("self_discipline", "Disciplina", "Constância de estudo. Faltar dias nunca tira pontos."),
    AttributeDef("adaptability", "Adaptabilidade", "Aprender disciplinas e tecnologias diferentes."),
    AttributeDef("technical", "Capacidade técnica", "Prática, laboratórios e construção de projetos."),
)

BY_CODE: dict[str, AttributeDef] = {a.code: a for a in ATTRIBUTES}
POINT_ATTRIBUTES: frozenset[str] = frozenset(a.code for a in ATTRIBUTES if not a.derived)


def display_value(points: int) -> int:
    return BASE_VALUE + math.isqrt(max(0, points))


def attribute_values(points: Mapping[str, int]) -> dict[str, int]:
    values = {code: display_value(points.get(code, 0)) for code in POINT_ATTRIBUTES}
    values["intelligence"] = (values["knowledge"] + values["logic"]) // 2
    return values


def validate_attribute_map(mapping: Mapping[str, int]) -> None:
    unknown = set(mapping) - POINT_ATTRIBUTES
    if unknown:
        raise ValueError(f"Atributos desconhecidos na regra: {sorted(unknown)}")
    if len(mapping) > 2:
        raise ValueError("Cada regra alimenta no máximo 2 atributos.")
    if any(type(v) is not int or v <= 0 for v in mapping.values()):
        raise ValueError("Pontos de atributo devem ser inteiros positivos.")
