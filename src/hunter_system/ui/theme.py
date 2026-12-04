"""Tema visual: tokens de cor/tipografia num único lugar e QSS gerado a partir deles."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from hunter_system.bootstrap.settings import Settings


@dataclass(frozen=True)
class Tokens:
    bg: str = "#05070d"
    surface: str = "rgba(12, 28, 46, 0.82)"
    surface_solid: str = "#0b1828"
    border: str = "#1d3b5c"
    accent: str = "#22d3ee"
    accent_2: str = "#a78bfa"
    text: str = "#e2f3ff"
    text_muted: str = "#8aa4bf"
    danger: str = "#f87171"
    success: str = "#4ade80"
    gold: str = "#facc15"
    font: str = "'Segoe UI', 'Segoe UI Variable', sans-serif"


TOKENS = Tokens()
ASSETS_DIR = Path(__file__).resolve().parent / "assets"


def rgba(hex_color: str, alpha: float) -> str:
    """'#22d3ee' → '{rgba(tk.accent, 0.18)}' (usado para realces derivados do acento)."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha})"


def tokens_for(accent: str | None) -> Tokens:
    """Tokens com o acento trocado pelo tema equipado (Fase 5); cor inválida mantém o padrão."""
    if accent and len(accent) == 7 and accent.startswith("#"):
        try:
            int(accent[1:], 16)
        except ValueError:
            return TOKENS
        return replace(TOKENS, accent=accent)
    return TOKENS


def build_qss(settings: Settings, tk: Tokens = TOKENS) -> str:
    surface = tk.surface_solid if settings.reduce_effects else tk.surface
    panel_border = tk.border if settings.reduce_effects else tk.accent
    assets = ASSETS_DIR.as_posix()
    scale = settings.font_scale / 100

    def px(size: int) -> str:
        return f"{round(size * scale)}px"

    return f"""
* {{ font-family: {tk.font}; font-size: {px(14)}; color: {tk.text}; }}
QMainWindow, QWidget#root {{ background: {tk.bg}; }}
QFrame#sidebar {{ background: {tk.surface_solid}; border-right: 1px solid {tk.border}; }}
QLabel#brand {{ color: {tk.accent}; font-size: {px(20)}; font-weight: 600; letter-spacing: 3px; padding: 18px 12px; }}
QListWidget#nav {{ background: transparent; border: none; outline: 0; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle {{ background: {rgba(tk.accent, 0.28)}; border-radius: 4px; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {rgba(tk.accent, 0.5)}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; background: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QListWidget#plainList::item {{ padding: 8px 10px; }}
QListWidget#plainList::item:selected {{ background: {rgba(tk.accent, 0.18)}; color: {tk.text}; }}
QListWidget#nav::item {{ padding: 10px 16px; border-left: 3px solid transparent; color: {tk.text_muted}; }}
QListWidget#nav::item:hover {{ color: {tk.text}; }}
QListWidget#nav::item:selected {{ color: {tk.text}; background: {rgba(tk.accent, 0.10)}; border-left: 3px solid {tk.accent}; }}
QLabel#pageTitle {{ font-size: {px(22)}; font-weight: 600; color: {tk.accent}; letter-spacing: 1px; }}
QLabel#pageSubtitle, QLabel#muted {{ color: {tk.text_muted}; }}
QLabel#sectionTitle {{ color: {tk.accent_2}; font-weight: 600; margin-top: 8px; }}
QFrame#panel {{ background: {surface}; border: 1px solid {panel_border}; border-radius: 10px; }}
QLabel#fieldName {{ color: {tk.text_muted}; }}
QLabel[state="ok"] {{ color: {tk.success}; }}
QLabel[state="bad"] {{ color: {tk.danger}; }}
QPushButton {{
    background: {tk.surface_solid}; border: 1px solid {tk.border}; border-radius: 6px; padding: 8px 14px;
}}
QPushButton:hover {{ border-color: {tk.accent}; }}
QPushButton:focus {{ border-color: {tk.accent}; }}
QPushButton:disabled {{ color: {tk.text_muted}; border-color: {tk.border}; }}
QPushButton#primary {{ border-color: {tk.accent}; color: {tk.accent}; }}
QPushButton#primary:disabled {{ color: {tk.text_muted}; border-color: {tk.border}; }}
QTableWidget, QListWidget#events, QListWidget#plainList {{
    background: {tk.surface_solid}; border: 1px solid {tk.border}; border-radius: 6px;
    gridline-color: {tk.border}; selection-background-color: {rgba(tk.accent, 0.18)};
}}
QHeaderView::section {{ background: {tk.bg}; color: {tk.text_muted}; border: none; border-bottom: 1px solid {tk.border}; padding: 6px; }}
QCheckBox::indicator, QSpinBox {{ border: 1px solid {tk.border}; border-radius: 3px; background: {tk.surface_solid}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
QCheckBox::indicator:checked {{ background: {tk.accent}; }}
QSpinBox {{ padding: 4px 18px 4px 8px; min-width: 70px; }}
QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: padding; width: 18px; border: none; border-left: 1px solid {tk.border}; background: transparent; }}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {tk.border}; }}
QSpinBox::up-arrow {{ image: url({assets}/arrow_up.svg); width: 9px; height: 6px; }}
QSpinBox::down-arrow {{ image: url({assets}/arrow_down.svg); width: 9px; height: 6px; }}
QLabel#systemTitle {{ color: {tk.accent}; font-size: {px(18)}; font-weight: 600; letter-spacing: 2px; }}
QLabel#systemLine {{ color: {tk.accent_2}; }}
QLabel#error {{ color: {tk.danger}; }}
QLabel#rankBadge {{ color: {tk.bg}; background: {tk.accent}; border-radius: 4px; padding: 3px 10px; font-weight: 700; letter-spacing: 1px; }}
QLabel#levelLabel {{ font-size: {px(18)}; font-weight: 600; }}
QLabel#attrValue {{ color: {tk.accent}; font-size: {px(16)}; font-weight: 600; }}
QProgressBar {{ background: {tk.bg}; border: 1px solid {tk.border}; border-radius: 4px; text-align: center; min-height: 18px; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {tk.accent}, stop:1 {tk.accent_2}); border-radius: 3px; }}
QLineEdit, QPlainTextEdit, QComboBox, QDateEdit {{
    background: {tk.surface_solid}; border: 1px solid {tk.border}; border-radius: 4px; padding: 5px 8px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{ border-color: {tk.accent}; }}
QComboBox QAbstractItemView {{ background: {tk.surface_solid}; selection-background-color: {rgba(tk.accent, 0.25)}; }}
QScrollArea {{ border: none; background: transparent; }}
QTextBrowser {{ background: {tk.surface_solid}; border: 1px solid {tk.border}; border-radius: 6px; padding: 4px 6px; }}
QTabWidget::pane {{ border: 1px solid {tk.border}; border-radius: 6px; background: {tk.bg}; top: -1px; }}
QTabWidget > QWidget > QWidget {{ background: {tk.bg}; }}
QTabBar::tab {{ background: {tk.surface_solid}; color: {tk.text_muted}; border: 1px solid {tk.border}; padding: 6px 14px; margin-right: 2px; border-top-left-radius: 4px; border-top-right-radius: 4px; }}
QTabBar::tab:selected {{ color: {tk.accent}; border-bottom-color: {tk.bg}; background: {tk.bg}; }}
QWidget#qt_scrollarea_viewport, QWidget#qt_scrollarea_viewport > QWidget {{ background: transparent; }}
QDialog {{ background: {tk.bg}; }}
QStatusBar {{ background: {tk.surface_solid}; color: {tk.text_muted}; border-top: 1px solid {tk.border}; }}
QMessageBox {{ background: {tk.surface_solid}; }}
QListWidget#nav::item:disabled {{ color: {tk.accent_2}; font-size: {px(11)}; font-weight: 600; letter-spacing: 2px; padding: 14px 16px 4px 16px; border-left: 3px solid transparent; background: transparent; }}
QPushButton#bell {{ border: none; background: transparent; color: {tk.text_muted}; text-align: left; padding: 8px 16px; }}
QPushButton#bell[unread="true"] {{ color: {tk.gold}; }}
QFrame#overlay {{ background: {tk.surface_solid if settings.reduce_effects else rgba("#05070d", 0.94)}; border: {"1" if settings.reduce_effects else "2"}px solid {tk.accent}; border-radius: 12px; }}
QLabel#overlayIcon {{ font-size: {px(30)}; }}
QLabel#overlayTitle {{ color: {tk.accent}; font-size: {px(20)}; font-weight: 700; letter-spacing: 3px; }}
QFrame#toast {{ background: {tk.surface_solid}; border: 1px solid {tk.border}; border-left: 3px solid {tk.accent}; border-radius: 8px; }}
QLabel#toastTitle {{ font-weight: 600; letter-spacing: 1px; }}
QLabel#todayValue {{ color: {tk.accent}; font-size: {px(20)}; font-weight: 600; }}
"""
