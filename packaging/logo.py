"""Desenho oficial do logo do SYSTEM (opção "J4", aprovada na v0.7.1).

Anel completo de luz, anel de placas com luz vazando pelas emendas, rachaduras de energia
e o losango brilhante no centro — nas cores do app (acento #4cc3ff sobre o azul-marinho
das janelas). Desenho original; as opções descartadas ficam em design/v0.8.0/logos.

`render(size)` devolve um QImage quadrado com fundo transparente. Abaixo de 32 px as
rachaduras e as emendas somem: nesses tamanhos viram ruído, e o ícone fica mais nítido
na barra de tarefas. Aleatoriedade com semente fixa: sempre o mesmo desenho.
"""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

ACCENT = QColor("#4cc3ff")
CORE = QColor("#e6f8ff")
PANEL = QColor("#0a1e3e")
PANEL2 = QColor("#020409")
PLATE_HI = QColor("#16263f")
PLATE_LO = QColor("#070d18")
DETAIL_MIN_SIZE = 32  # abaixo disso, sem rachaduras nem emendas


def _c(color: QColor, alpha: float) -> QColor:
    out = QColor(color)
    out.setAlphaF(alpha)
    return out


def _poly(points, s: float, closed: bool = False) -> QPainterPath:  # noqa: ANN001
    path = QPainterPath(QPointF(points[0][0] * s, points[0][1] * s))
    for x, y in points[1:]:
        path.lineTo(x * s, y * s)
    if closed:
        path.closeSubpath()
    return path


def _disc(r: float, s: float) -> QPainterPath:
    path = QPainterPath()
    path.addEllipse(QPointF(128 * s, 128 * s), r * s, r * s)
    return path


def _glow(p: QPainter, path: QPainterPath, width: float, core: bool = True,
          cap: Qt.PenCapStyle = Qt.PenCapStyle.SquareCap) -> None:
    """Linha com brilho: camadas largas e transparentes por baixo, miolo claro por cima."""
    p.setBrush(Qt.BrushStyle.NoBrush)
    layers = [(4.2, 0.06), (3.0, 0.10), (2.0, 0.18), (1.4, 0.35), (1.0, 1.0)]
    for k, a in layers:
        pen = QPen(_c(ACCENT, a), width * k)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        pen.setCapStyle(cap)
        p.setPen(pen)
        p.drawPath(path)
    if core:
        pen = QPen(_c(CORE, 0.9), max(1.0, width * 0.35))
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        pen.setCapStyle(cap)
        p.setPen(pen)
        p.drawPath(path)


def _tile(p: QPainter, s: float) -> None:
    """Disco de fundo com o degradê das janelas do app e borda de acento."""
    path = QPainterPath()
    path.addEllipse(QRectF(6 * s, 6 * s, 244 * s, 244 * s))
    g = QLinearGradient(0, 0, 0, 256 * s)
    g.setColorAt(0, PANEL)
    g.setColorAt(1, PANEL2)
    p.fillPath(path, QBrush(g))
    rg = QRadialGradient(QPointF(128 * s, 120 * s), 120 * s)
    rg.setColorAt(0, _c(ACCENT, 0.16))
    rg.setColorAt(1, _c(ACCENT, 0.0))
    p.fillPath(path, QBrush(rg))
    p.setPen(QPen(_c(ACCENT, 0.55), max(1.0, 4 * s)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    inner = QPainterPath()
    inner.addEllipse(QRectF(8 * s, 8 * s, 240 * s, 240 * s))
    p.setClipPath(inner)


def _cracks(p: QPainter, s: float) -> None:
    """Rachaduras de energia ramificadas, do anel de placas até a borda."""
    rnd = random.Random(21)
    r0, r1, n, jitter = 74.0, 118.0, 10, 9.0

    def branch(x: float, y: float, a: float, length: float, w: float, depth: int) -> None:
        pts = [(x, y)]
        travelled = 0.0
        while travelled < length:
            step = rnd.uniform(8, 15)
            a += math.radians(rnd.uniform(-jitter, jitter) * 2)
            x, y = x + step * math.cos(a), y + step * math.sin(a)
            pts.append((x, y))
            travelled += step
            if depth > 0 and rnd.random() < 0.35:
                b = a + math.radians(rnd.choice((-1, 1)) * rnd.uniform(25, 50))
                branch(x, y, b, length * rnd.uniform(0.25, 0.45), w * 0.6, depth - 1)
        _glow(p, _poly(pts, s), w * s, core=w > 1.2, cap=Qt.PenCapStyle.RoundCap)

    for i in range(n):
        a = math.radians(i * 360 / n + rnd.uniform(-14, 14))
        branch(128 + r0 * math.cos(a), 128 + r0 * math.sin(a), a, r1 - r0, 1.8, 2)


def _outer_ring(p: QPainter, s: float, r: float = 96, w: float = 6) -> None:
    rect = QRectF((128 - r) * s, (128 - r) * s, 2 * r * s, 2 * r * s)
    track = QPainterPath()
    track.addEllipse(rect)
    p.setPen(QPen(_c(ACCENT, 0.16), w * 1.15 * s))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(track)
    arc = QPainterPath()
    arc.arcMoveTo(rect, 90)
    arc.arcTo(rect, 90, -360)
    _glow(p, arc, w * s)


def _plate_ring(p: QPainter, s: float, seams: bool, r_out: float = 72, r_in: float = 56, blocks: int = 16) -> None:
    """Anel de placas escuras com luz vazando pelas emendas."""
    ring = _disc(r_out, s).subtracted(_disc(r_in, s))
    rg = QRadialGradient(QPointF(120 * s, 112 * s), r_out * s)
    rg.setColorAt(0, PLATE_HI)
    rg.setColorAt(1, PLATE_LO)
    p.fillPath(ring, QBrush(rg))
    if seams:
        p.save()
        p.setClipPath(ring)
        for i in range(blocks):
            a = math.radians(i * 360 / blocks)
            p1 = QPointF((128 + r_in * math.cos(a)) * s, (128 + r_in * math.sin(a)) * s)
            p2 = QPointF((128 + r_out * math.cos(a)) * s, (128 + r_out * math.sin(a)) * s)
            for w, al in ((5, 0.15), (2.5, 0.35), (1.2, 0.9)):
                p.setPen(QPen(_c(ACCENT, al), max(1.0, w * s)))
                p.drawLine(p1, p2)
        p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(ACCENT, 0.75), max(1.0, 2 * s)))
    p.drawPath(_disc(r_in, s))
    p.setPen(QPen(_c(ACCENT, 0.45), max(1.0, 1.5 * s)))
    p.drawPath(_disc(r_out, s))


def _gem(p: QPainter, s: float, h: float = 32, w: float = 21, glow_r: float = 44) -> None:
    """Losango brilhante do centro, com halo."""
    halo = QRadialGradient(QPointF(128 * s, 128 * s), glow_r * s)
    halo.setColorAt(0, _c(ACCENT, 0.35))
    halo.setColorAt(1, _c(ACCENT, 0.0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(halo))
    p.drawEllipse(QPointF(128 * s, 128 * s), glow_r * s, glow_r * s)
    shape = _poly([(128, 128 - h), (128 + w, 128), (128, 128 + h), (128 - w, 128)], s, closed=True)
    fill = QRadialGradient(QPointF(128 * s, 128 * s), max(h, w) * s)
    fill.setColorAt(0, CORE)
    fill.setColorAt(1, _c(ACCENT, 0.8))
    p.fillPath(shape, QBrush(fill))
    _glow(p, shape, 4 * s)


def paint(p: QPainter, size: int) -> None:
    s = size / 256
    detail = size >= DETAIL_MIN_SIZE
    _tile(p, s)
    if detail:
        _cracks(p, s)
    _outer_ring(p, s)
    _plate_ring(p, s, seams=detail)
    _gem(p, s)


def render(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint(p, size)
    p.end()
    return img.convertToFormat(QImage.Format.Format_ARGB32)


