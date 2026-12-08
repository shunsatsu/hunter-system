"""Moldura visual da v0.6.0 (estilo A3): fundo animado, barra de título própria, painéis chanfrados
com contorno animado e o mesmo visual nos diálogos.

Desempenho:
- um único relógio (`AnimationClock`) move tudo, a ~30 quadros por segundo, e só roda enquanto há
  algo visível para animar (janela minimizada ou "Reduzir efeitos" → parado);
- os contornos pedem redesenho só da faixa da borda, não do painel inteiro.
"""

from __future__ import annotations

import math
import time
import weakref
from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QRegion,
)
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QPushButton, QWidget
from shiboken6 import isValid

from hunter_system.ui.effects import make_effect
from hunter_system.ui.theme import Tokens, current_tokens

FPS = 30
CHAMFER = 14
RESIZE_MARGIN = 6
TITLE_BAR_HEIGHT = 34
# ícones das legendas de janela do Windows 10/11 (fonte Segoe Fluent Icons / Segoe MDL2 Assets)
GLYPH_MIN, GLYPH_MAX, GLYPH_RESTORE, GLYPH_CLOSE = "\ue921", "\ue922", "\ue923", "\ue8bb"


# ------------------------------------------------------------------ relógio único
class AnimationClock(QObject):
    """Chama os inscritos a cada quadro com (t, dt). Para sozinho quando ninguém precisa."""

    def __init__(self) -> None:
        super().__init__()
        self._timer = QTimer(self)
        self._timer.setInterval(round(1000 / FPS))
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._subs: dict[int, tuple[weakref.ref, Callable[[], bool]]] = {}
        self._t0 = time.perf_counter()
        self._last = self._t0
        self.enabled = True

    def now(self) -> float:
        return time.perf_counter() - self._t0

    def subscribe(self, owner: QObject, active: Callable[[], bool]) -> None:
        """`owner.on_frame(t, dt)` é chamado enquanto `active()` for verdadeiro."""
        self._subs[id(owner)] = (weakref.ref(owner), active)
        self.wake()

    def unsubscribe(self, owner: QObject) -> None:
        self._subs.pop(id(owner), None)

    def wake(self) -> None:
        if self.enabled and not self._timer.isActive() and self._subs:
            self._last = time.perf_counter()
            self._timer.start()

    def _tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        t = now - self._t0
        busy = False
        for key, (ref, active) in list(self._subs.items()):
            owner = ref()
            if owner is None or not isValid(owner):
                self._subs.pop(key, None)
                continue
            try:
                if active():
                    busy = True
                    owner.on_frame(t, dt)
            except RuntimeError:  # objeto Qt já destruído
                self._subs.pop(key, None)
        if not busy or not self.enabled:
            self._timer.stop()


_CLOCK: AnimationClock | None = None


def clock() -> AnimationClock:
    global _CLOCK
    if _CLOCK is None:
        _CLOCK = AnimationClock()
    return _CLOCK


def _on_screen(w: QWidget) -> bool:
    win = w.window()
    return w.isVisible() and not win.isMinimized()


# ------------------------------------------------------------------ geometria e contornos
def octagon(rect: QRectF, c: float = CHAMFER, inset: float = 0.0) -> QPainterPath:
    r = rect.adjusted(inset, inset, -inset, -inset)
    x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
    p = QPainterPath(QPointF(x0 + c, y0))
    for x, y in ((x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)):
        p.lineTo(x, y)
    p.closeSubpath()
    return p


def _a(color: str | QColor, alpha: float) -> QColor:
    c = QColor(color)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def paint_panel(p: QPainter, rect: QRectF, tk: Tokens, opacity: float = 0.78, header: int = 0) -> None:
    """Fundo do painel: gradiente translúcido + linha luminosa abaixo do título."""
    path = octagon(rect)
    g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    g.setColorAt(0, _a(tk.panel, opacity * 0.9))
    g.setColorAt(1, _a(tk.panel2, opacity))
    p.fillPath(path, QBrush(g))
    if header:
        y = rect.top() + header
        line = QLinearGradient(rect.left() + 10, y, rect.right() - 10, y)
        line.setColorAt(0, _a(tk.accent, 0))
        line.setColorAt(0.2, _a(tk.accent, 0.7))
        line.setColorAt(0.5, _a(tk.ice, 0.7))
        line.setColorAt(0.8, _a(tk.accent, 0.7))
        line.setColorAt(1, _a(tk.accent, 0))
        p.fillRect(QRectF(rect.left() + 10, y, rect.width() - 20, 1), QBrush(line))


def _stroke(p: QPainter, path: QPainterPath, color: QColor, width: float) -> None:
    p.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)


def _glow(p: QPainter, path: QPainterPath, color: QColor, width: float, blur: float, alpha: float = 1.0) -> None:
    for extra, a in ((blur * 1.4, 0.10), (blur * 0.7, 0.22)):
        _stroke(p, path, _a(color, a * alpha * color.alphaF()), width + extra)
    _stroke(p, path, _a(color, alpha * color.alphaF()), width)


def paint_border(p: QPainter, rect: QRectF, style: str, t: float, tk: Tokens, seed: float = 0.0) -> None:
    """Contorno animado. style: giro | respira | corrente | holo | static (sem animação)."""
    path = octagon(rect, inset=0.75)
    if style == "giro":
        g = QConicalGradient(rect.center(), -(t * 90 + seed * 57) % 360)  # uma volta a cada 4 s
        base = _a(tk.accent, 0.25)
        for pos, col in ((0.0, base), (0.05, base), (0.12, _a(tk.accent, 1)), (0.15, QColor("#ffffff")),
                         (0.18, _a(tk.ice, 1)), (0.30, base), (1.0, base)):
            g.setColorAt(pos, col)
        p.setPen(QPen(QBrush(g), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
    elif style == "respira":
        _stroke(p, path, _a(tk.accent, 0.3), 1)
        k = 0.35 + 0.65 * (0.5 - 0.5 * math.cos((t + seed) * 2 * math.pi / 3.4))
        _glow(p, path, _a(tk.accent, 1), 1.6, 12, k)
        _stroke(p, path, _a(tk.ice, k), 0.7)
    elif style == "corrente":
        _stroke(p, path, _a(tk.accent, 0.25), 1)
        total = path.length()
        per = max(2, round((rect.width() + rect.height()) * 2 / 500))
        for j in range(per):
            head = (t * 150 + j * total / per + seed * 97) % total
            for size, width, alpha, col in ((90, 1.6, 0.25, tk.accent), (40, 2.2, 0.6, tk.accent), (11, 2.6, 1.0, "#ffffff")):
                seg = _sub_path(path, total, head - size, head)
                _glow(p, seg, _a(col, alpha), width, 5)
    elif style == "holo":
        n = math.sin((t + seed) * 37) * math.sin((t + seed) * 13.7)
        op = 0.45 if n > 0.93 else 0.88 + 0.12 * math.sin((t + seed) * 9)
        outer = octagon(rect, inset=0.5)  # contorno pontilhado externo
        pen = QPen(_a(tk.accent, 0.35 * op), 1, Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([2, 5])
        p.setPen(pen)
        p.drawPath(outer)
        _glow(p, octagon(rect, inset=4.75), _a(tk.accent, 1), 1.3, 5, op)
    else:  # static
        _stroke(p, path, _a(tk.accent, 0.45), 1)


def _sub_path(path: QPainterPath, total: float, a: float, b: float) -> QPainterPath:
    """Trecho do contorno entre os comprimentos a e b (dando a volta se preciso)."""
    out = QPainterPath()
    steps = max(2, int((b - a) / 4))
    for i in range(steps + 1):
        s = (a + (b - a) * i / steps) % total
        pt = path.pointAtPercent(path.percentAtLength(s))
        if i == 0:
            out.moveTo(pt)
        else:
            out.lineTo(pt)
    return out


def holo_scan(p: QPainter, rect: QRectF, t: float, tk: Tokens, seed: float = 0.0) -> QRectF | None:
    """Faixa de varredura do "Holograma" (desce a cada 3,6 s). Devolve onde desenhou."""
    q = ((t + seed) % 3.6) / 3.6
    if q > 0.7:
        return None
    y = rect.top() - 80 + (rect.height() * 1.1 + 80) * q / 0.7
    band = QRectF(rect.left(), y, rect.width(), 70)
    g = QLinearGradient(band.topLeft(), band.bottomLeft())
    g.setColorAt(0, _a(tk.accent, 0))
    g.setColorAt(0.7, _a(tk.accent, 0.10))
    g.setColorAt(0.96, _a(tk.ice, 0.28))
    g.setColorAt(1, _a(tk.ice, 0))
    p.save()
    p.setClipPath(octagon(rect))
    p.fillRect(band, QBrush(g))
    p.restore()
    return band


def ring_region(rect: QRect, width: int = 8) -> QRegion:
    return QRegion(rect).subtracted(QRegion(rect.adjusted(width, width, -width, -width)))


# ------------------------------------------------------------------ fundo animado
class BackgroundWidget(QWidget):
    """Widget raiz da janela: pinta a cor de fundo e o efeito (Veios / Descargas) por trás de tudo."""

    def __init__(self, parent: QWidget | None = None, object_name: str = "root") -> None:
        super().__init__(parent, objectName=object_name)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self._kind = "veias"
        self._accent = "#4cc3ff"
        self._bg = QColor("#020409")
        self._animate = True
        self._fx = None
        self._t = 0.0
        self._dt = 0.0
        self._frame_no = 0
        # Widget grande e cheio de conteúdo (o painel central): atrás dele o fundo é atualizado em
        # quadros alternados, porque redesenhar ali obriga a redesenhar o conteúdo todo.
        self.quiet: QWidget | None = None
        clock().subscribe(self, self._active)

    def configure(self, kind: str, tk: Tokens, animate: bool) -> None:
        changed = kind != self._kind or tk.accent != self._accent
        self._kind, self._accent, self._bg, self._animate = kind, tk.accent, QColor(tk.bg), animate
        if changed:
            self._fx = None
        self.update()
        clock().wake()

    def _active(self) -> bool:
        return self._animate and _on_screen(self)

    def on_frame(self, t: float, dt: float) -> None:
        self._t, self._dt = t, self._dt + dt
        self._frame_no += 1
        quiet = self.quiet
        if quiet is not None and quiet.isVisible() and self._frame_no % 2:
            area = QRect(quiet.mapTo(self, QPoint(0, 0)), quiet.size())
            self.update(QRegion(self.rect()).subtracted(QRegion(area)))
        else:
            self.update()

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802
        self._fx = None
        super().resizeEvent(event)

    def showEvent(self, event) -> None:  # noqa: ANN001, N802
        clock().wake()
        super().showEvent(event)

    def changeEvent(self, event) -> None:  # noqa: ANN001, N802
        if event.type() == QEvent.Type.WindowStateChange:
            clock().wake()
        super().changeEvent(event)

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802
        p = QPainter(self)
        p.fillRect(event.rect(), self._bg)
        if self.width() < 50 or self.height() < 50:
            return
        if self._fx is None:
            self._fx = make_effect(self._kind, self._accent)
            self._fx.build(self.width(), self.height())
            self._dt = 0.0
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._fx.frame(p, self._t if self._animate else 4.0, self._dt)
        self._dt = 0.0
        p.end()


# ------------------------------------------------------------------ barra de título
class TitleBar(QWidget):
    """Barra própria: arrastar move a janela; duplo clique maximiza; botões minimizar/maximizar/fechar."""

    def __init__(self, window: QWidget, title: str, maximizable: bool = True, minimizable: bool = True) -> None:
        super().__init__(window, objectName="titleBar")
        self._window = window
        self.setFixedHeight(TITLE_BAR_HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 0, 0)
        row.setSpacing(0)
        self.text = QLabel(title.upper(), objectName="titleText")
        row.addWidget(self.text)
        row.addStretch(1)
        self.min_btn = self.max_btn = None
        if minimizable:
            self.min_btn = self._button(GLYPH_MIN, "winButton", window.showMinimized)
            row.addWidget(self.min_btn)
        if maximizable:
            self.max_btn = self._button(GLYPH_MAX, "winButton", self.toggle_maximized)
            row.addWidget(self.max_btn)
        self.close_btn = self._button(GLYPH_CLOSE, "winClose", window.close)
        row.addWidget(self.close_btn)
        self._maximizable = maximizable

    def _button(self, text: str, name: str, slot) -> QPushButton:  # noqa: ANN001
        b = QPushButton(text, objectName=name)
        b.setFixedSize(46, TITLE_BAR_HEIGHT)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(slot)
        return b

    def set_title(self, title: str) -> None:
        self.text.setText(title.upper())

    def toggle_maximized(self) -> None:
        if not self._maximizable:
            return
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

    def sync(self) -> None:
        if self.max_btn is not None:
            self.max_btn.setText(GLYPH_RESTORE if self._window.isMaximized() else GLYPH_MAX)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._drag = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        drag = getattr(self, "_drag", None)
        if drag is not None and event.buttons() & Qt.MouseButton.LeftButton and not self._window.isMaximized():
            self._window.move(event.globalPosition().toPoint() - drag)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_maximized()
        super().mouseDoubleClickEvent(event)


def edges_at(widget: QWidget, pos: QPoint, margin: int = RESIZE_MARGIN) -> Qt.Edge:
    edges = Qt.Edge(0)
    if pos.x() < margin:
        edges |= Qt.Edge.LeftEdge
    elif pos.x() >= widget.width() - margin:
        edges |= Qt.Edge.RightEdge
    if pos.y() < margin:
        edges |= Qt.Edge.TopEdge
    elif pos.y() >= widget.height() - margin:
        edges |= Qt.Edge.BottomEdge
    return edges


def cursor_for(edges: Qt.Edge) -> Qt.CursorShape | None:
    left, right = bool(edges & Qt.Edge.LeftEdge), bool(edges & Qt.Edge.RightEdge)
    top, bottom = bool(edges & Qt.Edge.TopEdge), bool(edges & Qt.Edge.BottomEdge)
    if (left and top) or (right and bottom):
        return Qt.CursorShape.SizeFDiagCursor
    if (right and top) or (left and bottom):
        return Qt.CursorShape.SizeBDiagCursor
    if left or right:
        return Qt.CursorShape.SizeHorCursor
    if top or bottom:
        return Qt.CursorShape.SizeVerCursor
    return None


def start_resize(widget: QWidget, edges: Qt.Edge) -> bool:
    handle = widget.windowHandle()
    return bool(edges) and handle is not None and handle.startSystemResize(edges)


# ------------------------------------------------------------------ painel com contorno animado
class SystemFrame(QWidget):
    """Painel chanfrado com título "NOME" no topo e contorno animado; envolve o conteúdo."""

    HEADER = 34

    def __init__(self, content: QWidget, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent, objectName="systemFrame")
        self.content = content
        self.title = QLabel(objectName="frameTitle")
        self.title.setParent(self)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content.setParent(self)
        self._style = "giro"
        self._animate = True
        self._reduce = False
        self._t = 0.0
        self._scan: QRectF | None = None
        self._seed = (id(self) % 1000) / 100
        self._bare = False  # v0.8.0: sem painel nem título (a página desenha as próprias janelas)
        self.set_title(title)
        clock().subscribe(self, self._active)

    def set_bare(self, bare: bool) -> None:
        if bare == self._bare:
            return
        self._bare = bare
        self.title.setVisible(not bare)
        self._layout_content()
        self.update()

    def set_title(self, title: str) -> None:
        self.title.setText(title.upper() if title else "")

    def configure(self, style: str, animate: bool, reduce: bool) -> None:
        self._style, self._animate, self._reduce = style, animate, reduce
        self.update()
        clock().wake()

    def _active(self) -> bool:
        return self._animate and not self._reduce and not self._bare and _on_screen(self)

    def _layout_content(self) -> None:
        r = self.rect()
        self.title.setGeometry(0, 6, r.width(), self.HEADER - 10)
        self.content.setGeometry(r if self._bare else r.adjusted(16, self.HEADER + 8, -16, -14))

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802
        self._layout_content()
        super().resizeEvent(event)

    def showEvent(self, event) -> None:  # noqa: ANN001, N802
        clock().wake()
        super().showEvent(event)

    def on_frame(self, t: float, dt: float) -> None:  # noqa: ARG002
        self._t = t
        region = ring_region(self.rect(), 9)
        if self._style == "holo":
            if self._scan is not None:
                region = region.united(self._scan.toAlignedRect())
            self._scan = self._next_scan()
            if self._scan is not None:
                region = region.united(self._scan.toAlignedRect())
        self.update(region)

    def _next_scan(self) -> QRectF | None:
        q = ((self._t + self._seed) % 3.6) / 3.6
        if q > 0.7:
            return None
        r = QRectF(self.rect())
        y = r.top() - 80 + (r.height() * 1.1 + 80) * q / 0.7
        return QRectF(r.left(), y, r.width(), 70)

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802
        if self._bare:
            return
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        paint_panel(p, r, tk, 0.86 if self._reduce else 0.74, self.HEADER)
        style = self._style if self._animate and not self._reduce else "static"
        if style == "holo":
            holo_scan(p, r, self._t, tk, self._seed)
        paint_border(p, r, style, self._t, tk, self._seed)
        p.end()


# ------------------------------------------------------------------ diálogos no mesmo estilo
class DialogChrome(QObject):
    """Filtro da aplicação: todo QDialog ganha moldura própria (sem a borda do Windows), barra de
    título com fechar, painel chanfrado e o mesmo contorno animado das telas."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.style = "giro"
        self.animate = True
        self.reduce = False
        self._dialogs: weakref.WeakSet[QDialog] = weakref.WeakSet()
        self._t = 0.0
        clock().subscribe(self, self._active)

    def _live(self) -> list[QDialog]:
        """Diálogos ainda existentes (o objeto C++ pode já ter sido apagado)."""
        alive = []
        for d in list(self._dialogs):
            if isValid(d):
                alive.append(d)
            else:
                self._dialogs.discard(d)
        return alive

    def configure(self, style: str, animate: bool, reduce: bool) -> None:
        self.style, self.animate, self.reduce = style, animate, reduce
        for d in self._live():
            d.update()
        clock().wake()

    def _active(self) -> bool:
        return self.animate and not self.reduce and any(_on_screen(d) for d in self._live())

    def on_frame(self, t: float, dt: float) -> None:  # noqa: ARG002
        self._t = t
        for d in self._live():
            if _on_screen(d):
                d.update(ring_region(d.rect(), 9))

    def adopt(self, dialog: QDialog) -> None:
        if dialog.property("systemFrame") or not dialog.isWindow():
            return
        dialog.setProperty("systemFrame", True)
        flags = dialog.windowFlags()
        dialog.setWindowFlags(flags | Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        m = dialog.contentsMargins()
        dialog.setContentsMargins(m.left() + 10, m.top() + TITLE_BAR_HEIGHT + 6, m.right() + 10, m.bottom() + 10)
        bar = TitleBar(dialog, dialog.windowTitle(), maximizable=False, minimizable=False)
        bar.setObjectName("titleBar")
        dialog.setProperty("_titleBar", True)
        dialog.windowTitleChanged.connect(bar.set_title)
        dialog.setMouseTracking(True)
        self._dialogs.add(dialog)
        dialog.installEventFilter(self)
        dialog._system_title_bar = bar  # type: ignore[attr-defined]  # mantém referência

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.Polish and isinstance(obj, QDialog) and obj.isWindow() and not obj.isVisible():
            self.adopt(obj)
            return False
        if not isinstance(obj, QDialog) or obj not in self._dialogs:
            return False
        if kind == QEvent.Type.Resize:
            bar = getattr(obj, "_system_title_bar", None)
            if bar is not None:
                bar.setGeometry(1, 1, obj.width() - 2, TITLE_BAR_HEIGHT)
                bar.raise_()
        elif kind == QEvent.Type.Show:
            clock().wake()
        elif kind == QEvent.Type.Paint:
            tk = current_tokens()
            p = QPainter(obj)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(obj.rect()).adjusted(1, 1, -1, -1)
            paint_panel(p, r, tk, 0.97, TITLE_BAR_HEIGHT + 1)
            style = self.style if self.animate and not self.reduce else "static"
            paint_border(p, r, style, self._t, tk, (id(obj) % 1000) / 100)
            p.end()
        elif kind == QEvent.Type.MouseMove and isinstance(event, QMouseEvent):
            shape = cursor_for(edges_at(obj, event.position().toPoint()))
            if shape is None:
                obj.unsetCursor()
            else:
                obj.setCursor(shape)
        elif kind == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            if event.button() == Qt.MouseButton.LeftButton and start_resize(obj, edges_at(obj, event.position().toPoint())):
                return True
        return False


def install_dialog_chrome(app: QApplication) -> DialogChrome:
    """Instala o filtro uma única vez por aplicação (chamadas seguintes devolvem o mesmo)."""
    chrome = app.findChild(DialogChrome)
    if chrome is None:
        chrome = DialogChrome(app)
        app.installEventFilter(chrome)
    return chrome


__all__ = [
    "AnimationClock", "BackgroundWidget", "DialogChrome", "SystemFrame", "TitleBar", "clock", "cursor_for",
    "edges_at", "install_dialog_chrome", "octagon", "paint_border", "paint_panel", "start_resize",
]
