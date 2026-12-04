"""Formatação para exibição (datas locais e tamanhos em pt-BR)."""

from __future__ import annotations

from datetime import date

from hunter_system.clock import parse_iso


def format_datetime(iso: str) -> str:
    return parse_iso(iso).astimezone().strftime("%d/%m/%Y %H:%M")


def format_day(iso_day: str | date) -> str:
    day = iso_day if isinstance(iso_day, date) else date.fromisoformat(iso_day)
    return day.strftime("%d/%m/%Y")


def format_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            text = f"{value:.0f}" if unit == "B" else f"{value:.1f}"
            return f"{text.replace('.', ',')} {unit}"
        value /= 1024
    raise AssertionError("inalcançável")
