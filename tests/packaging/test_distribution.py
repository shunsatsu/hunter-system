"""Fase 8: autoteste, scripts de instalação/atualização/desinstalação e arquivos de empacotamento.

Os scripts rodam com um "programa" falso em pastas temporárias, sem atalhos e com
HUNTER_SYSTEM_HOME apontando para uma pasta de dados de teste. O build real do PyInstaller é
lento e fica fora da suíte padrão (veja docs/distribution.md).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from hunter_system import __version__
from hunter_system.selftest import run_self_test

ROOT = Path(__file__).resolve().parents[2]
PACKAGING = ROOT / "packaging"
windows_only = pytest.mark.skipif(sys.platform != "win32" or shutil.which("powershell") is None,
                                  reason="scripts de instalação são para Windows")


# ------------------------------------------------------------------ autoteste
def test_self_test_passes_and_never_touches_the_data_folder(tmp_path: Path, _isolate_home: Path) -> None:
    report = tmp_path / "rel" / "selftest.json"
    assert run_self_test(report) == 0
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["ok"] and data["temp_removed"] and data["version"] == __version__
    assert data["steps"]["database"]["schema_version"] == data["steps"]["database"]["latest"]
    assert set(data["steps"]["integrity"].values()) == {"ok"}
    assert data["steps"]["window"]["pages"] >= 21
    assert data["steps"]["lab_runner"]["stdout"] == "42"
    assert not _isolate_home.exists()  # nem a pasta de dados (de teste) foi criada


# ------------------------------------------------------------------ scripts
def _ps(script: str | Path, *args: str, env_home: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "HUNTER_SYSTEM_HOME": str(env_home)}
    path = script if isinstance(script, Path) else PACKAGING / script
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path), *args],
        capture_output=True, text=True, encoding="oem", errors="replace", env=env, timeout=120, check=False)


def _flat(text: str) -> str:
    """Mensagens do PowerShell vêm quebradas na largura do console: compara sem espaços."""
    return "".join(text.split())


@pytest.fixture
def layout(tmp_path: Path) -> dict[str, Path]:
    source = tmp_path / "pacote" / "SYSTEM"
    (source / "_internal").mkdir(parents=True)
    (source / "SYSTEM.exe").write_text("versao 1", encoding="utf-8")
    (source / "_internal" / "lib.dat").write_text("x", encoding="utf-8")
    data = tmp_path / "dados"
    data.mkdir()
    (data / "system.db").write_text("banco do usuario", encoding="utf-8")
    return {"source": source, "data": data, "install": tmp_path / "Programs" / "SYSTEM"}


@windows_only
def test_install_update_uninstall_keep_user_data(layout: dict[str, Path]) -> None:
    src, data, inst = layout["source"], layout["data"], layout["install"]
    args = ("-Source", str(src), "-InstallDir", str(inst), "-NoShortcuts", "-SkipSelfTest")
    r = _ps("install.ps1", *args, env_home=data)
    assert r.returncode == 0, r.stderr
    assert (inst / "SYSTEM.exe").read_text(encoding="utf-8") == "versao 1"
    marker = json.loads((inst / "install.json").read_text(encoding="utf-8-sig"))
    assert marker["app"] == "SYSTEM" and Path(marker["data_dir"]) == data

    (src / "SYSTEM.exe").write_text("versao 2", encoding="utf-8")
    (inst / "arquivo-antigo.tmp").write_text("sobra", encoding="utf-8")
    r = _ps("install.ps1", *args, env_home=data)
    assert r.returncode == 0, r.stderr
    assert "atualizado" in r.stdout
    assert (inst / "SYSTEM.exe").read_text(encoding="utf-8") == "versao 2"
    assert not (inst / "arquivo-antigo.tmp").exists()  # a pasta do programa é trocada inteira
    assert sorted(p.name for p in inst.parent.iterdir()) == ["SYSTEM"]  # sem .new/.old
    assert (data / "system.db").read_text(encoding="utf-8") == "banco do usuario"

    r = _ps("uninstall.ps1", "-InstallDir", str(inst), "-NoShortcuts", env_home=data)
    assert r.returncode == 0, r.stderr
    assert not inst.exists()
    assert (data / "system.db").read_text(encoding="utf-8") == "banco do usuario"
    assert "continuam" in r.stdout


@windows_only
def test_release_layout_installs_without_source_argument(layout: dict[str, Path]) -> None:
    """Como no zip: install.ps1 ao lado da pasta SYSTEM, rodado sem -Source (regressão do PowerShell 5.1)."""
    for script in ("install.ps1", "uninstall.ps1"):
        shutil.copy(PACKAGING / script, layout["source"].parent / script)
    r = _ps(layout["source"].parent / "install.ps1", "-InstallDir", str(layout["install"]), "-NoShortcuts",
            "-SkipSelfTest", env_home=layout["data"])
    assert r.returncode == 0, r.stderr
    assert (layout["install"] / "SYSTEM.exe").exists()


@windows_only
def test_install_refuses_dangerous_targets(layout: dict[str, Path], tmp_path: Path) -> None:
    src, data = layout["source"], layout["data"]
    inside = data / "programa"
    r = _ps("install.ps1", "-Source", str(src), "-InstallDir", str(inside), "-NoShortcuts", "-SkipSelfTest",
            env_home=data)
    assert r.returncode != 0 and "Recusado" in r.stderr and "pastadedados" in _flat(r.stderr)
    assert not inside.exists()

    foreign = tmp_path / "OutroApp"
    foreign.mkdir()
    (foreign / "importante.txt").write_text("não é do SYSTEM", encoding="utf-8")
    r = _ps("install.ps1", "-Source", str(src), "-InstallDir", str(foreign), "-NoShortcuts", "-SkipSelfTest",
            env_home=data)
    assert r.returncode != 0 and "SYSTEM(seminstall.json)" in _flat(r.stderr)
    assert (foreign / "importante.txt").exists() and not (tmp_path / "OutroApp.new").exists()

    missing = _ps("install.ps1", "-Source", str(tmp_path / "vazio"), "-InstallDir", str(tmp_path / "x"),
                  "-NoShortcuts", "-SkipSelfTest", env_home=data)
    assert missing.returncode != 0 and "SYSTEM.exe" in _flat(missing.stderr)


@windows_only
def test_uninstall_refuses_folders_it_did_not_install(tmp_path: Path) -> None:
    foreign = tmp_path / "Pasta"
    foreign.mkdir()
    (foreign / "SYSTEM.exe").write_text("x", encoding="utf-8")
    r = _ps("uninstall.ps1", "-InstallDir", str(foreign), "-NoShortcuts", env_home=tmp_path / "dados")
    assert r.returncode != 0 and "Recusado" in r.stderr and foreign.exists()


# ------------------------------------------------------------------ arquivos de empacotamento
def test_packaging_files_follow_the_rules() -> None:
    spec = (PACKAGING / "SYSTEM.spec").read_text(encoding="utf-8")
    assert "console=False" in spec and "exclude_binaries=True" in spec  # onedir, sem console
    assert '"pytest"' in spec and "upx=False" in spec
    iss = (PACKAGING / "installer.iss").read_text(encoding="utf-8")
    assert "PrivilegesRequired=lowest" in iss
    assert "[UninstallDelete]" not in iss and "DelTree" not in iss  # nunca apaga dados
    assert "function PrepareToInstall" in iss  # recusa a pasta de dados também em /VERYSILENT /DIR=
    assert re.search(r"DefaultDirName=\{localappdata\}\\Programs\\SYSTEM", iss)
    for script in ("install.ps1", "uninstall.ps1", "build.ps1"):
        raw = (PACKAGING / script).read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), f"{script} precisa de BOM UTF-8 (Windows PowerShell 5.1)"
    ico = (PACKAGING / "system.ico").read_bytes()
    assert ico[:4] == b"\x00\x00\x01\x00" and ico == (ROOT / "src/hunter_system/ui/assets/system.ico").read_bytes()
    png = (PACKAGING / "system.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and png == (ROOT / "src/hunter_system/ui/assets/system.png").read_bytes()
    assert (PACKAGING / "system.icns").read_bytes()[:4] == b"icns"


def test_linux_scripts_follow_the_rules() -> None:
    linux = PACKAGING / "linux"
    for name in ("build_linux.sh", "install.sh", "uninstall.sh"):
        raw = (linux / name).read_bytes()
        assert raw.startswith(b"#!/usr/bin/env bash\n"), name
        assert b"\r\n" not in raw, f"{name} precisa de quebras de linha LF"
        assert b"set -euo pipefail" in raw, name
    install = (linux / "install.sh").read_text(encoding="utf-8")
    uninstall = (linux / "uninstall.sh").read_text(encoding="utf-8")
    for script in (install, uninstall):
        assert "HunterSystem" in script and "HUNTER_SYSTEM_HOME" in script
        assert 'rm -rf "$DATA_DIR' not in script  # nunca apaga dados
    assert "--self-test" in install and "Recusado" in install
    assert "StartupWMClass=hunter-system" in install  # casa com app.setDesktopFileName


def test_icons_match_the_official_logo(qapp) -> None:  # noqa: ANN001 — fixture do pytest-qt
    """Os ícones salvos são exatamente o desenho de packaging/logo.py (ninguém esqueceu de regerar)."""
    import struct
    import sys

    from PySide6.QtGui import QImage

    sys.path.insert(0, str(PACKAGING))
    try:
        import make_icon
    finally:
        sys.path.remove(str(PACKAGING))
    ico = (PACKAGING / "system.ico").read_bytes()
    count = struct.unpack("<H", ico[4:6])[0]
    sizes = [ico[6 + 16 * i] or 256 for i in range(count)]
    assert sizes == list(make_icon.ICO_SIZES)
    size, length, offset = struct.unpack("<B7xII", ico[6 + 16 * (count - 1): 6 + 16 * count])
    stored = QImage.fromData(ico[offset: offset + length]).convertToFormat(QImage.Format.Format_ARGB32)
    assert stored == make_icon.logo.render(256)
