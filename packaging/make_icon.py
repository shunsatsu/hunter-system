"""Gera packaging/system.ico (desenho original: losango ciano com colchetes, tema do app).

Uso: .\\.venv\\Scripts\\python.exe packaging\\make_icon.py
O .ico guarda PNGs em 16, 24, 32, 48, 64, 128 e 256 px (formato aceito pelo Windows Vista+),
montado com `struct` — sem dependência nova.
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen, QPolygonF  # noqa: E402

SIZES = (16, 24, 32, 48, 64, 128, 256)
BG, ACCENT, ACCENT_2 = "#05070d", "#22d3ee", "#a78bfa"


def render(size: int) -> bytes:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 256
    p.setPen(QPen(QColor(ACCENT), max(1.0, 6 * s)))
    p.setBrush(QColor(BG))
    p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 44 * s, 44 * s)
    # Losango central (um "cristal" de nível).
    c = 128 * s
    diamond = QPolygonF([QPointF(c, 52 * s), QPointF(204 * s, c), QPointF(c, 204 * s), QPointF(52 * s, c)])
    p.setPen(QPen(QColor(ACCENT_2), max(1.0, 8 * s)))
    p.setBrush(QColor(34, 211, 238, 60))
    p.drawPolygon(diamond)
    if size >= 32:
        # Colchetes, como a marca "[ SISTEMA ]".
        pen = QPen(QColor(ACCENT), max(1.5, 10 * s))
        pen.setCapStyle(Qt.PenCapStyle.SquareCap)
        p.setPen(pen)
        for x, d in ((40 * s, 1), (216 * s, -1)):
            p.drawLine(QPointF(x, 70 * s), QPointF(x, 186 * s))
            p.drawLine(QPointF(x, 70 * s), QPointF(x + d * 22 * s, 70 * s))
            p.drawLine(QPointF(x, 186 * s), QPointF(x + d * 22 * s, 186 * s))
    p.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data.data())


def build_ico(images: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, png in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        blobs += png
        offset += len(png)
    return header + entries + blobs


def main() -> int:
    app = QGuiApplication(sys.argv[:1])  # noqa: F841 — necessário para QPainter/QImage
    out = Path(__file__).resolve().parent / "system.ico"
    out.write_bytes(build_ico([(n, render(n)) for n in SIZES]))
    # Cópia usada como ícone da janela (vai junto no pacote, em ui/assets).
    (out.parent.parent / "src" / "hunter_system" / "ui" / "assets" / "system.ico").write_bytes(out.read_bytes())
    print(f"{out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
