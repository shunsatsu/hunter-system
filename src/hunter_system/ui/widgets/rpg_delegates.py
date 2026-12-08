"""Delegados que desenham listas no estilo do modelo v0.8.0 (linhas de missão e cartões de dungeon).

As listas continuam sendo QListWidget/QTableWidget (seleção, teclado e testes iguais); só o desenho muda.
O objeto de dados de cada linha fica em `DATA_ROLE`.
"""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from hunter_system.i18n import t
from hunter_system.ui.theme import current_tokens
from hunter_system.ui.widgets.rpg import HEADING, _alpha, paint_chip, paint_rank_circle, s

DATA_ROLE = Qt.ItemDataRole.UserRole + 7
RANK_BY_DIFFICULTY = "EDCBA"
DIM_STATES = ("completed", "expired", "cancelled", "archived", "locked")


def quest_progress(v) -> tuple[int, int]:  # noqa: ANN001 — MissionView
    """[feito/total] de uma missão: etapas marcadas, ou 1/1 quando concluída."""
    steps = len(v.template.steps)
    if v.state == "completed":
        return (steps, steps) if steps else (1, 1)
    if steps and v.mission is not None:
        return len(v.mission.steps_done), steps
    return 0, max(1, steps)


def mission_rank(v) -> str:  # noqa: ANN001
    return RANK_BY_DIFFICULTY[max(1, min(5, v.template.difficulty)) - 1]


def kind_color(kind: str) -> str:
    tk = current_tokens()
    return {"daily": tk.accent, "main": tk.gold, "side": tk.accent_2, "special": tk.danger,
            "hidden": tk.text_muted, "dungeon": tk.accent, "boss": tk.danger}.get(kind, tk.accent)


def _font(px: float, heading: bool = False) -> QFont:
    f = QFont(HEADING) if heading else QFont()
    f.setPixelSize(s(px))
    return f


def _selection(p: QPainter, r: QRectF, selected: bool, hover: bool) -> None:
    tk = current_tokens()
    if selected:
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, _alpha(tk.accent, 0.20))
        g.setColorAt(1, _alpha(tk.accent, 0.0))
        p.fillRect(r, g)
        p.fillRect(QRectF(r.left(), r.top(), s(3), r.height()), QColor(tk.accent))
    elif hover:
        p.fillRect(r, _alpha(tk.accent, 0.06))


class MissionRowDelegate(QStyledItemDelegate):
    """[DIÁRIA]  Título / estado · disciplina ............ [1/3]   +25 XP"""

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:  # noqa: N802, ARG002
        return QSize(s(300), s(58))

    def paint(self, p: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        v = index.data(DATA_ROLE)
        if v is None:
            return super().paint(p, option, index)
        tk = current_tokens()
        r = QRectF(option.rect)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        _selection(p, r, bool(option.state & QStyle.StateFlag.State_Selected),
                   bool(option.state & QStyle.StateFlag.State_MouseOver))
        p.fillRect(QRectF(r.left(), r.bottom(), r.width(), 1), _alpha(tk.accent, 0.10))
        dim = v.state in DIM_STATES
        if dim:
            p.setOpacity(0.55)
        x = r.left() + s(10)
        chip = QRectF(x, r.center().y() - s(10), s(104), s(20))
        paint_chip(p, chip, t(f"mission.kind.{v.template.kind}").upper(), kind_color(v.template.kind))
        done, total = quest_progress(v)
        xp_w, cnt_w = s(74), s(52)
        right = r.right() - s(10)
        p.setPen(QColor(tk.gold))
        p.setFont(_font(12, True))
        p.drawText(QRectF(right - xp_w, r.top(), xp_w, r.height()), Qt.AlignmentFlag.AlignVCenter
                   | Qt.AlignmentFlag.AlignRight, f"+{v.reward_xp} XP" if v.reward_xp else "")
        complete = total > 0 and done >= total
        p.setPen(QColor(tk.success if complete else tk.ice))
        p.setFont(_font(14, True))
        p.drawText(QRectF(right - xp_w - cnt_w - s(6), r.top(), cnt_w, r.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f"[{done}/{total}]")
        text = QRectF(chip.right() + s(12), r.top() + s(8), right - xp_w - cnt_w - chip.right() - s(24),
                      r.height() - s(16))
        p.setPen(QColor(tk.text))
        p.setFont(_font(14))
        fm = p.fontMetrics()
        p.drawText(QRectF(text.left(), text.top(), text.width(), text.height() / 2 + s(2)),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   fm.elidedText(v.template.title, Qt.TextElideMode.ElideRight, int(text.width())))
        sub = t(f"mission.state.{v.state}")
        if v.template.discipline_name:
            sub += f" · {v.template.discipline_name}"
        p.setPen(QColor(tk.text_muted))
        p.setFont(_font(11.5))
        p.drawText(QRectF(text.left(), text.center().y(), text.width(), text.height() / 2),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   p.fontMetrics().elidedText(sub, Qt.TextElideMode.ElideRight, int(text.width())))
        p.restore()


class DungeonCardDelegate(QStyledItemDelegate):
    """Cartão de portal: círculo do rank, nome, situação e barra de etapas (ou "bloqueada")."""

    @staticmethod
    def card_size() -> QSize:
        return QSize(s(196), s(196))

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:  # noqa: N802, ARG002
        return self.card_size()

    def paint(self, p: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        v = index.data(DATA_ROLE)
        if v is None:
            return super().paint(p, option, index)
        tk = current_tokens()
        r = QRectF(option.rect).adjusted(s(5), s(5), -s(5), -s(5))
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        locked = v.state == "locked"
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(r, _alpha(tk.accent, 0.10 if selected else 0.06 if hover else 0.04))
        if selected:
            for grow, a in ((s(3), 0.15), (s(1.5), 0.3)):
                p.setPen(QPen(_alpha(tk.accent, a), grow * 2))
                p.drawRect(r)
        p.setPen(QPen(QColor(tk.accent if selected else tk.border), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r.adjusted(0.5, 0.5, -0.5, -0.5))
        if locked:
            p.setOpacity(0.6)
        d = s(56)
        circle = QRectF(r.center().x() - d / 2, r.top() + s(14), d, d)
        paint_rank_circle(p, circle, mission_rank(v), dim=locked)
        inner = r.adjusted(s(10), 0, -s(10), 0)
        name_rect = QRectF(inner.left(), circle.bottom() + s(8), inner.width(), s(40))
        p.setPen(QColor(tk.text))
        p.setFont(_font(14.5, True))
        name = v.template.title if v.template.kind != "boss" else f"{t('mission.kind.boss')}: {v.template.title}"
        p.drawText(name_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, name)
        done, total = quest_progress(v)
        sub = "" if locked else t(f"mission.state.{v.state}")
        if v.template.discipline_name:
            sub = f"{v.template.discipline_name} · {sub}" if sub else v.template.discipline_name
        p.setPen(QColor(tk.text_muted))
        p.setFont(_font(11))
        sub_rect = QRectF(inner.left(), name_rect.bottom() + s(2), inner.width(), s(16))
        p.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter,
                   p.fontMetrics().elidedText(sub, Qt.TextElideMode.ElideRight, int(inner.width())))
        bar = QRectF(inner.left() + s(6), sub_rect.bottom() + s(10), inner.width() - s(12), s(6))
        if locked:
            p.drawText(QRectF(inner.left(), bar.top() - s(4), inner.width(), s(16)), Qt.AlignmentFlag.AlignCenter,
                       "🔒 " + t("dungeons.locked"))
        else:
            p.fillRect(bar, QColor(0, 0, 0, 100))
            ratio = done / total if total else 0
            if ratio > 0:
                fill = QRectF(bar.left(), bar.top(), bar.width() * ratio, bar.height())
                g = QLinearGradient(fill.topLeft(), fill.topRight())
                g.setColorAt(0, QColor(tk.dark))
                g.setColorAt(1, QColor(tk.success if v.state == "completed" else tk.accent))
                p.fillRect(fill, g)
            p.setPen(QPen(QColor(tk.border), 1))
            p.drawRect(bar)
            p.setPen(QColor(tk.text_muted))
            p.setFont(_font(10))
            p.drawText(QRectF(bar.left(), bar.bottom() + s(2), bar.width(), s(14)), Qt.AlignmentFlag.AlignRight,
                       t("dashboard.gate_steps", done=done, total=total))
        p.restore()


class StatusChipDelegate(QStyledItemDelegate):
    """Coluna de situação de uma tabela: etiqueta colorida (a cor vem de `color_for(valor)`)."""

    def __init__(self, color_for, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._color_for = color_for

    def paint(self, p: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        value = index.data(Qt.ItemDataRole.UserRole)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""
        opt.widget.style().drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, p, opt.widget)
        r = QRectF(option.rect)
        w = min(r.width() - s(12), max(s(96), p.fontMetrics().horizontalAdvance(text) + s(26)))
        chip = QRectF(r.left() + s(6), r.center().y() - s(10), w, s(20))
        paint_chip(p, chip, text.upper(), self._color_for(value), 0.10)


class RankTitleDelegate(QStyledItemDelegate):
    """Primeira coluna: círculo do rank + título (o rank vem de `rank_for(índice)`)."""

    def __init__(self, rank_for, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._rank_for = rank_for

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:  # noqa: N802
        base = super().sizeHint(option, index)
        return QSize(base.width() + s(44), max(base.height(), s(44)))

    def paint(self, p: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""
        opt.widget.style().drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, p, opt.widget)
        r = QRectF(option.rect)
        d = min(s(32), r.height() - s(8))
        circle = QRectF(r.left() + s(8), r.center().y() - d / 2, d, d)
        paint_rank_circle(p, circle, self._rank_for(index))
        p.save()
        p.setPen(QColor(current_tokens().text))
        p.setFont(_font(14))
        tr = QRectF(circle.right() + s(10), r.top(), r.right() - circle.right() - s(14), r.height())
        p.drawText(tr, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(tr.width())))
        p.restore()


__all__ = ["DATA_ROLE", "DungeonCardDelegate", "MissionRowDelegate", "RankTitleDelegate",
           "StatusChipDelegate", "kind_color", "mission_rank", "quest_progress"]
