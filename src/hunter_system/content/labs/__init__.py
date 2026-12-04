"""Laboratórios de todas as disciplinas do catálogo inicial."""

from __future__ import annotations

from hunter_system.content.labs.labs_dev import LABS_DEV
from hunter_system.content.labs.labs_infra import LABS_INFRA
from hunter_system.content.labs.labs_other import LABS_OTHER
from hunter_system.content.labs.model import AnswerItem, Lab, PyCase

LABS: tuple[Lab, ...] = LABS_DEV + LABS_INFRA + LABS_OTHER
_BY_KEY = {lab.key: lab for lab in LABS}

__all__ = ["LABS", "AnswerItem", "Lab", "PyCase", "lab_by_key", "labs_for"]


def lab_by_key(key: str) -> Lab | None:
    return _BY_KEY.get(key)


def labs_for(discipline_code: str) -> tuple[Lab, ...]:
    return tuple(lab for lab in LABS if lab.discipline == discipline_code)
