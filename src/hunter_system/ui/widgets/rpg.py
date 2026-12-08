"""Peças visuais de RPG da v0.8.0 (modelo A3 aprovado): janelas do Sistema e o que vai dentro delas.

- `RpgWindow`: janela chanfrada com título no topo (sem colchetes) e contorno animado.
- `RankHex`, `LevelNumber`, `XpBar`: o cabeçalho da janela STATUS.
- `AttributeRow`: ícone + sigla (INT, CON…), nome, valor e o ganho de hoje (+1).
- `SlotBox`: espaço de equipamento (título, insígnia, moldura, tema).
- `QuestRow`, `GateRow`: linhas das janelas MISSÃO DIÁRIA e PORTAIS.

Todos os tamanhos desenhados à mão seguem `ui_scale()` (zoom da interface); os textos seguem o QSS.
Ícones e símbolos são desenhos próprios (traços simples), sem imagens de terceiros.
"""

from __future__ import annotations

from PySide6.QtCore import Property, QByteArray, QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from hunter_system.ui.chrome import SystemFrame
from hunter_system.ui.theme import current_tokens, ui_scale

HEADING = "Bahnschrift"

# sigla e ícone (caminhos SVG num quadro 20×20) de cada atributo — os mesmos do modelo A3
ATTRIBUTE_ICONS: dict[str, tuple[str, str]] = {
    "intelligence": ("INT", "<path d='M8 13a5 5 0 1 1 4 0v2H8z'/><path d='M8 17h4'/>"),
    "knowledge": ("CON", "<path d='M3 4h6a2 2 0 0 1 2 2v10a2 2 0 0 0-2-2H3z'/><path d='M17 4h-6a2 2 0 0 0-2 2'/>"
                         "<path d='M17 4v10h-6'/>"),
    "logic": ("LÓG", "<circle cx='4' cy='10' r='2'/><circle cx='16' cy='4' r='2'/><circle cx='16' cy='16' r='2'/>"
                     "<path d='M6 9l8-4M6 11l8 4'/>"),
    "problem_solving": ("RES", "<path d='M13 3a4 4 0 0 0-4 5L3 14l3 3 6-6a4 4 0 0 0 5-4l-2 2-2-1-1-2z'/>"),
    "self_discipline": ("DIS", "<circle cx='10' cy='10' r='7'/><circle cx='10' cy='10' r='3.5'/>"
                               "<circle cx='10' cy='10' r='.8'/>"),
    "adaptability": ("ADA", "<path d='M4 8a6 6 0 0 1 11-2'/><path d='M15 3v3h-3'/><path d='M16 12a6 6 0 0 1-11 2'/>"
                            "<path d='M5 17v-3h3'/>"),
    "technical": ("TÉC", "<rect x='6' y='6' width='8' height='8'/>"
                         "<path d='M8 3v3M12 3v3M8 14v3M12 14v3M3 8h3M3 12h3M14 8h3M14 12h3'/>"),
}

# cor do círculo de cada rank nos portais (E ciano/destaque, D verde, C ouro, B laranja, A vermelho, S roxo)
RANK_COLORS = {"D": "#4dffb5", "C": "#ffd166", "B": "#ff9f4d", "A": "#ff5c7a", "S": "#9b7bff"}


def s(value: float) -> int:
    """Tamanho em pixels já com o zoom da interface."""
    return max(1, round(value * ui_scale()))


def heading_font(px: float, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    f = QFont(HEADING)
    f.setPixelSize(s(px))
    f.setWeight(weight)
    return f


def _alpha(color: str | QColor, a: float) -> QColor:
    c = QColor(color)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def rank_color(rank: str | None) -> str:
    return RANK_COLORS.get((rank or "").upper(), current_tokens().accent)


def _glow_text(p: QPainter, rect: QRectF, text: str, font: QFont, color: QColor, glow: QColor, spread: float) -> None:
    """Texto com brilho: contornos largos e translúcidos por baixo, miolo por cima."""
    path = QPainterPath()
    fm_rect = QRectF(rect)
    path.addText(0, 0, font, text)
    box = path.boundingRect()
    path.translate(fm_rect.center().x() - box.center().x(), fm_rect.center().y() - box.center().y())
    p.setBrush(Qt.BrushStyle.NoBrush)
    for width, a in ((spread * 2.2, 0.10), (spread * 1.2, 0.20), (spread * 0.5, 0.40)):
        p.setPen(QPen(_alpha(glow, a), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.fillPath(path, color)


# ------------------------------------------------------------------ janela
class RpgWindow(SystemFrame):
    """Janela do Sistema: painel chanfrado + título no topo + contorno animado (configurado pela janela).

    Diferente da moldura principal, usa um layout de verdade: a altura acompanha o conteúdo.
    """

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        body = QWidget(objectName="rpgBody")
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(4, 2, 4, 2)
        self.body.setSpacing(6)
        super().__init__(body, title, parent)
        self.setObjectName("rpgWindow")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, self.HEADER + 8, 16, 14)
        outer.addWidget(body)

    def _layout_content(self) -> None:
        self.title.setGeometry(0, 6, self.width(), self.HEADER - 10)


def section_label(text: str) -> QLabel:
    """Subtítulo de seção dentro de uma janela (ATRIBUTOS, RECOMPENSAS…)."""
    return QLabel(text.upper(), objectName="rpgSection")


# ------------------------------------------------------------------ cabeçalho da janela STATUS
class RankHex(QWidget):
    """Hexágono do rank (letra grande + "RANK")."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="rankHex")
        self._rank = "—"
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_rank(self, rank: str | None) -> None:
        self._rank = rank or "—"
        self.setToolTip(f"Rank {rank}" if rank else "")
        self.update()

    def rank(self) -> str:
        return self._rank

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(96), s(108))

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        w, h = r.width(), r.height()
        hexagon = QPainterPath(QPointF(r.left() + w / 2, r.top()))
        for fx, fy in ((1, 0.25), (1, 0.75), (0.5, 1), (0, 0.75), (0, 0.25)):
            hexagon.lineTo(r.left() + w * fx, r.top() + h * fy)
        hexagon.closeSubpath()
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(tk.dark))
        g.setColorAt(1, QColor(tk.deep))
        p.fillPath(hexagon, QBrush(g))
        for width, a in ((5, 0.12), (2.5, 0.3), (1.2, 0.9)):
            p.setPen(QPen(_alpha(tk.accent, a), width))
            p.drawPath(hexagon)
        letter = QRectF(r.left(), r.top() + h * 0.12, w, h * 0.58)
        _glow_text(p, letter, self._rank, heading_font(44, QFont.Weight.DemiBold), QColor("#ffffff"),
                   QColor(tk.accent), s(9))
        p.setPen(QColor(tk.ice))
        f = heading_font(9)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, s(3))
        p.setFont(f)
        p.drawText(QRectF(r.left(), r.top() + h * 0.68, w, h * 0.16), Qt.AlignmentFlag.AlignCenter, "RANK")
        p.end()


class LevelNumber(QWidget):
    """Número do nível bem grande, com brilho, entre duas linhas verticais."""

    def __init__(self, caption: str = "NÍVEL", parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="levelNumber")
        self._level = 1
        self._caption = caption
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_level(self, level: int) -> None:
        self._level = level
        self.update()

    def level(self) -> int:
        return self._level

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(120), s(108))

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        side = _alpha(tk.accent, 0.25)
        p.fillRect(QRectF(r.left(), r.top() + s(6), 1, r.height() - s(12)), side)
        p.fillRect(QRectF(r.right() - 1, r.top() + s(6), 1, r.height() - s(12)), side)
        size = 76 if self._level < 100 else 58
        _glow_text(p, QRectF(r.left(), r.top() + s(4), r.width(), r.height() * 0.74), str(self._level),
                   heading_font(size, QFont.Weight.DemiBold), QColor("#ffffff"), QColor(tk.accent), s(12))
        p.setPen(QColor(tk.ice))
        f = heading_font(11)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, s(5))
        p.setFont(f)
        p.drawText(QRectF(r.left(), r.bottom() - s(24), r.width(), s(18)), Qt.AlignmentFlag.AlignCenter,
                   self._caption)
        p.end()


class XpBar(QWidget):
    """Barra de XP com gradiente e brilho; o texto "XP a / b" fica acima, à direita."""

    animate = True

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="rpgXpBar")
        self._value = 0.0
        self._maximum = 1
        self._text = ""
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(240), s(34))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(120), s(34))

    def _get(self) -> float:
        return self._value

    def _set(self, v: float) -> None:
        self._value = v
        self.update()

    value = Property(float, _get, _set)

    def set_progress(self, value: int, maximum: int, text: str) -> None:
        same = maximum == self._maximum
        self._maximum = max(1, maximum)
        self._text = text
        self.setToolTip(text)
        if self.animate and same and self.isVisible() and abs(value - self._value) > 0.5:
            anim = QPropertyAnimation(self, b"value", self)
            anim.setDuration(600)
            anim.setStartValue(self._value)
            anim.setEndValue(float(value))
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        else:
            self._set(float(value))

    def text(self) -> str:
        return self._text

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        bar = QRectF(r.left() + 1, r.bottom() - s(13), r.width() - 2, s(12))
        p.fillRect(bar, QColor(0, 0, 0, 100))
        ratio = max(0.0, min(1.0, self._value / self._maximum))
        if ratio > 0:
            fill = QRectF(bar.left(), bar.top(), bar.width() * ratio, bar.height())
            for grow, a in ((s(6), 0.10), (s(3), 0.22)):
                p.fillRect(fill.adjusted(0, -grow / 2, grow / 2, grow / 2), _alpha(tk.accent, a))
            g = QLinearGradient(fill.topLeft(), fill.topRight())
            g.setColorAt(0, QColor(tk.dark))
            g.setColorAt(0.6, QColor(tk.accent))
            g.setColorAt(1, QColor(tk.ice))
            p.fillRect(fill, QBrush(g))
        p.setPen(QPen(QColor(tk.border), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(bar)
        p.setPen(QColor(tk.text_muted))
        f = QFont()
        f.setPixelSize(s(11))
        p.setFont(f)
        p.drawText(QRectF(r.left(), r.top(), r.width() - s(6), bar.top() - r.top() - 2),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, self._text)
        p.end()


# ------------------------------------------------------------------ atributos
class AttributeIcon(QWidget):
    """Caixinha com o ícone do atributo e a sigla (como no modelo A3)."""

    def __init__(self, code: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="attributeIcon")
        self.abbr, self._svg = ATTRIBUTE_ICONS.get(code, (code[:3].upper(), "<circle cx='10' cy='10' r='6'/>"))
        self._renderer: QSvgRenderer | None = None
        self._color = ""
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(66), s(26))

    def _icon(self, color: str) -> QSvgRenderer:
        if self._renderer is None or color != self._color:
            svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'><g fill='none' stroke='{color}' "
                   f"stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'>{self._svg}</g></svg>")
            self._renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")), self)
            self._color = color
        return self._renderer

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(tk.border), 1))
        p.setBrush(_alpha(tk.accent, 0.05))
        p.drawRect(r)
        icon = QRectF(r.left() + s(5), r.center().y() - s(8), s(16), s(16))
        p.setPen(Qt.PenStyle.NoPen)
        for grow, a in ((s(3), 0.18),):
            p.setBrush(_alpha(tk.accent, a))
            p.drawEllipse(icon.adjusted(-grow, -grow, grow, grow))
        self._icon(tk.ice).render(p, icon)
        p.setPen(QColor(tk.accent))
        p.setFont(heading_font(12))
        p.drawText(QRectF(icon.right() + s(4), r.top(), r.right() - icon.right() - s(4), r.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.abbr)
        p.end()


class AttributeRow(QWidget):
    """[ícone SIGLA]  Nome ............ 34  +1"""

    def __init__(self, code: str, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="attributeRow")
        self.code = code
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 3, 0, 3)
        row.setSpacing(10)
        self.icon = AttributeIcon(code)
        self.name = QLabel(name, objectName="attrName")
        self.value = QLabel("—", objectName="attrValue")
        self.delta = QLabel("", objectName="attrDelta")
        self.delta.setMinimumWidth(s(30))
        self.delta.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.icon)
        row.addWidget(self.name, 1)
        row.addWidget(self.value)
        row.addWidget(self.delta)

    def set_value(self, value: int, delta: int = 0, tooltip: str = "") -> None:
        self.value.setText(str(value))
        self.delta.setText(f"+{delta}" if delta > 0 else "")
        self.setToolTip(tooltip)

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        p = QPainter(self)
        p.fillRect(QRectF(0, self.height() - 1, self.width(), 1), _alpha(current_tokens().accent, 0.12))
        p.end()


# ------------------------------------------------------------------ equipamentos
SLOT_GLYPHS = {"title": "♜", "badge": "✦", "frame": "▣", "theme": "◈"}


class SlotBox(QWidget):
    """Espaço de equipamento: símbolo dourado + nome (ou "＋ vazio")."""

    def __init__(self, slot: str, caption: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="slotBox")
        self.slot = slot
        self.caption = caption
        self.item = ""
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_item(self, name: str | None) -> None:
        self.item = name or ""
        self.setToolTip(f"{self.caption}: {self.item}" if self.item else f"{self.caption}: vazio")
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(84), s(84))

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(tk.border), 1))
        p.setBrush(_alpha(tk.accent, 0.05))
        p.drawRect(r)
        empty = not self.item
        glyph_rect = QRectF(r.left(), r.top() + s(6), r.width(), r.height() * 0.42)
        if empty:
            p.setPen(QColor(tk.border))
            p.setFont(heading_font(24))
            p.drawText(glyph_rect, Qt.AlignmentFlag.AlignCenter, "＋")
        else:
            f = QFont("Segoe UI Symbol")
            f.setPixelSize(s(26))
            _glow_text(p, glyph_rect, SLOT_GLYPHS.get(self.slot, "◆"), f, QColor(tk.gold), QColor(tk.gold), s(6))
        p.setPen(QColor(tk.text_muted))
        f = QFont()
        f.setPixelSize(s(9.5))
        p.setFont(f)
        label = self.item or "vazio"
        text_rect = QRectF(r.left() + s(4), glyph_rect.bottom() + 2, r.width() - s(8), r.bottom() - glyph_rect.bottom() - 4)
        p.drawText(text_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
                   p.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, int(text_rect.width() * 2)))
        p.end()


# ------------------------------------------------------------------ missões e portais
class QuestRow(QWidget):
    """Estudar 1 módulo ............ [1/1]   (verde quando concluída)"""

    def __init__(self, title: str, done: int, total: int, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="questRow")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 6, 0, 6)
        self.complete = total > 0 and done >= total
        self.title = QLabel(title, objectName="questTitleDone" if self.complete else "questTitle")
        self.title.setWordWrap(True)
        self.count = QLabel(f"[{done}/{total}]", objectName="questCountDone" if self.complete else "questCount")
        row.addWidget(self.title, 1)
        row.addWidget(self.count, 0, Qt.AlignmentFlag.AlignTop)

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        p = QPainter(self)
        p.setPen(QPen(_alpha(current_tokens().accent, 0.14), 1, Qt.PenStyle.DashLine))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)
        p.end()


class GateCircle(QWidget):
    def __init__(self, rank: str, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="gateCircle")
        self.rank = rank
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(42), s(42))

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        color = QColor(rank_color(self.rank))
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(s(3), s(3), -s(3), -s(3))
        p.setPen(Qt.PenStyle.NoPen)
        for grow, a in ((s(3), 0.12), (s(1.5), 0.25)):
            p.setBrush(_alpha(color, a))
            p.drawEllipse(r.adjusted(-grow, -grow, grow, grow))
        p.setBrush(_alpha(color, 0.10))
        p.setPen(QPen(color, 2))
        p.drawEllipse(r)
        p.setPen(QColor("#ffffff"))
        p.setFont(heading_font(16))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.rank)
        p.end()


class GateRow(QWidget):
    """(E)  Laboratório: Joins entre tabelas / Revisão vencida · SQL          [ENTRAR]"""

    entered = Signal()

    def __init__(self, rank: str, title: str, subtitle: str, button: str = "ENTRAR",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="gateRow")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 6, 0, 6)
        row.setSpacing(12)
        self.circle = GateCircle(rank)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.title = QLabel(title, objectName="gateTitle")
        self.subtitle = QLabel(subtitle, objectName="gateSubtitle")
        self.title.setWordWrap(True)
        self.subtitle.setWordWrap(True)
        texts.addWidget(self.title)
        texts.addWidget(self.subtitle)
        self.button = QPushButton(button, objectName="gateGo")
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.clicked.connect(self.entered)
        row.addWidget(self.circle)
        row.addLayout(texts, 1)
        row.addWidget(self.button)

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        p = QPainter(self)
        p.fillRect(QRectF(0, self.height() - 1, self.width(), 1), _alpha(current_tokens().accent, 0.08))
        p.end()


class RewardTag(QLabel):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent, objectName="rewardTag")


def clear_layout(layout) -> None:  # noqa: ANN001
    """Remove (e apaga) todos os itens de um layout."""
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.hide()
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


SCALED_WIDGETS = (RankHex, LevelNumber, XpBar, AttributeIcon, SlotBox, GateCircle)


def rescale(root: QWidget) -> None:
    """Depois de mudar o zoom: os desenhos recalculam o tamanho (os textos já seguem o QSS)."""
    for cls in SCALED_WIDGETS:
        for w in root.findChildren(cls):
            w.updateGeometry()
            w.update()
    for row in root.findChildren(AttributeRow):
        row.delta.setMinimumWidth(s(30))


# ------------------------------------------------------------------ v0.8.0 — peças das outras telas
def paint_rank_circle(p: QPainter, rect: QRectF, rank: str, dim: bool = False) -> None:
    """Círculo do rank (o mesmo dos portais), para listas e cartões desenhados por delegados."""
    color = QColor(rank_color(rank))
    if dim:
        color.setAlphaF(0.55)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    for grow, a in ((rect.width() * 0.08, 0.12), (rect.width() * 0.04, 0.25)):
        p.setBrush(_alpha(color, a * color.alphaF()))
        p.drawEllipse(rect.adjusted(-grow, -grow, grow, grow))
    p.setBrush(_alpha(color, 0.10))
    p.setPen(QPen(color, max(1.5, rect.width() / 19)))
    p.drawEllipse(rect)
    p.setPen(QColor(255, 255, 255, 140 if dim else 255))
    f = QFont(HEADING)
    f.setPixelSize(max(8, round(rect.height() * 0.42)))
    p.setFont(f)
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, rank)
    p.restore()


def paint_chip(p: QPainter, rect: QRectF, text: str, color: str | QColor, filled: float = 0.0) -> None:
    """Etiqueta com contorno (DIÁRIA, REVISÃO VENCIDA…)."""
    c = QColor(color)
    p.save()
    p.setPen(QPen(c, 1))
    p.setBrush(_alpha(c, filled) if filled else Qt.BrushStyle.NoBrush)
    p.drawRect(rect.adjusted(0.5, 0.5, -0.5, -0.5))
    f = QFont(HEADING)
    f.setPixelSize(s(10.5))
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, s(1.5))
    p.setFont(f)
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight,
                                                                           int(rect.width() - 4)))
    p.restore()


class Chips(QWidget):
    """Filtros em "chips": botões exclusivos; `changed` emite a chave escolhida."""

    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="chips")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 4)
        row.setSpacing(8)
        self.buttons: dict[str, QPushButton] = {}
        for key, label in options:
            b = QPushButton(label, objectName="chip")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, k=key: self.set_current(k, emit=True))
            row.addWidget(b)
            self.buttons[key] = b
        row.addStretch(1)
        self._current = options[0][0] if options else ""
        self.set_current(self._current)

    def current(self) -> str:
        return self._current

    def set_current(self, key: str, emit: bool = False) -> None:
        if key not in self.buttons:
            return
        self._current = key
        for k, b in self.buttons.items():
            b.setChecked(k == key)
        if emit:
            self.changed.emit(key)

    def set_label(self, key: str, label: str) -> None:
        if key in self.buttons:
            self.buttons[key].setText(label)


class StagePath(QWidget):
    """Caminho de etapas da dungeon: ①—②—③—(④)—★ (verde = feita, destaque = atual, vermelho = chefe)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="stagePath")
        self._total = 0
        self._done: frozenset[int] = frozenset()
        self._boss = False
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_stages(self, total: int, done: frozenset[int] | set[int], boss: bool = True) -> None:
        self._total, self._done, self._boss = total, frozenset(done), boss
        self.setVisible(total > 0)
        self.update()

    def stages(self) -> tuple[int, int]:
        return len(self._done), self._total

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(s(300), s(52))

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802, ARG002
        if self._total <= 0:
            return
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n = self._total + (1 if self._boss else 0)
        d = s(34)
        y = self.height() / 2
        span = max(1.0, self.width() - d - s(8))
        xs = [s(4) + d / 2 + span * i / max(1, n - 1) for i in range(n)]
        current = next((i for i in range(self._total) if i not in self._done), None)
        for i in range(n - 1):
            ok = i in self._done and (i + 1 in self._done or i + 1 == current)
            p.setPen(QPen(QColor(tk.success if ok else tk.border), 2))
            p.drawLine(QPointF(xs[i] + d / 2, y), QPointF(xs[i + 1] - d / 2, y))
        for i, x in enumerate(xs):
            boss = self._boss and i == n - 1
            size = d * (1.2 if boss else 1)
            r = QRectF(x - size / 2, y - size / 2, size, size)
            if boss:
                color, text = QColor(tk.danger), "★"
            elif i in self._done:
                color, text = QColor(tk.success), str(i + 1)
            elif i == current:
                color, text = QColor(tk.accent), str(i + 1)
            else:
                color, text = QColor(tk.border), str(i + 1)
            lit = boss or i in self._done or i == current
            p.setPen(Qt.PenStyle.NoPen)
            if lit:
                p.setBrush(_alpha(color, 0.18))
                p.drawEllipse(r.adjusted(-s(4), -s(4), s(4), s(4)))
            p.setBrush(QColor(0, 0, 0, 110))
            p.setPen(QPen(color, 2))
            p.drawEllipse(r)
            p.setPen(QColor("#ffffff") if i == current else color)
            p.setFont(heading_font(13))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
        p.end()


def window_with(title: str, *widgets: QWidget, stretch_last: bool = True) -> RpgWindow:
    """Janela RPG contendo os widgets dados (o último estica)."""
    win = RpgWindow(title)
    for i, w in enumerate(widgets):
        win.body.addWidget(w, 1 if stretch_last and i == len(widgets) - 1 else 0)
    return win


def bare_page(widget: QWidget) -> QHBoxLayout:
    """Raiz de uma página sem moldura externa: janelas lado a lado (como no modelo)."""
    root = QHBoxLayout(widget)
    root.setContentsMargins(18, 14, 18, 14)
    root.setSpacing(20)
    return root
