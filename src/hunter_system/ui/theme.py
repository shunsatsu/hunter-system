"""Tema visual (v0.6.0 — estilo "A3"): tokens de cor/tipografia num único lugar e QSS gerado a partir deles.

A cor de destaque vem das Configurações (verde, vermelho, azul, roxo, rosa ou uma cor RGB personalizada).
A partir dela calculamos a paleta inteira (bordas, painéis, textos), com a mesma fórmula do esboço A3:
tons claros um pouco "antes" no círculo de cores (h − 5) e tons escuros um pouco "depois" (h + 10).
Cores com significado próprio (ouro das recompensas, verde dos ganhos, vermelho de perigo, roxo) ficam fixas.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass, replace
from pathlib import Path

from hunter_system.bootstrap.settings import Settings, is_hex_color

# matiz (0–360) de cada cor das Configurações
ACCENT_HUES: dict[str, int] = {"verde": 142, "vermelho": 356, "azul": 205, "roxo": 268, "rosa": 322}
HEADING_FONT = "'Bahnschrift', 'Segoe UI Semibold', 'Segoe UI', sans-serif"


@dataclass(frozen=True)
class Tokens:
    bg: str = "#020409"
    surface: str = "rgba(10, 30, 62, 0.78)"
    surface_solid: str = "#06101f"
    border: str = "#1d4f8f"
    accent: str = "#4cc3ff"
    accent_2: str = "#9b7bff"  # roxo fixo (eventos, títulos obtidos, "em andamento")
    text: str = "#d8ecff"
    text_muted: str = "#6f8bab"
    danger: str = "#ff5c7a"
    success: str = "#4dffb5"
    gold: str = "#ffd166"
    font: str = "'Segoe UI', 'Segoe UI Variable', sans-serif"
    # v0.6.0: tons derivados do destaque
    ice: str = "#bfeaff"  # destaque bem claro (títulos)
    core: str = "#e6f8ff"  # quase branco (miolo dos brilhos)
    dark: str = "#1667c4"  # destaque escuro (início de gradientes)
    deep: str = "#081a36"
    panel: str = "#0a1e3e"  # fundo das janelas (topo)
    panel2: str = "#040c1c"  # fundo das janelas (base)


TOKENS = Tokens()
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_current = TOKENS


def current_tokens() -> Tokens:
    """Paleta em uso agora (widgets que desenham sozinhos consultam isto a cada pintura)."""
    return _current


def set_current_tokens(tk: Tokens) -> None:
    global _current
    _current = tk


_scale = 1.0


def ui_scale() -> float:
    """Escala da interface (zoom): 1.0 = 100%. Widgets desenhados à mão multiplicam seus tamanhos por ela."""
    return _scale


def set_ui_scale(value: float) -> None:
    global _scale
    _scale = max(0.5, min(2.0, value))


def rgba(hex_color: str, alpha: float) -> str:
    """'#22d3ee' → 'rgba(34, 211, 238, 0.18)' (usado para realces derivados do acento)."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha})"


def _hsl(h: float, s: float, light: float) -> str:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, light / 100, s / 100)
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def palette(hue: float, saturation: float = 1.0, accent: str | None = None) -> Tokens:
    """Paleta A3 a partir de uma matiz. `saturation` (0–1) suaviza cores pouco saturadas (RGB personalizado)."""
    hb, hd, k = hue - 5, hue + 10, max(0.0, min(1.0, saturation))
    return replace(
        TOKENS,
        accent=accent or _hsl(hb, 100 * k, 65),
        ice=_hsl(hb, 100 * k, 87),
        core=_hsl(hb, 100 * k, 95),
        dark=_hsl(hd, 70 * k, 42),
        deep=_hsl(hd, 74 * k, 12),
        border=_hsl(hd, 66 * k, 34),
        panel=_hsl(hd, 72 * k, 14),
        panel2=_hsl(hd, 75 * k, 6.3),
        surface=rgba(_hsl(hd, 72 * k, 14), 0.78),
        surface_solid=_hsl(hd, 60 * k, 8),
        text=_hsl(hb, 70 * k, 92),
        text_muted=_hsl(hd, 22 * k, 55),
    )


def tokens_for_settings(settings: Settings) -> Tokens:
    """Paleta da cor escolhida nas Configurações."""
    if settings.accent_color == "custom" and is_hex_color(settings.custom_color):
        r, g, b = (int(settings.custom_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
        h, _light, s = colorsys.rgb_to_hls(r, g, b)
        return palette(h * 360, min(1.0, s / 0.6), settings.custom_color.lower())
    return palette(ACCENT_HUES.get(settings.accent_color, ACCENT_HUES["azul"]))


def tokens_for(accent: str | None) -> Tokens:
    """Tokens com o acento trocado por uma cor #RRGGBB; cor inválida mantém o padrão."""
    if accent and is_hex_color(accent):
        return replace(TOKENS, accent=accent)
    return TOKENS


def build_qss(settings: Settings, tk: Tokens | None = None) -> str:
    tk = tk or tokens_for_settings(settings)
    reduce = settings.reduce_effects
    surface = tk.surface_solid if reduce else rgba(tk.panel, 0.55)
    assets = ASSETS_DIR.as_posix()
    scale = settings.font_scale / 100
    hf = HEADING_FONT

    def px(size: int) -> str:
        return f"{round(size * scale)}px"

    return f"""
* {{ font-family: {tk.font}; font-size: {px(14)}; color: {tk.text}; }}
QMainWindow, QWidget#root {{ background: {tk.bg}; }}
QWidget#content, QStackedWidget#stack {{ background: transparent; }}
QFrame#sidebar {{ background: {rgba(tk.bg, 0.72) if not reduce else tk.surface_solid}; border-right: 1px solid {rgba(tk.accent, 0.22)}; }}
QLabel#brand {{ font-family: {hf}; color: {tk.accent}; font-size: {px(22)}; font-weight: 600; letter-spacing: 8px; padding: 16px 18px 10px 18px; }}
QListWidget#nav {{ background: transparent; border: none; outline: 0; }}
QListWidget#nav::item {{ padding: 6px 18px; border-left: 3px solid transparent; color: {tk.text}; }}
QListWidget#nav::item:hover {{ color: {tk.ice}; background: {rgba(tk.accent, 0.06)}; }}
QListWidget#nav::item:selected {{ color: #ffffff; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {rgba(tk.accent, 0.22)}, stop:1 transparent); border-left: 3px solid {tk.accent}; }}
QListWidget#nav::item:disabled {{ font-family: {hf}; color: {tk.text_muted}; font-size: {px(10)}; font-weight: 600; letter-spacing: 4px; padding: 14px 18px 4px 18px; border-left: 3px solid transparent; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 0; }}
QScrollBar::handle {{ background: {rgba(tk.accent, 0.28)}; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {rgba(tk.accent, 0.5)}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; border: none; background: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QListWidget#plainList::item {{ padding: 8px 10px; }}
QListWidget#plainList::item:selected {{ background: {rgba(tk.accent, 0.18)}; color: {tk.text}; }}
QLabel#pageTitle {{ font-family: {hf}; font-size: {px(20)}; font-weight: 600; color: {tk.ice}; letter-spacing: 5px; }}
QLabel#pageSubtitle, QLabel#muted {{ color: {tk.text_muted}; }}
QLabel#sectionTitle {{ font-family: {hf}; color: {tk.accent}; font-weight: 600; letter-spacing: 4px; margin-top: 10px; }}
QFrame#panel {{ background: {surface}; border: 1px solid {rgba(tk.accent, 0.30)}; }}
QLabel#fieldName {{ color: {tk.text_muted}; }}
QLabel[state="ok"] {{ color: {tk.success}; }}
QLabel[state="bad"] {{ color: {tk.danger}; }}
QPushButton {{
    font-family: {hf}; letter-spacing: 1px; background: {rgba(tk.accent, 0.06)};
    border: 1px solid {rgba(tk.accent, 0.45)}; padding: 7px 14px; color: {tk.ice};
}}
QPushButton:hover {{ border-color: {tk.accent}; background: {rgba(tk.accent, 0.14)}; color: #ffffff; }}
QPushButton:focus {{ border-color: {tk.accent}; }}
QPushButton:pressed {{ background: {rgba(tk.accent, 0.24)}; }}
QPushButton:disabled {{ color: {tk.text_muted}; border-color: {rgba(tk.accent, 0.15)}; background: transparent; }}
QPushButton#primary {{ border-color: {tk.accent}; color: #ffffff; background: {rgba(tk.accent, 0.18)}; }}
QPushButton#primary:disabled {{ color: {tk.text_muted}; border-color: {rgba(tk.accent, 0.15)}; background: transparent; }}
QTableWidget, QListWidget#events, QListWidget#plainList {{
    background: {rgba(tk.bg, 0.55) if not reduce else tk.surface_solid}; border: 1px solid {rgba(tk.accent, 0.22)};
    gridline-color: {rgba(tk.accent, 0.10)}; selection-background-color: {rgba(tk.accent, 0.20)}; selection-color: #ffffff;
    alternate-background-color: {rgba(tk.accent, 0.03)};
}}
QHeaderView::section {{ font-family: {hf}; background: {rgba(tk.panel, 0.9)}; color: {tk.accent}; border: none; border-bottom: 1px solid {rgba(tk.accent, 0.35)}; padding: 6px; letter-spacing: 1px; }}
QTableCornerButton::section {{ background: {rgba(tk.panel, 0.9)}; border: none; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator {{ border: 1px solid {tk.border}; background: {rgba(tk.bg, 0.5)}; }}
QCheckBox::indicator {{ width: 15px; height: 15px; }}
QCheckBox::indicator:hover {{ border-color: {tk.accent}; }}
QCheckBox::indicator:checked {{ background: {tk.accent}; border-color: {tk.accent}; }}
QRadioButton::indicator {{ width: 13px; height: 13px; border-radius: 7px; }}
QRadioButton::indicator:checked {{ background: {tk.accent}; border-color: {tk.accent}; }}
QSpinBox {{ border: 1px solid {tk.border}; background: {rgba(tk.bg, 0.5)}; padding: 4px 18px 4px 8px; min-width: 70px; }}
QSpinBox::up-button, QSpinBox::down-button {{ subcontrol-origin: padding; width: 18px; border: none; border-left: 1px solid {tk.border}; background: transparent; }}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {tk.border}; }}
QSpinBox::up-arrow {{ image: url({assets}/arrow_up.svg); width: 9px; height: 6px; }}
QSpinBox::down-arrow {{ image: url({assets}/arrow_down.svg); width: 9px; height: 6px; }}
QSlider::groove:horizontal {{ height: 6px; background: {rgba(tk.bg, 0.6)}; border: 1px solid {tk.border}; }}
QSlider::sub-page:horizontal {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {tk.dark}, stop:1 {tk.accent}); }}
QSlider::handle:horizontal {{ width: 12px; margin: -5px 0; background: {tk.ice}; border: 1px solid {tk.accent}; }}
QLabel#systemTitle {{ font-family: {hf}; color: {tk.ice}; font-size: {px(18)}; font-weight: 600; letter-spacing: 4px; }}
QLabel#systemLine {{ color: {tk.accent}; }}
QLabel#error {{ color: {tk.danger}; }}
QLabel#rankBadge {{ font-family: {hf}; color: {tk.bg}; background: {tk.accent}; padding: 3px 10px; font-weight: 700; letter-spacing: 2px; }}
QLabel#levelLabel {{ font-family: {hf}; font-size: {px(20)}; font-weight: 600; color: #ffffff; }}
QLabel#attrValue {{ font-family: {hf}; color: #ffffff; font-size: {px(17)}; font-weight: 600; }}
QProgressBar {{ background: {rgba(tk.bg, 0.6)}; border: 1px solid {tk.border}; text-align: center; min-height: 16px; color: #ffffff; }}
QProgressBar::chunk {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {tk.dark}, stop:1 {tk.accent}); }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QDateEdit {{
    background: {rgba(tk.bg, 0.5)}; border: 1px solid {tk.border}; padding: 5px 8px; selection-background-color: {rgba(tk.accent, 0.35)};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{ border-color: {tk.accent}; }}
QComboBox {{ font-family: {hf}; color: {tk.ice}; }}
QComboBox QAbstractItemView {{ background: {tk.surface_solid}; border: 1px solid {tk.border}; selection-background-color: {rgba(tk.accent, 0.25)}; }}
QScrollArea {{ border: none; background: transparent; }}
QTextBrowser {{ background: {rgba(tk.bg, 0.55) if not reduce else tk.surface_solid}; border: 1px solid {rgba(tk.accent, 0.22)}; padding: 4px 6px; }}
QTabWidget::pane {{ border: 1px solid {rgba(tk.accent, 0.25)}; background: transparent; top: -1px; }}
QTabWidget > QWidget > QWidget {{ background: transparent; }}
QTabBar::tab {{ font-family: {hf}; letter-spacing: 1px; background: {rgba(tk.bg, 0.5)}; color: {tk.text_muted}; border: 1px solid {rgba(tk.accent, 0.2)}; padding: 6px 14px; margin-right: 2px; }}
QTabBar::tab:selected {{ color: #ffffff; border-color: {tk.accent}; background: {rgba(tk.accent, 0.15)}; }}
QWidget#qt_scrollarea_viewport, QWidget#qt_scrollarea_viewport > QWidget {{ background: transparent; }}
QDialog {{ background: {tk.surface_solid}; }}
QDialog[systemFrame="true"] {{ background: transparent; }}
QStatusBar {{ background: {rgba(tk.bg, 0.8)}; color: {tk.text_muted}; border-top: 1px solid {rgba(tk.accent, 0.18)}; }}
QStatusBar::item {{ border: none; }}
QMessageBox {{ background: {tk.surface_solid}; }}
QToolTip {{ background: {tk.surface_solid}; color: {tk.text}; border: 1px solid {tk.accent}; padding: 4px 6px; }}
QPushButton#bell {{ border: none; background: transparent; color: {tk.text_muted}; text-align: left; padding: 6px 18px; font-family: {tk.font}; letter-spacing: 0; }}
QPushButton#bell:hover {{ color: {tk.ice}; }}
QPushButton#bell[unread="true"] {{ color: {tk.gold}; }}
QLabel#overlayIcon {{ font-size: {px(26)}; }}
QLabel#overlayTitle {{ font-family: {hf}; color: #ffffff; font-size: {px(30)}; font-weight: 600; letter-spacing: 6px; }}
QLabel#overlayHeader {{ font-family: {hf}; color: {tk.ice}; font-size: {px(13)}; letter-spacing: 6px; border: 1px solid {rgba(tk.accent, 0.5)}; padding: 5px 18px; }}
QLabel#overlayBody {{ color: #ffffff; font-size: {px(15)}; }}
QLabel#overlayHint {{ font-family: {hf}; color: {tk.text_muted}; font-size: {px(11)}; letter-spacing: 3px; }}
QFrame#toast {{ background: {tk.surface_solid}; border: 1px solid {rgba(tk.accent, 0.35)}; border-left: 3px solid {tk.accent}; }}
QLabel#toastTitle {{ font-family: {hf}; font-weight: 600; letter-spacing: 1px; }}
QLabel#todayValue {{ font-family: {hf}; color: #ffffff; font-size: {px(20)}; font-weight: 600; }}
QWidget#titleBar {{ background: transparent; }}
QLabel#titleText {{ font-family: {hf}; color: {tk.text_muted}; font-size: {px(11)}; letter-spacing: 4px; }}
QPushButton#winButton {{ border: none; background: transparent; color: {tk.text_muted}; padding: 0; font-family: 'Segoe Fluent Icons', 'Segoe MDL2 Assets'; font-size: 10px; letter-spacing: 0; }}
QPushButton#winButton:hover {{ background: {rgba(tk.accent, 0.16)}; color: #ffffff; }}
QPushButton#winClose {{ border: none; background: transparent; color: {tk.text_muted}; padding: 0; font-family: 'Segoe Fluent Icons', 'Segoe MDL2 Assets'; font-size: 10px; letter-spacing: 0; }}
QPushButton#winClose:hover {{ background: {tk.danger}; color: #ffffff; }}
QLabel#frameTitle {{ font-family: {hf}; color: {tk.ice}; font-size: {px(13)}; font-weight: 600; letter-spacing: 6px; background: transparent; }}
QPushButton#swatch {{ border: 2px solid transparent; padding: 0; }}
QPushButton#swatch:checked {{ border: 2px solid #ffffff; }}
QPushButton#choice {{ text-align: left; padding: 8px 12px; }}
QPushButton#choice:checked {{ border: 1px solid {tk.accent}; background: {rgba(tk.accent, 0.20)}; color: #ffffff; }}
QWidget#rpgBody, QWidget#pageInner, QWidget#attributeRow, QWidget#questRow, QWidget#gateRow {{ background: transparent; }}
QLabel#rpgSection {{ font-family: {hf}; color: {tk.accent}; font-size: {px(12)}; font-weight: 600; letter-spacing: 4px; margin-top: 12px; margin-bottom: 2px; }}
QLabel#windowHeading {{ font-family: {hf}; letter-spacing: 1px; font-size: {px(15)}; margin-bottom: 4px; }}
QLabel#statusKey {{ font-family: {hf}; color: {tk.text_muted}; font-size: {px(12)}; letter-spacing: 2px; }}
QLabel#statusName {{ font-family: {hf}; color: #ffffff; font-size: {px(20)}; letter-spacing: 1px; }}
QLabel#statusTitle {{ font-family: {hf}; color: {tk.gold}; font-size: {px(15)}; letter-spacing: 1px; }}
QLabel#statusValue {{ font-family: {hf}; font-size: {px(15)}; letter-spacing: 1px; }}
QLabel#attrName {{ font-size: {px(14)}; }}
QLabel#attrDelta {{ color: {tk.success}; font-size: {px(11)}; }}
QLabel#questTitle {{ font-size: {px(14)}; }}
QLabel#questTitleDone {{ font-size: {px(14)}; color: {tk.text_muted}; }}
QLabel#questCount {{ font-family: {hf}; color: {tk.ice}; font-size: {px(14)}; }}
QLabel#questCountDone {{ font-family: {hf}; color: {tk.success}; font-size: {px(14)}; }}
QLabel#rewardTag {{ font-family: {hf}; color: {tk.gold}; font-size: {px(12)}; letter-spacing: 1px; border: 1px solid {tk.border}; padding: 4px 10px; }}
QLabel#gateTitle {{ font-size: {px(14)}; }}
QLabel#gateSubtitle {{ font-size: {px(11)}; color: {tk.text_muted}; }}
QPushButton#gateGo {{ font-size: {px(12)}; letter-spacing: 2px; color: {tk.accent}; border: 1px solid {tk.accent}; background: transparent; padding: 5px 12px; }}
QPushButton#chip {{ font-size: {px(12)}; letter-spacing: 1px; color: {tk.text_muted}; border: 1px solid {tk.border}; background: transparent; padding: 4px 12px; }}
QPushButton#chip:hover {{ color: {tk.ice}; border-color: {tk.accent}; }}
QPushButton#chip:checked {{ color: #ffffff; border-color: {tk.accent}; background: {rgba(tk.accent, 0.15)}; }}
QListWidget#rpgList {{ background: transparent; border: none; outline: 0; }}
QListWidget#rpgList::item {{ background: transparent; border: none; }}
QListWidget#stepList {{ background: transparent; border: none; outline: 0; }}
QListWidget#stepList::item {{ padding: 5px 2px; border-bottom: 1px solid {rgba(tk.accent, 0.08)}; }}
QListWidget#stepList::indicator {{ width: 15px; height: 15px; border: 1px solid {tk.accent}; background: transparent; }}
QListWidget#stepList::indicator:checked {{ border-color: {tk.success}; background: {rgba(tk.success, 0.35)}; }}
QLabel#detailTitle {{ font-family: {hf}; color: #ffffff; font-size: {px(22)}; letter-spacing: 1px; }}
QLabel#detailState {{ font-family: {hf}; color: {tk.text_muted}; font-size: {px(11.5)}; letter-spacing: 1px; }}
QTextBrowser#detailBody {{ background: transparent; border: none; padding: 0; }}
QTableWidget#rpgTable {{ background: transparent; border: none; selection-background-color: {rgba(tk.accent, 0.18)}; }}
QTableWidget#rpgTable::item {{ border-bottom: 1px solid {rgba(tk.accent, 0.10)}; padding: 0 6px; }}
QLabel#dayBox {{ border: 1px solid {tk.border}; padding: 6px 2px; color: {tk.text_muted}; }}
QLabel#dayBox[hot="true"] {{ border-color: {tk.gold}; color: {tk.gold}; }}
QLabel#tierBox {{ border: 1px solid {tk.border}; padding: 8px 4px; color: {tk.text_muted}; font-family: {hf}; font-size: {px(11)}; }}
QLabel#trophyTier {{ font-family: {hf}; color: {tk.gold}; font-size: {px(12)}; letter-spacing: 3px; }}
QListWidget#trophyGrid {{ background: transparent; border: none; outline: 0; }}
QListWidget#trophyGrid::item {{ border: 1px solid {tk.border}; background: {rgba(tk.accent, 0.04)}; margin: 3px; }}
QListWidget#trophyGrid::item:selected {{ border-color: {tk.gold}; background: {rgba(tk.gold, 0.10)}; color: #ffffff; }}
QPushButton#gateGo:hover {{ color: #ffffff; background: {rgba(tk.accent, 0.18)}; }}
"""
