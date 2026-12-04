from pathlib import Path

import pytest

from hunter_system.bootstrap.paths import APP_DIR_NAME, ENV_HOME, AppPaths, resolve_paths


def test_default_location_is_localappdata(tmp_path: Path) -> None:
    paths = resolve_paths({"LOCALAPPDATA": str(tmp_path)})
    assert paths.root == tmp_path / APP_DIR_NAME
    assert paths.db == tmp_path / APP_DIR_NAME / "data" / "system.db"


def test_env_override_wins(tmp_path: Path) -> None:
    paths = resolve_paths({ENV_HOME: str(tmp_path / "x"), "LOCALAPPDATA": "C:/nao-usar"})
    assert paths.root == (tmp_path / "x").resolve()


def test_missing_localappdata_is_an_error() -> None:
    with pytest.raises(RuntimeError):
        resolve_paths({})


def test_ensure_creates_every_folder(tmp_path: Path) -> None:
    paths = AppPaths(tmp_path / "root")
    paths.ensure()
    for folder in (paths.data, paths.backups, paths.exports, paths.attachments, paths.logs, paths.cache, paths.settings_dir):
        assert folder.is_dir()


def test_tests_never_point_at_real_data() -> None:
    import os

    root = resolve_paths().root
    assert root == Path(os.environ[ENV_HOME]).resolve()
    real = Path(os.environ["LOCALAPPDATA"]) / APP_DIR_NAME
    assert root != real and real not in root.parents
