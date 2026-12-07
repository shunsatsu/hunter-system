"""Árvore de habilidades visual (QGraphicsView, sem dependências novas — decisão L10).

Layout: cada coluna é a "profundidade" da habilidade (0 = sem pré-requisitos).
Arestas ligam o pré-requisito à habilidade. Grupos alternativos (L4): o primeiro
grupo é desenhado com linha contínua; os demais, tracejados.
"""

from __future__ import annotations

from collections import defaultdict

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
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

NODE_W = 196
NODE_H = 58
COL_GAP = 74
ROW_GAP = 18
MARGIN = 24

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


class SkillNode(QGraphicsPathItem):
    def __init__(self, skill_id: int, name: str, state: SkillState, view: SkillTreeView) -> None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, NODE_W, NODE_H), 8, 8)
        super().__init__(path)
        self.skill_id = skill_id
        self.state = state
        self._view = view
        color = QColor(state_color(state))
        fill = QColor(color)
        fill.setAlpha(28 if state != SkillState.LOCKED else 60)
        self.setBrush(QBrush(fill))
        self._pen = QPen(color, 1.4)
        self.setPen(self._pen)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setToolTip(f"{name}\n{t(f'skill.state.{state.code}')}")

        # Guardar as referências: sem isso o PySide coleta os itens de texto e eles somem.
        title = QGraphicsTextItem(name)
        title.setParentItem(self)
        self._title = title
        title.setDefaultTextColor(QColor(current_tokens().text if state != SkillState.LOCKED else current_tokens().text_muted))
        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        title.setFont(font)
        title.setTextWidth(NODE_W - 16)
        title.setPos(8, 4)
        label = QGraphicsTextItem(t(f"skill.state.{state.code}"))
        label.setParentItem(self)
        self._label = label
        small = QFont()
        small.setPointSize(8)
        label.setFont(small)
        label.setDefaultTextColor(color)
        label.setPos(8, NODE_H - 22)

    def set_selected(self, selected: bool) -> None:
        pen = QPen(self._pen)
        pen.setWidthF(3.0 if selected else 1.4)
        if selected:
            pen.setColor(QColor(current_tokens().text))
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
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setBackgroundBrush(QBrush(QColor(current_tokens().bg)))
        self.setObjectName("skillTree")
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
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
        columns: dict[int, list[tuple[int, str, SkillState, int]]] = defaultdict(list)
        for item in skills:
            columns[depths.get(item[0], 0)].append(item)
        positions: dict[int, QPointF] = {}
        for col, items in sorted(columns.items()):
            for row, (skill_id, name, state, _) in enumerate(sorted(items, key=lambda i: (i[3], i[0]))):
                pos = QPointF(MARGIN + col * (NODE_W + COL_GAP), MARGIN + row * (NODE_H + ROW_GAP))
                positions[skill_id] = pos
                node = SkillNode(skill_id, name, state, self)
                node.setPos(pos)
                node.setZValue(1)
                scene.addItem(node)
                self.nodes[skill_id] = node

        for source, target, group in edges:
            if source not in positions or target not in positions:
                continue
            a = positions[source] + QPointF(NODE_W, NODE_H / 2)
            b = positions[target] + QPointF(0, NODE_H / 2)
            path = QPainterPath(a)
            dx = max(30.0, (b.x() - a.x()) / 2)
            path.cubicTo(a + QPointF(dx, 0), b - QPointF(dx, 0), b)
            unlocked = self.nodes[source].state >= SkillState.UNLOCKED
            pen = QPen(QColor(current_tokens().accent if unlocked else current_tokens().border), 1.6)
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
