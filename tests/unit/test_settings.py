import json
from pathlib import Path

import pytest

from hunter_system.bootstrap.settings import Settings, SettingsStore, load_settings, save_settings


def test_missing_file_gives_defaults(tmp_path: Path) -> None:
    settings, warnings = load_settings(tmp_path / "settings.json")
    assert settings == Settings()
    assert warnings == []


def test_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    original = Settings(animations_enabled=False, reduce_effects=True, auto_backup_daily=False, backup_retention=3)
    save_settings(path, original)
    loaded, warnings = load_settings(path)
    assert loaded == original
    assert warnings == []
    assert not path.with_suffix(".tmp").exists()


def test_corrupt_file_is_preserved_and_defaults_used(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{ isto não é json", encoding="utf-8")
    settings, warnings = load_settings(path)
    assert settings == Settings()
    assert len(warnings) == 1
    assert not path.exists()
    quarantined = list(tmp_path.glob("settings.corrupt-*.json"))
    assert len(quarantined) == 1
    assert quarantined[0].read_text(encoding="utf-8") == "{ isto não é json"


def test_invalid_field_falls_back_only_for_that_field(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"animations_enabled": "sim", "reduce_effects": True, "backup_retention": True}),
        encoding="utf-8",
    )
    settings, warnings = load_settings(path)
    assert settings.animations_enabled is True  # padrão
    assert settings.reduce_effects is True  # valor válido preservado
    assert settings.backup_retention == Settings().backup_retention  # bool não é aceito como int
    assert len(warnings) == 2


def test_out_of_range_retention_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"backup_retention": 0}), encoding="utf-8")
    settings, warnings = load_settings(path)
    assert settings.backup_retention == Settings().backup_retention
    assert warnings
    with pytest.raises(ValueError):
        save_settings(path, Settings(backup_retention=500))


def test_unknown_keys_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"format": 1, "algo_novo": 42}), encoding="utf-8")
    settings, warnings = load_settings(path)
    assert settings == Settings()
    assert warnings == []


def test_store_updates_current_only_after_successful_save(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    store.load()
    with pytest.raises(ValueError):
        store.save(Settings(backup_retention=0))
    assert store.current == Settings()
    store.save(Settings(reduce_effects=True))
    assert store.current.reduce_effects is True


def test_tutorial_fields_roundtrip_and_validation(tmp_path) -> None:  # noqa: ANN001
    import json

    from hunter_system.bootstrap.settings import Settings, load_settings, save_settings

    path = tmp_path / "settings.json"
    s = Settings().with_tutorial_seen("skills").with_tutorial_seen("dashboard")
    assert s.tutorials_seen == "dashboard,skills" and s.tutorials_enabled
    save_settings(path, s)
    assert load_settings(path)[0] == s
    path.write_text(json.dumps({"tutorials_seen": "a,<script>", "tutorials_enabled": "sim"}), encoding="utf-8")
    loaded, warnings = load_settings(path)
    assert loaded.tutorials_seen == "" and loaded.tutorials_enabled is True
    assert len(warnings) == 2
