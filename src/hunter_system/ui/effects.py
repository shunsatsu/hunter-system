"""Fundos animados da v0.6.0 ("Veios" e "Descargas"), desenhados pelo próprio app com QPainter.

Tudo é procedural (sorteio com semente fixa); nenhuma imagem externa. As linhas ramificadas são
desenhadas uma vez em três camadas (imagens maiores que a janela, para poderem derivar devagar) e,
a cada quadro, só as camadas são reposicionadas e os brilhos (pulsos/descargas) desenhados por cima.

- Veios: pulsos de luz deslizam pelos veios; partículas sobem.
- Descargas: a energia SALTA trechos dos fios (às vezes pula para um fio vizinho num arco), o trecho
  acende e apaga. A tela é dividida em setores e cada carga nova nasce onde faz mais tempo que não
  passa nada; há um teto de cargas simultâneas (a quantidade não cresce com o tempo).
"""

from __future__ import annotations

import colorsys
import math
import random
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

PAD = 120  # margem das camadas (permite a deriva sem mostrar a borda)
LAYER_DENSITY = (22000, 55000, 130000)  # área por linha em cada camada
LAYER_STEPS = (60, 45, 32)
LAYER_WIDTH = (0.6, 1.0, 1.3)
LAYER_GLOW = (3, 7, 10)


def _hsl(h: float, s: float, light: float, a: float = 1.0) -> QColor:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, light / 100, s / 100)
    c = QColor.fromRgbF(r, g, b)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def hue_of(hex_color: str) -> float:
    c = QColor(hex_color)
    h, _light, _s = colorsys.rgb_to_hls(c.redF(), c.greenF(), c.blueF())
    return h * 360


@dataclass
class Palette:
    h: float

    def c(self, s: float, light: float, a: float = 1.0) -> QColor:
        return _hsl(self.h, s, light, a)

    @property
    def layer(self) -> tuple[QColor, QColor, QColor]:
        return self.c(63, 47), self.c(90, 60), self.c(100, 83)

    @property
    def glow(self) -> QColor:
        return self.c(100, 61)

    @property
    def core(self) -> QColor:
        return self.c(100, 96)


def _grow(rng: random.Random, x: float, y: float, a: float, steps: int, depth: int, paths: list) -> None:
    """Linha ramificada: anda em passos com pequenas curvas e às vezes abre um galho."""
    pts = [(x, y)]
    for _ in range(steps):
        a += rng.uniform(-0.55, 0.55)
        st = rng.uniform(5, 12)
        x += math.cos(a) * st
        y += math.sin(a) * st
        pts.append((x, y))
        if depth < 2 and rng.random() < 0.05:
            _grow(rng, x, y, a + rng.uniform(-1.1, 1.1), steps // 2, depth + 1, paths)
    paths.append(pts)


def _path(points, ox: float = 0.0, oy: float = 0.0) -> QPainterPath:
    p = QPainterPath(QPointF(points[0][0] + ox, points[0][1] + oy))
    for x, y in points[1:]:
        p.lineTo(x + ox, y + oy)
    return p


def _glow_stroke(g: QPainter, path: QPainterPath, color: QColor, glow: QColor, width: float, blur: float,
                 alpha: float = 1.0) -> None:
    """Imita o "shadowBlur" do navegador: dois traços largos e transparentes por baixo do traço."""
    for extra, a in ((blur * 1.3, 0.10), (blur * 0.6, 0.22)):
        c = QColor(glow)
        c.setAlphaF(a * alpha)
        g.setPen(QPen(c, width + extra, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        g.drawPath(path)
    c = QColor(color)
    c.setAlphaF(color.alphaF() * alpha)
    g.setPen(QPen(c, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    g.drawPath(path)


@dataclass
class Layer:
    image: QImage
    phase: float
    paths: list = field(default_factory=list)
    dx: float = 0.0
    dy: float = 0.0


def _layer_image(w: int, h: int) -> QImage:
    img = QImage(w + PAD * 2, h + PAD * 2, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    return img


class _Base:
    alpha = 0.8
    layer_alpha = (0.32, 0.42, 0.5)

    def __init__(self, pal: Palette, seed: int = 7) -> None:
        self.pal = pal
        self.rng = random.Random(seed)
        self.layers: list[Layer] = []
        self.parts: list[list[float]] = []
        self.w = self.h = 0

    def rnd(self, a: float, b: float) -> float:
        return self.rng.uniform(a, b)

    def _move_layers(self, t: float) -> None:
        for i, layer in enumerate(self.layers):
            layer.dx = math.sin(t * 0.06 * (i + 1) + layer.phase) * PAD * 0.8
            layer.dy = math.cos(t * 0.045 * (i + 1) + layer.phase) * PAD * 0.5

    def _draw_layers(self, p: QPainter, t: float, alphas) -> None:  # noqa: ANN001
        for i, layer in enumerate(self.layers):
            p.setOpacity(self.alpha * alphas[i] * (0.55 + 0.45 * math.sin(t * (0.7 + i * 0.45) + layer.phase)))
            p.drawImage(QPointF(-PAD + layer.dx, -PAD + layer.dy), layer.image)
        p.setOpacity(1.0)

    def _particles(self, p: QPainter, t: float, dt: float, base: float) -> None:
        color = self.pal.c(100, 81)
        for part in self.parts:
            part[1] -= part[2] * dt
            if part[1] < -4:
                part[1] = self.h + 4
                part[0] = self.rnd(0, self.w)
            p.setOpacity(self.alpha * (base + base * math.sin(t * 2 + part[4])))
            p.fillRect(QRectF(part[0], part[1], part[3], part[3]), color)
        p.setOpacity(1.0)


class VeinsFX(_Base):
    """Veios: linhas ramificadas com pulsos de luz deslizando e partículas subindo."""

    def build(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.layers, self.runners, self.parts = [], [], []
        density = 0.9
        for L in range(3):
            img = _layer_image(w, h)
            g = QPainter(img)
            g.setRenderHint(QPainter.RenderHint.Antialiasing)
            n = max(2, round(img.width() * img.height() / LAYER_DENSITY[L] * density))
            paths: list = []
            for _ in range(n):
                _grow(self.rng, self.rnd(0, img.width()), self.rnd(0, img.height()), self.rnd(0, 6.28),
                      LAYER_STEPS[L], 0, paths)
            for pts in paths:
                _glow_stroke(g, _path(pts), self.pal.layer[L], self.pal.glow, LAYER_WIDTH[L], LAYER_GLOW[L])
            g.end()
            self.layers.append(Layer(img, self.rnd(0, 6.28), paths))
        for _ in range(max(3, round(w * h / 90000 * density))):
            self.runners.append(self._spawn(self.rnd(0, 1)))
        for _ in range(round(w * h / 16000 * density)):
            self.parts.append([self.rnd(0, w), self.rnd(0, h), self.rnd(4, 16), self.rnd(0.6, 1.8), self.rnd(0, 6.28)])

    def _spawn(self, p: float = 0.0) -> list:
        paths = self.layers[1].paths
        pts = paths[int(self.rng.random() * len(paths))]
        while len(pts) < 12 and self.rng.random() < 0.9:
            pts = paths[int(self.rng.random() * len(paths))]
        return [pts, p, self.rnd(0.5, 0.9)]

    def frame(self, p: QPainter, t: float, dt: float) -> None:
        self._move_layers(t)
        self._draw_layers(p, t, self.layer_alpha)
        l1 = self.layers[1]
        ox, oy = -PAD + l1.dx, -PAD + l1.dy
        color, glow = self.pal.c(100, 90, 0.85), self.pal.c(100, 70)
        for k, r in enumerate(self.runners):
            r[1] += dt * r[2]
            if r[1] >= 1:
                self.runners[k] = self._spawn()
                continue
            pts = r[0]
            head = int(r[1] * (len(pts) - 1))
            tail = max(0, head - 7)
            if head - tail < 1:
                continue
            _glow_stroke(p, _path(pts[tail:head + 1], ox, oy), color, glow, 1.8, 12)
        self._particles(p, t, dt, 0.25)


class DischargeFX(_Base):
    """Descargas: a energia salta trechos dos fios (das 3 camadas) e, às vezes, pula para um fio vizinho."""

    layer_alpha = (0.2, 0.27, 0.32)

    def build(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.layers, self.imps, self.flashes, self.parts, self.all = [], [], [], [], []
        self.T = self.acc = 0.0
        self.cap = 1
        self.jag_rng = random.Random(11)
        density, lines = 0.9, 0.4
        for L in range(3):
            img = _layer_image(w, h)
            n = max(3, round(img.width() * img.height() / LAYER_DENSITY[L] * density * lines))
            cols = max(1, round(math.sqrt(n * img.width() / img.height())))
            rows = max(1, math.ceil(n / cols))
            cells = [(x, y) for y in range(rows) for x in range(cols)]
            self.rng.shuffle(cells)
            paths: list = []
            for x, y in cells[:n]:
                _grow(self.rng, (x + self.rng.random()) * img.width() / cols, (y + self.rng.random()) * img.height() / rows,
                      self.rnd(0, 6.28), LAYER_STEPS[L], 0, paths)
            self.layers.append(Layer(img, self.rnd(0, 6.28), paths))
        # cobertura: completa as áreas da tela (grade 6×4) que ficaram sem nenhum fio
        extra_paths: list = []
        for cy in range(4):
            for cx in range(6):
                x0, y0 = PAD + cx * w / 6, PAD + cy * h / 4
                x1, y1 = x0 + w / 6, y0 + h / 4
                if any(x0 <= x < x1 and y0 <= y < y1 for lay in self.layers for pts in lay.paths for x, y in pts):
                    continue
                _grow(self.rng, self.rnd(x0, x1), self.rnd(y0, y1), self.rnd(0, 6.28), 30, 1, extra_paths)
        self.layers[1].paths.extend(extra_paths)
        for L, layer in enumerate(self.layers):
            g = QPainter(layer.image)
            g.setRenderHint(QPainter.RenderHint.Antialiasing)
            for pts in layer.paths:
                _glow_stroke(g, _path(pts), self.pal.layer[L], self.pal.glow, LAYER_WIDTH[L], LAYER_GLOW[L])
                self.all.append((L, pts))
            g.end()
        self.sx, self.sy = max(3, round(w / 100)), max(3, round(h / 80))
        self.seen = [-1.0] * (self.sx * self.sy)
        for _ in range(round(w * h / 40000 * density)):
            self.parts.append([self.rnd(0, w), self.rnd(0, h), self.rnd(4, 16), self.rnd(0.6, 1.8), self.rnd(0, 6.28)])

    # ----------------------------------------------------------------- utilidades
    def _vis(self, L: int, pts, j: int) -> tuple[float, float]:  # noqa: ANN001
        lay = self.layers[L]
        return pts[j][0] - PAD + lay.dx, pts[j][1] - PAD + lay.dy

    def _inside(self, x: float, y: float) -> bool:
        return 8 < x < self.w - 8 and 8 < y < self.h - 8

    def _sector(self, x: float, y: float) -> int:
        sx = min(self.sx - 1, max(0, int(x / self.w * self.sx)))
        sy = min(self.sy - 1, max(0, int(y / self.h * self.sy)))
        return sx + self.sx * sy

    def _mark(self, m: dict) -> None:
        x, y = self._vis(m["L"], m["pts"], m["i"])
        if self._inside(x, y):
            self.seen[self._sector(x, y)] = self.T

    def _mk(self, L: int, pts, i: int, direction: int, gen: int) -> dict:  # noqa: ANN001
        return {"L": L, "pts": pts, "i": i, "dir": direction, "gen": gen, "wait": 0.0,
                "dwell": self.rnd(0.1, 0.4), "left": int(5 + self.rng.random() * 12)}

    def _spawn(self) -> None:
        best, bt = 0, 1e9
        for k, v in enumerate(self.seen):
            sc = v + self.rng.random() * 0.8
            if sc < bt:
                bt, best = sc, k
        sx, sy = best % self.sx, best // self.sx
        tx, ty = (sx + self.rng.random()) * self.w / self.sx, (sy + self.rng.random()) * self.h / self.sy
        pick, bd = None, 1e9
        for L, pts in self.all:
            if len(pts) < 8:
                continue
            for j in range(0, len(pts), 2):
                x, y = self._vis(L, pts, j)
                if not self._inside(x, y):
                    continue
                d = math.hypot(x - tx, y - ty)
                if d < bd:
                    bd, pick = d, (L, pts, j)
        self.seen[best] = self.T
        if pick:
            self.imps.append(self._mk(pick[0], pick[1], pick[2], 1 if self.rng.random() < 0.5 else -1, 0))

    def _nearest(self, m: dict):  # noqa: ANN202
        hx, hy = self._vis(m["L"], m["pts"], m["i"])
        rad = self.rnd(45, 120)
        best, bs = None, 1e9
        for L, pts in self.all:
            if pts is m["pts"] or len(pts) < 8:
                continue
            for j in range(0, len(pts), 2):
                x, y = self._vis(L, pts, j)
                d = math.hypot(x - hx, y - hy)
                if d < 8 or d > rad or not self._inside(x, y):
                    continue
                sc = self.seen[self._sector(x, y)] * 4 + d / rad + self.rng.random() * 0.6
                if sc < bs:
                    bs, best = sc, (L, pts, j)
        return best

    def _cross(self, m: dict) -> bool:
        nb = self._nearest(m)
        if nb is None:
            return False
        a = self._vis(m["L"], m["pts"], m["i"])
        b = self._vis(nb[0], nb[1], nb[2])
        self.flashes.append({"arc": (a, b), "t": 0.0, "life": self.rnd(0.35, 0.55), "jt": -1.0, "cur": None,
                             "w": self.rnd(1.6, 2.6)})
        m["L"], m["pts"], m["i"] = nb
        m["dir"] = 1 if self.rng.random() < 0.5 else -1
        self._mark(m)
        return True

    def _step(self, m: dict) -> bool:
        m["wait"] = 0.0
        m["left"] -= 1
        if m["left"] < 0:
            return False
        m["dwell"] = self.rnd(0.05, 0.09) if self.rng.random() < 0.2 else self.rnd(0.14, 0.5)
        if self.rng.random() < 0.22 and self._cross(m):
            return True
        hop = int(2 + self.rng.random() * 4) if self.rng.random() < 0.7 else int(6 + self.rng.random() * 8)
        ni = m["i"] + m["dir"] * hop
        if ni < 0 or ni >= len(m["pts"]):
            return self._cross(m)
        a, b = min(m["i"], ni), max(m["i"], ni)
        self.flashes.append({"seg": m["pts"][a:b + 1], "L": m["L"], "t": 0.0, "life": self.rnd(0.4, 0.75),
                             "w": self.rnd(1.4, 2.4)})
        m["i"] = ni
        self._mark(m)
        if m["gen"] < 2 and self.rng.random() < 0.09 and len(self.imps) < self.cap:
            self.imps.append(self._mk(m["L"], m["pts"], m["i"], -m["dir"], m["gen"] + 1))
        return True

    def _jag(self, a, b, amp: float) -> list:  # noqa: ANN001
        (ax, ay), (bx, by) = a, b
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length, dx / length
        out = [(ax, ay)]
        for i in range(1, 5):
            q = i / 5
            f = (self.jag_rng.random() - 0.5) * length * amp
            out.append((ax + dx * q + nx * f, ay + dy * q + ny * f))
        out.append((bx, by))
        return out

    def frame(self, p: QPainter, t: float, dt: float) -> None:
        self.T += dt
        self._move_layers(t)
        self._draw_layers(p, t, self.layer_alpha)
        per = 0.512 * max(1.6, self.w * self.h / 100000)
        self.cap = max(1, round(per))
        self.acc += dt * per
        while self.acc > 1:
            self.acc -= 1
            if len(self.imps) < self.cap:
                self._spawn()
        for k in range(len(self.imps) - 1, -1, -1):
            m = self.imps[k]
            m["wait"] += dt
            if m["wait"] >= m["dwell"] and not self._step(m):
                self.imps.pop(k)
        outer, core, glow = self.pal.c(100, 72, 0.9), self.pal.core, self.pal.glow
        for k in range(len(self.flashes) - 1, -1, -1):
            f = self.flashes[k]
            f["t"] += dt
            q = f["t"] / f["life"]
            if q >= 1:
                self.flashes.pop(k)
                continue
            if "arc" in f:
                if f["cur"] is None or f["t"] - f["jt"] > 0.09:
                    f["cur"] = self._jag(f["arc"][0], f["arc"][1], 0.3)
                    f["jt"] = f["t"]
                path = _path(f["cur"])
            else:
                lay = self.layers[f["L"]]
                path = _path(f["seg"], -PAD + lay.dx, -PAD + lay.dy)
            e = (1 - q) ** 2
            _glow_stroke(p, path, outer, glow, f["w"] * 1.8, 14, self.alpha * e * 0.85)
            c = QColor(core)
            c.setAlphaF(self.alpha * e)
            p.setPen(QPen(c, f["w"] * 0.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
        self._particles(p, t, dt, 0.08)


EFFECTS = {"veias": VeinsFX, "descargas": DischargeFX}


def make_effect(kind: str, accent_hex: str, seed: int = 7) -> _Base:
    return EFFECTS.get(kind, VeinsFX)(Palette(hue_of(accent_hex)), seed)
