"""Apresentação das notificações (Fase 5).

- SystemOverlay: "Aviso do Sistema" no estilo A3 (v0.6.0), por cima da janela (não modal).
  Abre a partir de uma linha de luz e digita o texto; some sozinho alguns segundos depois de
  terminar, com clique ou Esc; vários avisos entram em fila.
- ToastHost: avisos discretos empilhados no canto inferior direito (até 3 visíveis).

Com animações desligadas tudo aparece/some na hora; com "reduzir efeitos" a opacidade e o
brilho ficam desligados. Nada aqui toca no banco.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

MAX_TOASTS = 3


@dataclass(frozen=True)
class Presentation:
    icon: str
    title: str
    lines: tuple[str, ...]
    color: str
    seconds: float


@dataclass(frozen=True)
class Motion:
    animate: bool = True
    reduce_effects: bool = False


def _fade(widget: QWidget, start: float, end: float, ms: int, on_done=None) -> QPropertyAnimation:  # noqa: ANN001
    effect = widget.graphicsEffect()
    if not isinstance(effect, QGraphicsOpacityEffect):
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(ms)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    if on_done is not None:
        anim.finished.connect(on_done)
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
    return anim


class _ParentWatcher(QObject):
    def __init__(self, parent: QWidget, callback) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._callback = callback
        parent.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: ANN001, N802
        if event.type() == QEvent.Type.Resize:
            self._callback()
        return False


# Linha do tempo da abertura do aviso (segundos), igual ao esboço A3-aviso aprovado.
BEAM_END = 0.35  # linha de luz atravessa o centro
RAILS = (0.24, 0.46)  # a linha vira as duas barras
OPEN = (0.50, 0.96)  # barras se afastam e abrem a janela
HOLD = 0.90  # janela aberta e vazia (só o fundo se move)
ICON_IN = 0.25
TYPE_START = OPEN[1] + HOLD + 0.18
CHAR_S, SPACE_S = 0.030, 0.016
GAP_AFTER_HEADER, GAP_AFTER_PART = 0.22, 0.12
CURSOR = "▌"


def _ease_out(q: float) -> float:
    q = max(0.0, min(1.0, q))
    return 1 - (1 - q) ** 4


def _phase(t: float, a: float, b: float) -> float:
    return max(0.0, min(1.0, (t - a) / (b - a)))


def type_plan(parts: list[str]) -> tuple[list[tuple[float, int, int]], float]:
    """Quando cada letra aparece: [(tempo, parte, letras visíveis)], e o tempo em que a digitação termina.
    Usado pelo aviso e pelo som da digitação (que fica alinhado às letras)."""
    plan: list[tuple[float, int, int]] = []
    t = TYPE_START
    for i, text in enumerate(parts):
        for n, ch in enumerate(text, start=1):
            t += SPACE_S if ch.isspace() else CHAR_S
            plan.append((t, i, n))
        t += GAP_AFTER_HEADER if i == 0 else GAP_AFTER_PART
    return plan, t


def typing_ticks(parts: list[str]) -> list[float]:
    """Instantes (s) das letras que fazem som (espaços e quebras de linha ficam em silêncio)."""
    plan, _end = type_plan(parts)
    return [t for t, i, n in plan if not parts[i][n - 1].isspace()]


class SystemOverlay(QWidget):
    """Aviso central do Sistema (estilo A3): cobre a janela com um véu escuro; abre a partir de uma
    linha de luz, as barras se afastam e o texto é digitado. Clique, Esc ou o tempo fecham."""

    dismissed = Signal()

    def __init__(self, parent: QWidget, header: str = "AVISO DO SISTEMA") -> None:
        super().__init__(parent, objectName="systemOverlay")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.panel = QWidget(self)
        lay = QVBoxLayout(self.panel)
        lay.setContentsMargins(46, 26, 46, 22)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addStretch(1)
        self.icon = QLabel(objectName="overlayIcon")
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon.setFixedSize(30, 34)
        self.header = QLabel(header, objectName="overlayHeader")
        self.header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.header.setMinimumWidth(270)
        head.addWidget(self.icon)
        head.addWidget(self.header)
        head.addStretch(1)
        lay.addLayout(head)
        lay.addSpacing(8)
        self.title = QLabel(objectName="overlayTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setWordWrap(True)
        lay.addWidget(self.title)
        self.body = QLabel(objectName="overlayBody")
        self.body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.body.setWordWrap(True)
        lay.addWidget(self.body)
        self.hint = QLabel(objectName="overlayHint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.hint)
        self._header_text = header
        self._queue: deque[tuple[Presentation, Motion]] = deque()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        self.current: Presentation | None = None
        self.shown_count = 0
        self._motion = Motion(False)
        self._t = 0.0
        self._t0 = 0.0
        self._fade_out: float | None = None
        self._parts: list[str] = []
        self._plan: list[tuple[float, int, int]] = []
        self._typed_end = 0.0
        self._accent = "#4cc3ff"
        _ParentWatcher(parent, self._place)
        from hunter_system.ui.chrome import clock

        clock().subscribe(self, self._animating)
        self.hide()

    # ------------------------------------------------------------ API
    def present(self, p: Presentation, motion: Motion, hint: str = "") -> None:
        self.hint.setText(hint.upper())
        if self.current is not None:
            self._queue.append((p, motion))
            return
        self._show(p, motion)

    def pending(self) -> int:
        return len(self._queue)

    def dismiss(self) -> None:
        if self.current is None or self._fade_out is not None:
            return
        self._timer.stop()
        if self._motion.animate and not self._motion.reduce_effects:
            self._fade_out = self._t
            return
        self._finish()

    def clear(self) -> None:
        self._queue.clear()
        self._timer.stop()
        self.current = None
        self._fade_out = None
        self.hide()

    # ------------------------------------------------------------ interno
    def _animated(self) -> bool:
        return self._motion.animate and not self._motion.reduce_effects

    def _animating(self) -> bool:
        return self.current is not None and self._animated() and self.isVisible()

    def _show(self, p: Presentation, motion: Motion) -> None:
        from hunter_system.ui.chrome import clock
        from hunter_system.ui.theme import current_tokens

        self.current = p
        self.shown_count += 1
        self._motion = motion
        self._fade_out = None
        self._accent = current_tokens().accent
        self.icon.setText(p.icon)
        self.icon.setStyleSheet("color: #03101f; font-weight: 700;")
        self._parts = [self._header_text, p.title.upper(), "\n".join(p.lines)]
        self._plan, self._typed_end = type_plan(self._parts)
        # mede com o texto completo e fixa a altura: a janela não "cresce" enquanto digita
        self._set_texts(self._parts, cursor=None)
        self.hint.setVisible(True)
        self._place()
        self.raise_()
        self.show()
        self.setFocus()
        if self._animated():
            self._set_texts(["", "", ""], cursor=None)
            self.hint.setVisible(False)
            self._t0 = self._t = clock().now()
            self._apply(0.0)
            clock().wake()
        else:
            self._timer.start(int(p.seconds * 1000))
        self.update()

    def _set_texts(self, parts: list[str], cursor: int | None) -> None:
        labels = (self.header, self.title, self.body)
        for i, (label, text) in enumerate(zip(labels, parts, strict=True)):
            label.setText(text + (CURSOR if cursor == i else ""))

    def _place(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.setGeometry(parent.rect())
        width = min(640, max(380, parent.width() - 200))
        self.panel.setFixedWidth(width)
        self.panel.setMinimumHeight(0)
        self.panel.setMaximumHeight(16777215)
        self.panel.adjustSize()
        height = self.panel.sizeHint().height()
        self.panel.setFixedHeight(height)
        self.panel.move((self.width() - width) // 2, max(40, (self.height() - height) // 2))

    def _apply(self, e: float) -> None:
        """Mostra o estado da abertura no instante e (segundos desde o início)."""
        icon_on = e >= TYPE_START - ICON_IN
        self.icon.setVisible(icon_on)
        shown = ["", "", ""]
        cursor = None
        for when, i, n in self._plan:
            if when > e:
                cursor = i
                break
            shown[i] = self._parts[i][:n]
            cursor = i
        if e >= self._typed_end:
            cursor = None
        self.header.setVisible(e >= TYPE_START - 0.1)
        self._set_texts(shown, cursor if e >= TYPE_START else None)
        done = e >= self._typed_end
        if done and not self.hint.isVisible():
            self.hint.setVisible(True)
            if self.current is not None and not self._timer.isActive():
                self._timer.start(int(self.current.seconds * 1000))

    def on_frame(self, t: float, dt: float) -> None:  # noqa: ARG002
        self._t = t
        if self._fade_out is not None:
            if t - self._fade_out >= 0.35:
                self._finish()
                return
        else:
            self._apply(t - self._t0)
        self.update()

    def _finish(self) -> None:
        self.hide()
        self.current = None
        self._fade_out = None
        self.dismissed.emit()
        if self._queue:
            self._show(*self._queue.popleft())

    # ------------------------------------------------------------ desenho
    def paintEvent(self, event) -> None:  # noqa: ANN001, N802
        from PySide6.QtCore import QPointF, QRectF
        from PySide6.QtGui import QBrush, QLinearGradient, QPainter, QPainterPath, QPen

        from hunter_system.ui.chrome import _a
        from hunter_system.ui.theme import current_tokens

        tk = current_tokens()
        animated = self._animated()
        e = (self._t - self._t0) if animated else 99.0
        fade = 1.0
        if self._fade_out is not None:
            fade = max(0.0, 1 - (self._t - self._fade_out) / 0.35)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(fade)
        p.fillRect(self.rect(), _a("#01040a", 0.82 if not self._motion.reduce_effects else 0.88))
        panel = QRectF(self.panel.geometry())
        cx, cy = panel.center().x(), panel.center().y()
        half = panel.height() / 2 + 12
        # 1) linha de luz
        if animated and e < BEAM_END:
            w = panel.width() * 1.18 * _ease_out(e / (BEAM_END * 0.8))
            a = 1.0 if e < BEAM_END * 0.8 else 1 - (e - BEAM_END * 0.8) / (BEAM_END * 0.2)
            g = QLinearGradient(cx - w / 2, cy, cx + w / 2, cy)
            g.setColorAt(0, _a(tk.accent, 0))
            g.setColorAt(0.5, _a("#ffffff", a))
            g.setColorAt(1, _a(tk.accent, 0))
            for extra, alpha in ((16, 0.12), (6, 0.3)):
                p.fillRect(QRectF(cx - w / 2, cy - extra / 2, w, extra), _a(tk.accent, alpha * a))
            p.fillRect(QRectF(cx - w / 2, cy - 1, w, 2), QBrush(g))
        # 2) barras: surgem no centro (escala) e se afastam abrindo o painel
        scale = _ease_out(_phase(e, *RAILS)) if animated else 1.0
        opening = _ease_out(_phase(e, *OPEN)) if animated else 1.0
        if scale <= 0:
            p.end()
            return
        offset = half * opening
        # painel aparece de dentro para fora
        if opening > 0:
            clip = QRectF(panel.left(), cy - (panel.height() / 2) * opening, panel.width(), panel.height() * opening)
            p.save()
            p.setClipRect(clip)
            g = QLinearGradient(panel.topLeft(), panel.bottomLeft())
            g.setColorAt(0, _a(tk.panel, 0.88))
            g.setColorAt(1, _a(tk.panel2, 0.93))
            p.fillRect(panel, QBrush(g))
            p.setPen(QPen(_a(tk.accent, 0.35), 1))
            p.drawRect(panel.adjusted(0.5, 0.5, -0.5, -0.5))
            for k in range(1, 6):  # brilho interno
                p.setPen(QPen(_a(tk.accent, 0.05), 1))
                p.drawRect(panel.adjusted(k * 4, k * 4, -k * 4, -k * 4))
            p.restore()
            # pilares laterais
            pill = opening
            for x in (panel.left() - 16, panel.right() + 13):
                r = QRectF(x, panel.top() + 12, 3, panel.height() - 24)
                gg = QLinearGradient(r.topLeft(), r.bottomLeft())
                gg.setColorAt(0, _a(tk.accent, pill))
                gg.setColorAt(0.28, _a(tk.accent, 0.18 * pill))
                gg.setColorAt(0.72, _a(tk.accent, 0.18 * pill))
                gg.setColorAt(1, _a(tk.accent, pill))
                p.fillRect(r.adjusted(-3, 0, 3, 0), _a(tk.accent, 0.10 * pill))
                p.fillRect(r, QBrush(gg))
        # barras (forma de seta dupla, como no esboço)
        rail_w = (panel.width() + 108) * scale
        for direction in (-1, 1):
            y = cy + direction * offset - 6
            r = QRectF(cx - rail_w / 2, y, rail_w, 12)
            path = QPainterPath(QPointF(r.left() + 12, r.top()))
            for x, yy in ((r.right() - 12, r.top()), (r.right(), r.center().y()), (r.right() - 12, r.bottom()),
                          (r.left() + 12, r.bottom()), (r.left(), r.center().y())):
                path.lineTo(x, yy)
            path.closeSubpath()
            for extra, alpha in ((14, 0.10), (6, 0.25)):
                p.setPen(QPen(_a(tk.accent, alpha), extra))
                p.drawPath(path)
            gg = QLinearGradient(r.topLeft(), r.bottomLeft())
            gg.setColorAt(0, QColor(tk.core))
            gg.setColorAt(0.35, QColor(tk.ice))
            gg.setColorAt(1, QColor(tk.dark))
            p.fillPath(path, QBrush(gg))
            # luz correndo pela barra
            run = ((self._t if animated else 0.0) / 2.8) % 1.0
            if direction == 1:
                run = 1 - run
            lx = r.left() + 12 + (r.width() - 24 + 110) * run - 110
            lg = QLinearGradient(lx, 0, lx + 110, 0)
            lg.setColorAt(0, _a("#ffffff", 0))
            lg.setColorAt(0.5, _a("#ffffff", 0.9))
            lg.setColorAt(1, _a("#ffffff", 0))
            p.save()
            p.setClipPath(path)
            p.fillRect(QRectF(lx, r.top() + 2, 110, 8), QBrush(lg))
            p.restore()
        # hexágono do ícone
        if self.icon.isVisible():
            ig = QRectF(self.icon.geometry()).translated(self.panel.pos())
            k = _ease_out(_phase(e, TYPE_START - ICON_IN, TYPE_START)) if animated else 1.0
            ig = QRectF(ig.center().x() - ig.width() / 2 * (0.4 + 0.6 * k), ig.center().y() - ig.height() / 2 * (0.4 + 0.6 * k),
                        ig.width() * (0.4 + 0.6 * k), ig.height() * (0.4 + 0.6 * k))
            hexa = QPainterPath(QPointF(ig.center().x(), ig.top()))
            for x, yy in ((ig.right(), ig.top() + ig.height() * 0.25), (ig.right(), ig.top() + ig.height() * 0.75),
                          (ig.center().x(), ig.bottom()), (ig.left(), ig.top() + ig.height() * 0.75),
                          (ig.left(), ig.top() + ig.height() * 0.25)):
                hexa.lineTo(x, yy)
            hexa.closeSubpath()
            col = self.current.color if self.current else tk.accent
            p.setPen(QPen(_a(col, 0.35 * k), 6))
            p.drawPath(hexa)
            hg = QLinearGradient(ig.topLeft(), ig.bottomRight())
            hg.setColorAt(0, _a(tk.core, k))
            hg.setColorAt(1, _a(col, k))
            p.fillPath(hexa, QBrush(hg))
        p.end()

    def mousePressEvent(self, event) -> None:  # noqa: ANN001, N802
        self.dismiss()

    def keyPressEvent(self, event) -> None:  # noqa: ANN001, N802
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Space):
            self.dismiss()
        else:
            super().keyPressEvent(event)


class Toast(QFrame):
    clicked = Signal()

    def __init__(self, p: Presentation, parent: QWidget) -> None:
        super().__init__(parent, objectName="toast")
        self.presentation = p
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(340)
        self.setStyleSheet(f"QFrame#toast {{ border-left-color: {p.color}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        title = QLabel(f"{p.icon}  {p.title}", objectName="toastTitle")
        title.setStyleSheet(f"color: {p.color};")
        lay.addWidget(title)
        for line in p.lines[:3]:
            label = QLabel(line, objectName="muted")
            label.setWordWrap(True)
            lay.addWidget(label)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001, N802
        self.clicked.emit()


class ToastHost(QObject):
    """Empilha avisos discretos no canto da janela; cada um some sozinho."""

    opened = Signal()  # usuário clicou num aviso

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._parent = parent
        self.toasts: list[Toast] = []
        self._waiting: deque[tuple[Presentation, Motion]] = deque()
        _ParentWatcher(parent, self._layout)

    def push(self, p: Presentation, motion: Motion) -> None:
        if len(self.toasts) >= MAX_TOASTS:
            self._waiting.append((p, motion))
            return
        toast = Toast(p, self._parent)
        toast.clicked.connect(lambda: (self.opened.emit(), self._remove(toast, motion)))
        self.toasts.append(toast)
        self._layout()
        toast.show()
        toast.raise_()
        if motion.animate and not motion.reduce_effects:
            _fade(toast, 0.0, 1.0, 200)
        QTimer.singleShot(int(p.seconds * 1000), toast, lambda: self._remove(toast, motion))

    def _remove(self, toast: Toast, motion: Motion) -> None:
        if toast not in self.toasts:
            return
        self.toasts.remove(toast)

        def finish() -> None:
            toast.hide()
            toast.deleteLater()
            self._layout()
            if self._waiting and len(self.toasts) < MAX_TOASTS:
                self.push(*self._waiting.popleft())

        if motion.animate and not motion.reduce_effects:
            _fade(toast, 1.0, 0.0, 160, finish)
        else:
            finish()

    def _layout(self) -> None:
        y = self._parent.height() - 16
        for toast in reversed(self.toasts):
            toast.adjustSize()
            y -= toast.height()
            toast.move(self._parent.width() - toast.width() - 16, y)
            y -= 8

    def clear(self) -> None:
        self._waiting.clear()
        for toast in self.toasts:
            toast.hide()
            toast.deleteLater()
        self.toasts.clear()
