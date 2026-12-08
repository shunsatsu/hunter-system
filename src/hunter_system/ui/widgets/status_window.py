"""Janela STATUS (modelo A3): rank, nível, nome/título/foco, XP, atributos com ícones e equipamentos.

Usada no Painel e na página Personagem (com `details=True` mostra também os totais de XP).
"""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from hunter_system.i18n import t
from hunter_system.ui.widgets.rpg import AttributeRow, LevelNumber, RankHex, RpgWindow, SlotBox, XpBar, section_label

SLOT_ORDER = ("title", "badge", "frame", "theme")


class StatusWindow(RpgWindow):
    def __init__(self, details: bool = False) -> None:
        super().__init__(t("status.window"))
        b = self.body
        who = QHBoxLayout()
        who.setSpacing(20)
        self.rank_hex = RankHex()
        self.level_number = LevelNumber(t("status.level"))
        who.addWidget(self.rank_hex)
        who.addWidget(self.level_number)

        info = QVBoxLayout()
        info.setSpacing(4)
        kv = QGridLayout()
        kv.setHorizontalSpacing(16)
        kv.setVerticalSpacing(4)
        self.name_value = QLabel("—", objectName="statusName")
        self.title_value = QLabel("—", objectName="statusTitle")
        self.focus_value = QLabel("—", objectName="statusValue")
        for row, (key, value) in enumerate(
            (("status.name", self.name_value), ("status.title", self.title_value), ("status.focus", self.focus_value))
        ):
            kv.addWidget(QLabel(t(key), objectName="statusKey"), row, 0)
            kv.addWidget(value, row, 1)
        kv.setColumnStretch(1, 1)
        info.addLayout(kv)
        self.xp_bar = XpBar()
        info.addWidget(self.xp_bar)
        who.addLayout(info, 1)
        b.addLayout(who)

        self.details = QLabel(objectName="muted") if details else None
        if self.details is not None:
            self.details.setWordWrap(True)
            b.addWidget(self.details)

        b.addWidget(section_label(t("status.attributes")))
        self.attr_grid = QGridLayout()
        self.attr_grid.setHorizontalSpacing(30)
        self.attr_grid.setVerticalSpacing(2)
        b.addLayout(self.attr_grid)
        self.attr_rows: dict[str, AttributeRow] = {}

        b.addWidget(section_label(t("status.equipped")))
        slots = QHBoxLayout()
        slots.setSpacing(12)
        self.slots: dict[str, SlotBox] = {}
        for key in SLOT_ORDER:
            box = SlotBox(key, t(f"slot.{key}"))
            box.set_item(None)
            self.slots[key] = box
            slots.addWidget(box)
        slots.addStretch(1)
        b.addLayout(slots)
        b.addStretch(1)

    # ------------------------------------------------------------------ dados
    def show_overview(self, ov) -> None:  # noqa: ANN001 — CharacterOverview
        self.rank_hex.set_rank(ov.rank)
        lvl = ov.level
        self.level_number.set_level(lvl.level)
        self.name_value.setText((ov.name or "—").upper())
        self.focus_value.setText(ov.focus or t("status.no_focus"))
        self.xp_bar.set_progress(lvl.xp_into_level, lvl.xp_for_next,
                                 t("status.xp", xp=_n(lvl.xp_into_level), next=_n(lvl.xp_for_next)))
        if self.details is not None:
            today = (t("character.today", xp=ov.xp_today, cap=ov.daily_cap) if ov.daily_cap
                     else t("character.today_nocap", xp=ov.xp_today))
            total = t("character.total_xp", xp=lvl.total_xp, remaining=lvl.xp_remaining, next=lvl.level + 1)
            self.details.setText(f"{total}  ·  {today}")
        for i, a in enumerate(ov.attributes):
            row = self.attr_rows.get(a.code)
            if row is None:
                row = AttributeRow(a.code, a.name)
                self.attr_grid.addWidget(row, i // 2, i % 2)
                self.attr_rows[a.code] = row
            if a.derived:
                tip = t("character.attr_tooltip_derived", description=a.description)
            else:
                tip = t("character.attr_tooltip", description=a.description, points=a.points,
                        sources=", ".join(a.sources) or "—")
            delta = ov.gains_today.get(a.code, 0)
            if delta:
                tip += "\n" + t("status.gain_today", delta=delta)
            row.set_value(a.value, delta, tip)

    def show_profile(self, profile) -> None:  # noqa: ANN001 — Profile
        self.title_value.setText(profile.title or t("status.no_title"))

    def show_collection(self, c) -> None:  # noqa: ANN001 — Collection
        names = {e.code: e.name for e in (*c.titles, *c.items)}
        for key, box in self.slots.items():
            code = c.loadout.get(key)
            box.set_item(names.get(code) if code else None)

    def attribute_value(self, code: str) -> str:
        return self.attr_rows[code].value.text()


def _n(value: int) -> str:
    """1340 → "1.340" (separador de milhar brasileiro)."""
    return f"{value:,}".replace(",", ".")
