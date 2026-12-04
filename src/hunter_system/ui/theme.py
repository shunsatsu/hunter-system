"""Tema visual: tokens de cor/tipografia num único lugar e QSS gerado a partir deles."""

from __future__ import annotations

from dataclasses import dataclass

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
    font: str = "'Segoe UI', 'Segoe UI Variable', sans-serif"


TOKENS = Tokens()


def build_qss(settings: Settings, tk: Tokens = TOKENS) -> str:
    surface = tk.surface_solid if settings.reduce_effects else tk.surface
    panel_border = tk.border if settings.reduce_effects else tk.accent
    return f"""
* {{ font-family: {tk.font}; font-size: 14px; color: {tk.text}; }}
QMainWindow, QWidget#root {{ background: {tk.bg}; }}
QFrame#sidebar {{ background: {tk.surface_solid}; border-right: 1px solid {tk.border}; }}
QLabel#brand {{ color: {tk.accent}; font-size: 20px; font-weight: 600; letter-spacing: 3px; padding: 18px 12px; }}
QListWidget#nav {{ background: transparent; border: none; outline: 0; }}
QListWidget#nav::item {{ padding: 10px 16px; border-left: 3px solid transparent; color: {tk.text_muted}; }}
QListWidget#nav::item:hover {{ color: {tk.text}; }}
QListWidget#nav::item:selected {{ color: {tk.text}; background: rgba(34, 211, 238, 0.10); border-left: 3px solid {tk.accent}; }}
QLabel#pageTitle {{ font-size: 22px; font-weight: 600; color: {tk.accent}; letter-spacing: 1px; }}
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
QTableWidget, QListWidget#events {{
    background: {tk.surface_solid}; border: 1px solid {tk.border}; border-radius: 6px;
    gridline-color: {tk.border}; selection-background-color: rgba(34, 211, 238, 0.18);
}}
QHeaderView::section {{ background: {tk.bg}; color: {tk.text_muted}; border: none; border-bottom: 1px solid {tk.border}; padding: 6px; }}
QCheckBox::indicator, QSpinBox {{ border: 1px solid {tk.border}; border-radius: 3px; background: {tk.surface_solid}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
QCheckBox::indicator:checked {{ background: {tk.accent}; }}
QSpinBox {{ padding: 4px 8px; min-width: 70px; }}
QStatusBar {{ background: {tk.surface_solid}; color: {tk.text_muted}; border-top: 1px solid {tk.border}; }}
QMessageBox {{ background: {tk.surface_solid}; }}
"""
