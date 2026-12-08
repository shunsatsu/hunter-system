"""Árvore de habilidades visual (QGraphicsView, sem dependências novas — decisão L10).

v0.8.0 (modelo aprovado): hexágonos de cima para baixo. Cada linha é a "profundidade" da habilidade
(0 = sem pré-requisitos). Linhas ligam o pré-requisito à habilidade (verde quando o pré-requisito já
foi liberado). Grupos alternativos (L4): o primeiro grupo em linha contínua; os demais, tracejados.
"""

from __future__ import annotations

from collections import defaultdict

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsSceneMouseEvent,
    QGraphicsTextItem,
    QGraphicsView,
    QWidget,
)

from hunter_system.domain.skills import SkillState
from hunter_system.i18n import t
from hunter_system.ui.theme import current_tokens

NODE_W = 118  # largura do hexágono
NODE_H = 132
COL_GAP = 26
ROW_GAP = 46
MARGIN = 24

GLYPHS = {SkillState.LOCKED: "🔒", SkillState.AVAILABLE: "◇", SkillState.IN_PROGRESS: "◈",
          SkillState.UNLOCKED: "✓", SkillState.MASTERED: "★"}


def state_color(state: SkillState) -> str:
    """Cor de cada estado (o "disponível" segue a cor escolhida nas Configurações)."""
    tk = current_tokens()
    return {
        SkillState.LOCKED: "#3a4a5e",
        SkillState.AVAILABLE: tk.accent,
        SkillState.IN_PROGRESS: tk.accent_2,
        SkillState.UNLOCKED: tk.success,
        SkillState.MASTERED: tk.gold,
    }[state]


def hexagon(w: float, h: float) -> QPainterPath:
    path = QPainterPath(QPointF(w / 2, 0))
    for fx, fy in ((1, 0.25), (1, 0.75), (0.5, 1), (0, 0.75), (0, 0.25)):
        path.lineTo(w * fx, h * fy)
    path.closeSubpath()
    return path


class SkillNode(QGraphicsPathItem):
    def __init__(self, skill_id: int, name: str, state: SkillState, view: SkillTreeView) -> None:
        super().__init__(hexagon(NODE_W, NODE_H))
        self.skill_id = skill_id
        self.state = state
        self._view = view
        tk = current_tokens()
        color = QColor(state_color(state))
        g = QLinearGradient(0, 0, NODE_W, NODE_H)
        if state == SkillState.LOCKED:
            g.setColorAt(0, QColor("#0c1d33"))
            g.setColorAt(1, QColor("#050b16"))
        else:
            top = QColor(tk.dark if state != SkillState.IN_PROGRESS else color)
            top.setAlpha(200 if state >= SkillState.UNLOCKED else 130)
            g.setColorAt(0, top)
            g.setColorAt(1, QColor(tk.deep))
        self.setBrush(QBrush(g))
        self._pen = QPen(color, 1.6)
        self.setPen(self._pen)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setToolTip(f"{name}\n{t(f'skill.state.{state.code}')}")

        # Guardar as referências: sem isso o PySide coleta os itens de texto e eles somem.
        glyph = QGraphicsTextItem(GLYPHS[state])
        glyph.setParentItem(self)
        self._glyph = glyph
        gf = QFont("Segoe UI Symbol")
        gf.setPixelSize(17)
        glyph.setFont(gf)
        glyph.setDefaultTextColor(color if state != SkillState.LOCKED else QColor(tk.text_muted))
        glyph.setPos((NODE_W - glyph.boundingRect().width()) / 2, 16)

        title = QGraphicsTextItem()
        title.setParentItem(self)
        self._title = title
        font = QFont()
        font.setPixelSize(11)
        font.setBold(state != SkillState.LOCKED)
        title.setFont(font)
        title.setDefaultTextColor(QColor("#ffffff" if state >= SkillState.UNLOCKED
                                         else tk.text if state != SkillState.LOCKED else tk.text_muted))
        title.setTextWidth(NODE_W - 22)
        title.setHtml(f"<div align='center'>{name}</div>")
        title.setPos(11, 44)

        label = QGraphicsTextItem()
        label.setParentItem(self)
        self._label = label
        small = QFont()
        small.setPixelSize(9)
        label.setFont(small)
        label.setDefaultTextColor(color)
        label.setTextWidth(NODE_W - 20)
        label.setHtml(f"<div align='center'>{t(f'skill.state.{state.code}')}</div>")
        label.setPos(10, NODE_H - 38)

    def set_selected(self, selected: bool) -> None:
        pen = QPen(self._pen)
        pen.setWidthF(3.2 if selected else 1.6)
        if selected:
            pen.setColor(QColor(current_tokens().ice))
        self.setPen(pen)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:  # noqa: N802 - API do Qt
        self._view.select(self.skill_id)
        event.accept()


class SkillTreeView(QGraphicsView):
    skill_clicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setBackgroundBrush(Qt.BrushStyle.NoBrush)
        self.setStyleSheet("background: transparent; border: none;")
        self.setObjectName("skillTree")
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.nodes: dict[int, SkillNode] = {}
        self.selected: int | None = None

    def show_tree(
        self,
        skills: list[tuple[int, str, SkillState, int]],  # (id, nome, estado, ordem)
        depths: dict[int, int],
        edges: list[tuple[int, int, int]],  # (pré-requisito, habilidade, grupo)
    ) -> None:
        scene = self.scene()
        scene.clear()
        self.nodes.clear()
        rows: dict[int, list[tuple[int, str, SkillState, int]]] = defaultdict(list)
        for item in skills:
            rows[depths.get(item[0], 0)].append(item)
        widest = max((len(v) for v in rows.values()), default=1)
        full = widest * NODE_W + (widest - 1) * COL_GAP
        positions: dict[int, QPointF] = {}
        for depth, items in sorted(rows.items()):
            items = sorted(items, key=lambda i: (i[3], i[0]))
            width = len(items) * NODE_W + (len(items) - 1) * COL_GAP
            x0 = MARGIN + (full - width) / 2  # cada linha centralizada, como no modelo
            for col, (skill_id, name, state, _) in enumerate(items):
                pos = QPointF(x0 + col * (NODE_W + COL_GAP), MARGIN + depth * (NODE_H + ROW_GAP))
                positions[skill_id] = pos
                node = SkillNode(skill_id, name, state, self)
                node.setPos(pos)
                node.setZValue(1)
                scene.addItem(node)
                self.nodes[skill_id] = node

        tk = current_tokens()
        for source, target, group in edges:
            if source not in positions or target not in positions:
                continue
            a = positions[source] + QPointF(NODE_W / 2, NODE_H)
            b = positions[target] + QPointF(NODE_W / 2, 0)
            path = QPainterPath(a)
            dy = max(20.0, (b.y() - a.y()) / 2)
            path.cubicTo(a + QPointF(0, dy), b - QPointF(0, dy), b)
            unlocked = self.nodes[source].state >= SkillState.UNLOCKED
            pen = QPen(QColor(tk.success if unlocked else tk.border), 2.0 if unlocked else 1.6)
            if group > 1:
                pen.setStyle(Qt.PenStyle.DashLine)
            edge = scene.addPath(path, pen)
            edge.setZValue(0)
        scene.setSceneRect(scene.itemsBoundingRect().adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN))
        if self.selected in self.nodes:
            self.nodes[self.selected].set_selected(True)
        else:
            self.selected = None

    def select(self, skill_id: int) -> None:
        if self.selected in self.nodes:
            self.nodes[self.selected].set_selected(False)
        self.selected = skill_id
        if skill_id in self.nodes:
            self.nodes[skill_id].set_selected(True)
            self.centerOn(self.nodes[skill_id])
        self.skill_clicked.emit(skill_id)
