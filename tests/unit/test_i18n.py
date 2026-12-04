"""Toda chave de texto usada no código precisa existir no catálogo pt-BR."""

from __future__ import annotations

import re
from pathlib import Path

from hunter_system.domain import missions as rules
from hunter_system.i18n.pt_BR import MESSAGES

SRC = Path(__file__).resolve().parents[2] / "src" / "hunter_system"
LITERAL = re.compile(r"""\bt\(\s*["']([a-z0-9_.]*[a-z0-9_])["']\s*[,)]""")


def test_literal_keys_exist() -> None:
    missing: set[str] = set()
    for path in SRC.rglob("*.py"):
        if path.parent.name == "i18n":
            continue  # docstrings com exemplos
        for key in LITERAL.findall(path.read_text(encoding="utf-8")):
            if key not in MESSAGES:
                missing.add(f"{path.name}: {key}")
    assert not missing, sorted(missing)


def test_dynamic_practice_keys_exist() -> None:
    keys = [f"mission.kind.{k}" for k in rules.KINDS]
    keys += [f"mission.state.{s}" for s in (*rules.STATES, "locked")]
    keys += [f"project.state.{s}" for s in rules.PROJECT_STATES]
    keys += [f"course.kind.{k}" for k in rules.COURSE_KINDS]
    keys += [f"course.state.{s}" for s in rules.COURSE_STATES]
    keys += [f"item.rarity.{r}" for r in rules.RARITIES]
    keys += [f"item.category.{c}" for c in ("badge", "frame", "theme", "emblem")]
    keys += [f"slot.{s}" for s in rules.SLOTS]
    keys += [f"event.state.{s}" for s in ("active", "completed", "expired")]
    keys += [f"rubric.{d}" for d in rules.RUBRIC_DIMENSIONS] + [f"rubric.{d}.hint" for d in rules.RUBRIC_DIMENSIONS]
    keys += [f"settings.frequency.{f}" for f in ("weekly", "biweekly", "off")]
    for group in ("missions", "dungeons"):
        keys += [f"{group}.title", f"{group}.subtitle"]
    keys += [f"nav.{k}" for k in ("missions", "dungeons", "events", "projects", "courses", "collection")]
    missing = [k for k in keys if k not in MESSAGES]
    assert not missing, missing
