# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: pacote "onedir" sem console (ADR-0009).
# Uso (pela raiz do projeto): .\packaging\build.ps1   — ou —
#   .\.venv\Scripts\pyinstaller.exe packaging\SYSTEM.spec --noconfirm --distpath dist --workpath build\pyinstaller
#
# Resultado: dist\SYSTEM\SYSTEM.exe (+ pasta _internal). Os dados do usuário NÃO vão no pacote:
# ficam em %LOCALAPPDATA%\HunterSystem e nunca são tocados pela instalação/atualização.

import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821 — SPECPATH é definido pelo PyInstaller
SRC = ROOT / "src"
PACKAGING = ROOT / "packaging"

version = re.search(r'__version__ = "([^"]+)"', (SRC / "hunter_system" / "__init__.py").read_text(encoding="utf-8")).group(1)
numbers = tuple(int(x) for x in re.findall(r"\d+", version)[:3]) + (0,)

version_file = Path(workpath) / "version_info.txt"  # noqa: F821 — workpath é definido pelo PyInstaller
version_file.parent.mkdir(parents=True, exist_ok=True)
version_file.write_text(f"""
VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041604b0', [
      StringStruct('CompanyName', 'SYSTEM'),
      StringStruct('FileDescription', 'SYSTEM - Hunter Development Platform'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', 'SYSTEM'),
      StringStruct('OriginalFilename', 'SYSTEM.exe'),
      StringStruct('ProductName', 'SYSTEM - Hunter Development Platform'),
      StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [0x0416, 1200])])
  ]
)
""", encoding="utf-8")

a = Analysis(
    [str(PACKAGING / "launcher.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[(str(SRC / "hunter_system" / "ui" / "assets"), "hunter_system/ui/assets"),
           (str(SRC / "hunter_system" / "ui" / "sounds"), "hunter_system/ui/sounds")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Nada de ferramentas de desenvolvimento no pacote.
    excludes=["pytest", "pytestqt", "_pytest", "tkinter", "unittest", "pydoc_data"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SYSTEM",
    # Windows usa .ico, macOS usa .icns; no Linux o PyInstaller ignora (o .png vai em assets).
    icon=str(PACKAGING / ("system.icns" if sys.platform == "darwin" else "system.ico")),
    version=str(version_file),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX aumenta falsos positivos de antivírus
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, upx_exclude=[], name="SYSTEM")
