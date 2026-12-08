from pathlib import Path

import pytest

from hunter_system.bootstrap.paths import APP_DIR_NAME, ENV_HOME, AppPaths, resolve_paths


def test_default_location_is_localappdata(tmp_path: Path) -> None:
    paths = resolve_paths({"LOCALAPPDATA": str(tmp_path)}, platform="win32")
    assert paths.root == tmp_path / APP_DIR_NAME
    assert paths.db == tmp_path / APP_DIR_NAME / "data" / "system.db"


def test_env_override_wins(tmp_path: Path) -> None:
    paths = resolve_paths({ENV_HOME: str(tmp_path / "x"), "LOCALAPPDATA": "C:/nao-usar"})
    assert paths.root == (tmp_path / "x").resolve()


def test_missing_localappdata_is_an_error() -> None:
    with pytest.raises(RuntimeError):
        resolve_paths({}, platform="win32")


def test_linux_uses_xdg_data_home(tmp_path: Path) -> None:
    paths = resolve_paths({"HOME": "/home/x", "XDG_DATA_HOME": str(tmp_path)}, platform="linux")
    assert paths.root == tmp_path / APP_DIR_NAME


def test_linux_default_is_local_share() -> None:
    paths = resolve_paths({"HOME": "/home/x", "XDG_DATA_HOME": "relativo"}, platform="linux")
    assert paths.root == Path("/home/x") / ".local" / "share" / APP_DIR_NAME


def test_macos_uses_application_support() -> None:
    paths = resolve_paths({"HOME": "/Users/x"}, platform="darwin")
    assert paths.root == Path("/Users/x") / "Library" / "Application Support" / APP_DIR_NAME


def test_missing_home_is_an_error() -> None:
    with pytest.raises(RuntimeError):
        resolve_paths({}, platform="linux")


def test_ensure_creates_every_folder(tmp_path: Path) -> None:
    paths = AppPaths(tmp_path / "root")
    paths.ensure()
    for folder in (paths.data, paths.backups, paths.exports, paths.attachments, paths.logs, paths.cache, paths.settings_dir):
        assert folder.is_dir()


def test_tests_never_point_at_real_data() -> None:
    import os

    root = resolve_paths().root
    assert root == Path(os.environ[ENV_HOME]).resolve()
    env = {k: v for k, v in os.environ.items() if k != ENV_HOME}
    real = resolve_paths(env).root
    assert root != real and real not in root.parents
