"""Gera todos os ícones do SYSTEM a partir de um único desenho (packaging/logo.py).

Uso (na pasta do projeto):
    .\\.venv\\Scripts\\python.exe packaging\\make_icon.py

Gera:
- packaging/system.ico  — instalador (Inno Setup) e .exe do Windows (16 a 256 px);
- packaging/system.icns — app do macOS (128 a 1024 px);
- packaging/system.png  — ícone do Linux (512 px);
- src/hunter_system/ui/assets/system.ico e system.png — ícone da janela e da barra de
  tarefas, iguais aos de cima (vão junto no pacote).

Os arquivos .ico/.icns guardam PNGs (formatos aceitos pelo Windows Vista+ e macOS 10.7+),
montados com `struct` — sem dependência nova.
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

import logo  # noqa: E402

PACKAGING = Path(__file__).resolve().parent
ASSETS = PACKAGING.parent / "src" / "hunter_system" / "ui" / "assets"
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
ICNS_TYPES = ((b"ic07", 128), (b"ic08", 256), (b"ic09", 512), (b"ic10", 1024))
PNG_SIZE = 512


def png(size: int) -> bytes:
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    logo.render(size).save(buf, "PNG")
    return bytes(data.data())


def build_ico(images: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    return header + entries + blobs


def build_icns(images: list[tuple[bytes, bytes]]) -> bytes:
    body = b"".join(kind + struct.pack(">I", 8 + len(data)) + data for kind, data in images)
    return b"icns" + struct.pack(">I", 8 + len(body)) + body


def main() -> int:
    app = QGuiApplication(sys.argv[:1])  # noqa: F841 — necessário para QPainter/QImage
    ico = build_ico([(n, png(n)) for n in ICO_SIZES])
    icns = build_icns([(kind, png(n)) for kind, n in ICNS_TYPES])
    big = png(PNG_SIZE)
    outputs = {
        PACKAGING / "system.ico": ico,
        PACKAGING / "system.icns": icns,
        PACKAGING / "system.png": big,
        ASSETS / "system.ico": ico,
        ASSETS / "system.png": big,
    }
    for path, data in outputs.items():
        path.write_bytes(data)
        print(f"{path} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
