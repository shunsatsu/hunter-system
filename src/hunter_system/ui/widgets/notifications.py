"""Apresentação das notificações (Fase 5).

- SystemOverlay: painel "holográfico" que ocupa temporariamente a área central (não modal).
  Some sozinho depois de alguns segundos, com clique ou Esc; vários avisos entram em fila.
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
    QGraphicsDropShadowEffect,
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


class SystemOverlay(QFrame):
    """Mensagem central do Sistema; não bloqueia a janela."""

    dismissed = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, objectName="overlay")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 22, 32, 22)
        lay.setSpacing(8)
        head = QHBoxLayout()
        self.icon = QLabel(objectName="overlayIcon")
        self.title = QLabel(objectName="overlayTitle")
        self.title.setWordWrap(True)
        head.addWidget(self.icon)
        head.addWidget(self.title, 1)
        lay.addLayout(head)
        self.body = QLabel()
        self.body.setWordWrap(True)
        lay.addWidget(self.body)
        self.hint = QLabel(objectName="muted")
        lay.addWidget(self.hint)
        self._queue: deque[tuple[Presentation, Motion]] = deque()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        self.current: Presentation | None = None
        self.shown_count = 0
        _ParentWatcher(parent, self._place)
        self.hide()

    def present(self, p: Presentation, motion: Motion, hint: str = "") -> None:
        self.hint.setText(hint)
        if self.current is not None:
            self._queue.append((p, motion))
            return
        self._show(p, motion)

    def _show(self, p: Presentation, motion: Motion) -> None:
        self.current = p
        self.shown_count += 1
        self.icon.setText(p.icon)
        self.icon.setStyleSheet(f"color: {p.color};")
        self.title.setText(f"[ {p.title.upper()} ]")
        self.body.setText("\n".join(p.lines))
        self.setStyleSheet(f"QFrame#overlay {{ border-color: {p.color}; }}")
        self._place()
        self.raise_()
        if motion.reduce_effects or not motion.animate:
            self.setGraphicsEffect(None)
        if not motion.reduce_effects and not motion.animate:
            glow = QGraphicsDropShadowEffect(self)
            glow.setColor(QColor(p.color))
            glow.setBlurRadius(28)
            glow.setOffset(0, 0)
            self.setGraphicsEffect(glow)
        self.show()
        if motion.animate and not motion.reduce_effects:
            _fade(self, 0.0, 1.0, 260)
        self._motion = motion
        self._timer.start(int(p.seconds * 1000))

    def _place(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        width = min(620, max(360, parent.width() - 120))
        self.setFixedWidth(width)
        self.adjustSize()
        self.move((parent.width() - width) // 2, max(40, parent.height() // 5))

    def dismiss(self) -> None:
        if self.current is None:
            return
        self._timer.stop()
        motion = getattr(self, "_motion", Motion(False))

        def finish() -> None:
            self.hide()
            self.current = None
            self.dismissed.emit()
            if self._queue:
                self._show(*self._queue.popleft())

        if motion.animate and not motion.reduce_effects:
            _fade(self, 1.0, 0.0, 180, finish)
        else:
            finish()

    def clear(self) -> None:
        self._queue.clear()
        self._timer.stop()
        self.current = None
        self.hide()

    def pending(self) -> int:
        return len(self._queue)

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
