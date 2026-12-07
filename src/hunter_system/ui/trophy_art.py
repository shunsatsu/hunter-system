"""Miniaturas dos troféus (v0.7.0), desenhadas com QPainter — arte original, sem imagens externas.

O corpo do troféu é o símbolo da disciplina "esculpido" (content/discipline_icons.py); a apresentação
(pedestal, redoma, portal, cristal, asas...) vem do estilo do troféu. Paleta única do Sistema: painel
azul-escuro, brilho azul, metal do nível (bronze/prata/ouro/platina) nos contornos, símbolo em gelo.
As imagens prontas ficam em cache (por código, tamanho e estado).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPixmap,
    QRadialGradient,
)

from hunter_system.content.discipline_icons import ICONS

TIERS: dict[str, tuple[str, str, str]] = {  # escuro, médio, claro
    "bronze": ("#7a4a2a", "#d69a63", "#ffd9b0"),
    "prata": ("#5d6878", "#c9d3e0", "#ffffff"),
    "ouro": ("#8a6410", "#ffd166", "#fff4c8"),
    "platina": ("#2f6f86", "#a8f0ff", "#ffffff"),
}
ICE = QColor("#e6f8ff")
DARK = QColor("#0c2244")
TAU = 2 * math.pi
FALLBACK_ICON = [("P", [(0, -.8), (.7, 0), (0, .8), (-.7, 0)], True)]


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(a)
    return c


def _metal(r: QRectF, tier: str) -> QLinearGradient:
    dark, mid, light = TIERS[tier]
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor(light))
    g.setColorAt(.5, QColor(mid))
    g.setColorAt(1, QColor(dark))
    return g


def _mpen(r: QRectF, tier: str, w: float) -> QPen:
    return QPen(QBrush(_metal(r, tier)), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _path(pts) -> QPainterPath:  # noqa: ANN001
    path = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        path.lineTo(x, y)
    path.closeSubpath()
    return path


def _font(px: float) -> QFont:
    f = QFont("Bahnschrift")
    f.setPixelSize(max(6, int(px)))
    f.setBold(True)
    return f


# ---------------------------------------------------------------------------- símbolo
def draw_icon(p: QPainter, prims, c: QPointF, s: float, color: QColor, width: float) -> None:  # noqa: ANN001
    """Desenha um símbolo (caixa -1..1) centrado em c, com meia-largura s."""
    X = lambda v: c.x() + v * s  # noqa: E731
    Y = lambda v: c.y() + v * s  # noqa: E731
    pen = QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    for prim in prims:
        kind = prim[0]
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "L":
            p.drawLine(QPointF(X(prim[1]), Y(prim[2])), QPointF(X(prim[3]), Y(prim[4])))
        elif kind == "P":
            path = QPainterPath(QPointF(X(prim[1][0][0]), Y(prim[1][0][1])))
            for x, y in prim[1][1:]:
                path.lineTo(X(x), Y(y))
            if prim[2]:
                path.closeSubpath()
            p.drawPath(path)
        elif kind == "R":
            p.drawRect(QRectF(X(prim[1]), Y(prim[2]), prim[3] * s, prim[4] * s))
        elif kind == "C":
            p.drawEllipse(QPointF(X(prim[1]), Y(prim[2])), prim[3] * s, prim[3] * s)
        elif kind == "D":
            p.setBrush(color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(X(prim[1]), Y(prim[2])), prim[3] * s, prim[3] * s)
        elif kind == "E":
            p.drawEllipse(QPointF(X(prim[1]), Y(prim[2])), prim[3] * s, prim[4] * s)
        elif kind == "HA":
            p.drawArc(QRectF(X(prim[1]) - prim[3] * s, Y(prim[2]) - prim[4] * s, 2 * prim[3] * s, 2 * prim[4] * s),
                      180 * 16, 180 * 16)
        elif kind == "A":
            r = prim[3] * s
            p.drawArc(QRectF(X(prim[1]) - r, Y(prim[2]) - r, 2 * r, 2 * r), int(prim[4] * 16), int(prim[5] * 16))
        elif kind == "T":
            p.setFont(_font(prim[4] * s * 1.6))
            p.setPen(color)
            p.drawText(QRectF(X(prim[2]) - s, Y(prim[3]) - s * .6, 2 * s, 1.2 * s), Qt.AlignmentFlag.AlignCenter, prim[1])


def _icon_paths(icon, c: QPointF, s: float) -> tuple[QPainterPath, QPainterPath]:  # noqa: ANN001
    X = lambda v: c.x() + v * s  # noqa: E731
    Y = lambda v: c.y() + v * s  # noqa: E731
    stroke, fill = QPainterPath(), QPainterPath()
    for prim in icon:
        k = prim[0]
        if k == "L":
            stroke.moveTo(X(prim[1]), Y(prim[2]))
            stroke.lineTo(X(prim[3]), Y(prim[4]))
        elif k == "P":
            pts = [(X(x), Y(y)) for x, y in prim[1]]
            if prim[2]:
                fill.addPath(_path(pts))
            else:
                stroke.moveTo(*pts[0])
                for pt in pts[1:]:
                    stroke.lineTo(*pt)
        elif k == "R":
            fill.addRect(QRectF(X(prim[1]), Y(prim[2]), prim[3] * s, prim[4] * s))
        elif k in ("C", "D"):
            fill.addEllipse(QPointF(X(prim[1]), Y(prim[2])), prim[3] * s, prim[3] * s)
        elif k == "E":
            fill.addEllipse(QPointF(X(prim[1]), Y(prim[2])), prim[3] * s, prim[4] * s)
        elif k in ("A", "HA"):
            if k == "A":
                r = prim[3] * s
                box = QRectF(X(prim[1]) - r, Y(prim[2]) - r, 2 * r, 2 * r)
                a0, sw = prim[4], prim[5]
            else:
                box = QRectF(X(prim[1]) - prim[3] * s, Y(prim[2]) - prim[4] * s, 2 * prim[3] * s, 2 * prim[4] * s)
                a0, sw = 180, 180
            stroke.arcMoveTo(box, a0)
            stroke.arcTo(box, a0, sw)
        elif k == "T":
            tp = QPainterPath()
            tp.addText(0, 0, _font(prim[4] * s * 1.6), prim[1])
            br = tp.boundingRect()
            tp.translate(X(prim[2]) - br.center().x(), Y(prim[3]) - br.center().y())
            fill.addPath(tp)
    return stroke, fill


def _silhouette(icon, c: QPointF, s: float) -> QPainterPath:  # noqa: ANN001
    stroke, fill = _icon_paths(icon, c, s)
    st = QPainterPathStroker()
    st.setWidth(s * .34)
    st.setCapStyle(Qt.PenCapStyle.RoundCap)
    st.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return st.createStroke(stroke).united(fill.united(st.createStroke(fill))).simplified()


def _sculpt(p: QPainter, icon, c: QPointF, s: float, tier: str, S: float, glow: bool = True) -> None:  # noqa: ANN001
    sil = _silhouette(icon, c, s)
    br = sil.boundingRect()
    lw = max(1.0, S * .02)
    if glow:
        p.setPen(QPen(_c("#2f8fd8", .35), lw * 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(sil)
    g = QLinearGradient(br.topLeft(), br.bottomLeft())
    g.setColorAt(0, QColor("#1a4a85"))
    g.setColorAt(1, QColor("#071730"))
    p.setBrush(g)
    p.setPen(_mpen(br, tier, lw * 1.5))
    p.drawPath(sil)
    draw_icon(p, icon, c, s, ICE, max(1.0, s * .07))


# ---------------------------------------------------------------------------- peças
def _label(p: QPainter, rect: QRectF, txt: str, px: float, tier: str) -> None:
    p.setFont(_font(px))
    p.setPen(QColor(TIERS[tier][2]))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, txt)


def _pedestal(p: QPainter, cx: float, top: float, w: float, h: float, tier: str, lw: float, steps: int = 1) -> None:
    y = top
    for k in range(steps):
        ww = w * (1 + .18 * k)
        r = QRectF(cx - ww / 2, y, ww, h)
        p.setBrush(DARK)
        p.setPen(_mpen(r, tier, lw))
        p.drawRoundedRect(r, h * .18, h * .18)
        y += h


def _star(cx: float, cy: float, ro: float, ri: float, n: int = 5) -> QPainterPath:
    return _path([(cx + (ro if k % 2 == 0 else ri) * math.cos(-math.pi / 2 + k * math.pi / n),
                   cy + (ro if k % 2 == 0 else ri) * math.sin(-math.pi / 2 + k * math.pi / n)) for k in range(2 * n)])


def _arrow_arc(p: QPainter, cx: float, cy: float, r: float, a0: float, sw: float, pen: QPen, head: float) -> None:
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), int(a0 * 16), int(sw * 16))
    a = math.radians(a0 + sw)
    ex, ey = cx + r * math.cos(a), cy - r * math.sin(a)
    t = a + math.pi / 2
    dx, dy = math.cos(t), -math.sin(t)
    nx, ny = -dy, dx
    p.setBrush(pen.brush())
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(_path([(ex + dx * head, ey + dy * head), (ex + nx * head * .7, ey + ny * head * .7),
                      (ex - nx * head * .7, ey - ny * head * .7)]))


def _wing(p: QPainter, cx: float, cy: float, d: int, span: float, h: float, n: int, pen: QPen) -> None:
    p.setPen(pen)
    p.setBrush(DARK)
    for k in range(n):
        t = k / max(1, n - 1)
        path = QPainterPath(QPointF(cx, cy + h * (.1 + .25 * t)))
        path.quadTo(cx + d * span * .7, cy - h * (.6 - .5 * t), cx + d * span * (1 - .3 * t), cy - h * (.8 - .7 * t))
        path.quadTo(cx + d * span * .55, cy + h * (.05 + .2 * t), cx, cy + h * (.35 + .25 * t))
        p.drawPath(path)


def _crown(cx: float, base: float, w: float, h: float, n: int = 3) -> QPainterPath:
    pts = [(cx - w, base)]
    for k in range(2 * n - 1):
        pts.append((cx - w + 2 * w * (k + 1) / (2 * n), base - (h if k % 2 == 0 else h * .4)))
    pts.append((cx + w, base))
    return _path(pts)


# ---------------------------------------------------------------------------- apresentações
def draw_trophy(p: QPainter, r: QRectF, style: str, tier: str, discipline_name: str, locked: bool = False) -> None:
    icon = ICONS.get(discipline_name, FALLBACK_ICON)
    tier = tier if tier in TIERS else "bronze"
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    S = min(r.width(), r.height())
    cx, cy = r.center().x(), r.center().y()
    lw = max(1.0, S * .018)
    big = QRectF(cx - S / 2, cy - S / 2, S, S)
    pen = _mpen(big, tier, lw)
    if locked:
        p.setOpacity(.28)
    g = QRadialGradient(QPointF(cx, cy), S * .5)
    g.setColorAt(0, _c("#2f8fd8", .3))
    g.setColorAt(1, _c("#2f8fd8", 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(cx, cy), S * .5, S * .5)
    P = lambda dx, dy: QPointF(cx + S * dx, cy + S * dy)  # noqa: E731

    if style == "degrau":
        _sculpt(p, icon, P(0, -.06), S * .22, tier, S)
        _pedestal(p, cx, cy + S * .2, S * .5, S * .1, tier, lw)
    elif style == "chama":
        fl = QPainterPath(P(0, -.42))
        w, base, h = S * .62, cy + S * .3, S * .72
        fl.cubicTo(cx + w * .2, base - h * .7, cx + w * .55, base - h * .55, cx + w * .45, base - h * .2)
        fl.cubicTo(cx + w * .38, base, cx - w * .38, base, cx - w * .45, base - h * .2)
        fl.cubicTo(cx - w * .55, base - h * .5, cx - w * .1, base - h * .55, cx - w * .02, base - h * .8)
        fl.cubicTo(cx - w * .3, base - h * .62, cx - w * .1, base - h * .9, cx, base - h)
        fg = QLinearGradient(P(0, -.4), P(0, .3))
        fg.setColorAt(0, _c(TIERS[tier][2], .9))
        fg.setColorAt(.5, QColor("#1667c4"))
        fg.setColorAt(1, QColor("#081a36"))
        p.setBrush(fg)
        p.setPen(pen)
        p.drawPath(fl)
        _sculpt(p, icon, P(0, .06), S * .2, tier, S)
    elif style == "degraus":
        _sculpt(p, icon, P(0, -.13), S * .2, tier, S)
        _pedestal(p, cx, cy + S * .1, S * .42, S * .13, tier, lw, steps=2)
    elif style == "redoma":
        _sculpt(p, icon, P(0, .02), S * .2, tier, S)
        dome = QPainterPath(P(-.3, .3))
        dome.lineTo(P(-.3, -.1))
        dome.cubicTo(P(-.3, -.48), P(.3, -.48), P(.3, -.1))
        dome.lineTo(P(.3, .3))
        p.setBrush(_c("#4cc3ff", .08))
        p.setPen(QPen(_c("#bfeaff", .7), lw))
        p.drawPath(dome)
        p.setPen(QPen(_c("#bfeaff", .6), lw * .6))
        for k in range(3):
            p.drawEllipse(P(.17 - k * .04, -(.05 + k * .09)), S * .018, S * .018)
        _pedestal(p, cx, cy + S * .3, S * .68, S * .09, tier, lw)
    elif style == "setas":
        _sculpt(p, icon, P(0, 0), S * .2, tier, S)
        ap = QPen(QBrush(_metal(big, tier)), lw * 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        _arrow_arc(p, cx, cy, S * .38, 110, 140, ap, S * .07)
        _arrow_arc(p, cx, cy, S * .38, 290, 140, ap, S * .07)
    elif style == "coluna":
        _sculpt(p, icon, P(0, -.2), S * .2, tier, S)
        w, top, h = S * .26, cy + S * .03, S * .42
        shaft = QRectF(cx - w / 2, top + h * .14, w, h * .72)
        for rr in (shaft, QRectF(cx - w * .65, top, w * 1.3, h * .14), QRectF(cx - w * .75, top + h * .86, w * 1.5, h * .14)):
            p.setBrush(DARK)
            p.setPen(_mpen(rr, tier, lw))
            p.drawRect(rr)
        _label(p, shaft, "5", w * .7, tier)
    elif style == "portal":
        gate = QPainterPath(P(-.38, .38))
        gate.lineTo(P(-.38, -.1))
        gate.arcTo(QRectF(cx - S * .38, cy - S * .48, S * .76, S * .76), 180, -180)
        gate.lineTo(P(.38, .38))
        gate.lineTo(P(.27, .38))
        gate.lineTo(P(.27, -.1))
        gate.arcTo(QRectF(cx - S * .27, cy - S * .37, S * .54, S * .54), 0, 180)
        gate.lineTo(P(-.27, .38))
        gate.closeSubpath()
        p.setBrush(DARK)
        p.setPen(pen)
        p.drawPath(gate)
        p.setBrush(QBrush(_metal(big, tier)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(_path([(cx, cy - S * .52), (cx + S * .06, cy - S * .43), (cx, cy - S * .34), (cx - S * .06, cy - S * .43)]))
        _sculpt(p, icon, P(0, .06), S * .17, tier, S)
        p.setPen(pen)
        p.drawLine(P(-.44, .38), P(.44, .38))
    elif style == "trio":
        for dx, dy, sc in ((-.26, .06, .13), (.26, .06, .13), (0, -.04, .19)):
            _sculpt(p, icon, P(dx, dy), S * sc, tier, S)
        _pedestal(p, cx, cy + S * .25, S * .86, S * .09, tier, lw)
    elif style == "pergaminho":
        sheet = QRectF(cx - S * .36, cy + S * .14, S * .72, S * .24)
        p.setBrush(DARK)
        p.setPen(pen)
        p.drawRoundedRect(sheet, S * .03, S * .03)
        p.setPen(QPen(_c("#4cc3ff", .45), lw * .7))
        for k in range(3):
            y = sheet.top() + S * (.06 + k * .055)
            p.drawLine(QPointF(sheet.left() + S * .06, y), QPointF(sheet.right() - S * .2, y))
        _sculpt(p, icon, P(-.02, -.12), S * .21, tier, S)
        p.setBrush(QBrush(_metal(sheet, tier)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(_star(sheet.right() - S * .1, sheet.center().y(), S * .07, S * .05, 8))
    elif style == "raios":
        p.setPen(QPen(QBrush(_metal(big, tier)), lw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in range(16):
            a = k * TAU / 16
            r2 = S * (.46 if k % 2 == 0 else .38)
            p.drawLine(QPointF(cx + S * .3 * math.cos(a), cy - S * .04 + S * .3 * math.sin(a)),
                       QPointF(cx + r2 * math.cos(a), cy - S * .04 + r2 * math.sin(a)))
        _sculpt(p, icon, P(0, -.06), S * .22, tier, S)
        tag = QRectF(cx - S * .14, cy + S * .25, S * .28, S * .14)
        p.setBrush(DARK)
        p.setPen(pen)
        p.drawRoundedRect(tag, S * .03, S * .03)
        _label(p, tag, "10", S * .1, tier)
    elif style == "placas":
        for ang in (-18, 0, 18):
            p.save()
            p.translate(cx, cy + S * .35)
            p.rotate(ang)
            p.setBrush(DARK)
            p.setPen(pen)
            p.drawRoundedRect(QRectF(-S * .2, -S * .7, S * .4, S * .56), S * .03, S * .03)
            p.restore()
        _sculpt(p, icon, P(0, -.07), S * .2, tier, S)
    elif style == "orbitas":
        for ang in (0, 60, 120):
            p.save()
            p.translate(cx, cy)
            p.rotate(ang)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(-S * .44, -S * .14, S * .88, S * .28))
            p.restore()
        _sculpt(p, icon, P(0, 0), S * .19, tier, S)
    elif style == "cristal":
        pts = [(cx, cy - S * .47), (cx + S * .3, cy - S * .2), (cx + S * .3, cy + S * .2), (cx, cy + S * .45),
               (cx - S * .3, cy + S * .2), (cx - S * .3, cy - S * .2)]
        cg = QLinearGradient(P(-.3, -.4), P(.3, .4))
        cg.setColorAt(0, _c("#bfeaff", .25))
        cg.setColorAt(1, _c("#1667c4", .12))
        p.setBrush(cg)
        p.setPen(pen)
        p.drawPath(_path(pts))
        _sculpt(p, icon, P(0, -.02), S * .17, tier, S, glow=False)
        p.setPen(QPen(_c("#ffffff", .35), lw * .7))
        p.drawLine(P(-.3, -.2), P(0, -.05))
        p.drawLine(P(.3, -.2), P(0, -.05))
    elif style == "estandarte":
        p.setPen(pen)
        p.drawLine(P(-.34, -.4), P(.34, -.4))
        banner = _path([(cx - S * .26, cy - S * .4), (cx + S * .26, cy - S * .4), (cx + S * .26, cy + S * .38),
                        (cx, cy + S * .26), (cx - S * .26, cy + S * .38)])
        bg = QLinearGradient(P(0, -.4), P(0, .38))
        bg.setColorAt(0, QColor("#123766"))
        bg.setColorAt(1, QColor("#071730"))
        p.setBrush(bg)
        p.drawPath(banner)
        p.setBrush(QBrush(_metal(big, tier)))
        p.setPen(Qt.PenStyle.NoPen)
        for dx in (-.34, .34):
            p.drawEllipse(P(dx, -.4), S * .03, S * .03)
        _sculpt(p, icon, P(0, -.06), S * .18, tier, S)
    elif style == "anel":
        for rr, a in ((.42, .9), (.34, .6)):
            p.setPen(QPen(QBrush(_metal(big, tier)), lw * (1.6 if rr > .4 else 1), Qt.PenStyle.SolidLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setOpacity((.28 if locked else 1) * a)
            p.drawEllipse(P(0, 0), S * rr, S * rr)
        p.setOpacity(.28 if locked else 1)
        p.setBrush(QColor(TIERS[tier][1]))
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            p.drawPath(_star(cx + S * .42 * math.cos(a), cy + S * .42 * math.sin(a), S * .05, S * .02, 4))
        _sculpt(p, icon, P(0, 0), S * .2, tier, S)
    elif style == "asas":
        for d in (-1, 1):
            _wing(p, cx + d * S * .1, cy - S * .02, d, S * .38, S * .32, 4, pen)
        _sculpt(p, icon, P(0, -.04), S * .2, tier, S)
        _label(p, QRectF(cx - S * .15, cy + S * .26, S * .3, S * .14), "20", S * .11, tier)
    else:  # mestre
        halo = QRadialGradient(P(0, -.02), S * .36)
        halo.setColorAt(0, _c("#1a4a85", .9))
        halo.setColorAt(1, _c("#071730", .9))
        p.setBrush(halo)
        p.setPen(QPen(QBrush(_metal(big, tier)), lw * 1.6))
        p.drawEllipse(P(0, -.02), S * .34, S * .34)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(TIERS[tier][1]))
        for k in range(20):
            a = k * TAU / 20
            p.drawEllipse(QPointF(cx + S * .29 * math.cos(a), cy - S * .02 + S * .29 * math.sin(a)), S * .012, S * .012)
        _sculpt(p, icon, P(0, -.02), S * .19, tier, S)
        p.setBrush(QBrush(_metal(big, tier)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(_crown(cx, cy - S * .27, S * .14, S * .12, 3))
        _pedestal(p, cx, cy + S * .25, S * .42, S * .08, tier, lw, steps=2)

    if locked:
        p.setOpacity(1)
        p.setFont(_font(S * .22))
        p.setPen(_c("#9fb8d0", .8))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, "?")
    p.restore()


STYLES: tuple[str, ...] = (
    "degrau", "chama", "degraus", "setas", "portal", "pergaminho", "placas", "orbitas", "redoma", "trio",
    "cristal", "estandarte", "anel", "coluna", "raios", "asas", "mestre",
)

_CACHE: dict[tuple, QPixmap] = {}
_CACHE_MAX = 600


def trophy_pixmap(style: str, tier: str, discipline_name: str, size: int, locked: bool, dpr: float = 1.0) -> QPixmap:
    key = (style, tier, discipline_name, size, locked, round(dpr, 2))
    pm = _CACHE.get(key)
    if pm is None:
        px = max(1, int(size * dpr))
        pm = QPixmap(px, px)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        draw_trophy(p, QRectF(0, 0, size, size), style, tier, discipline_name, locked)
        p.end()
        if len(_CACHE) >= _CACHE_MAX:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = pm
    return pm
