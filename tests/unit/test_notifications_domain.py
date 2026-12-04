import json
from pathlib import Path

import pytest

from hunter_system.bootstrap.settings import Settings, load_settings
from hunter_system.domain import notifications as rules
from hunter_system.ui.theme import TOKENS, build_qss, rgba, tokens_for


def test_presentation_by_priority_and_mode() -> None:
    assert rules.presentation("important", "all") == "central"
    assert rules.presentation("normal", "all") == "toast"
    assert rules.presentation("low", "all") is None
    assert rules.presentation("important", "important") == "central"
    assert rules.presentation("normal", "important") is None
    assert rules.presentation("important", "silent") is None
    with pytest.raises(ValueError):
        rules.presentation("urgent", "all")
    with pytest.raises(ValueError):
        rules.presentation("normal", "loud")


def test_every_kind_is_well_formed_and_unknown_falls_back() -> None:
    for kind in rules.KINDS.values():
        assert kind.priority in rules.PRIORITIES and kind.accent in rules.ACCENTS and kind.icon
    assert rules.kind_def("does_not_exist") == rules.KINDS["system"]


def test_central_time_grows_with_lines_but_is_capped() -> None:
    assert rules.central_seconds(0) == 5.0
    assert rules.central_seconds(2) > rules.central_seconds(1)
    assert rules.central_seconds(100) == 14.0


def test_theme_accent_and_font_scale() -> None:
    assert rgba("#22d3ee", 0.1) == "rgba(34, 211, 238, 0.1)"
    assert tokens_for(None) is TOKENS
    assert tokens_for("nope") is TOKENS
    assert tokens_for("#zzzzzz") is TOKENS
    amber = tokens_for("#f59e0b")
    assert amber.accent == "#f59e0b"
    qss = build_qss(Settings(font_scale=120), amber)
    assert "font-size: 17px" in qss and "rgba(245, 158, 11" in qss


def test_new_settings_fields_are_validated_individually(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"notifications_mode": "loud", "toast_seconds": 99, "font_scale": 110}), encoding="utf-8")
    settings, warnings = load_settings(path)
    assert settings.notifications_mode == "all" and settings.toast_seconds == 5
    assert settings.font_scale == 110  # válido, preservado
    assert len(warnings) == 2
    with pytest.raises(ValueError):
        Settings(font_scale=300).validated()
