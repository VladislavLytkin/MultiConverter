"""Цвета интерфейса, которые подстраиваются под светлую и тёмную тему Windows.

Приглушённый текст (подсказки, плейсхолдеры) смешивается из цвета текста и фона,
а доля подбирается так, чтобы контраст был не ниже 4.5:1 (уровень WCAG AA).
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor, QPalette


def _lum(c: QColor) -> float:
    def ch(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c.redF()) + 0.7152 * ch(c.greenF()) + 0.0722 * ch(c.blueF())


def contrast(a: QColor, b: QColor) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def blend(a: QColor, b: QColor, t: float) -> QColor:
    """t=0 → a, t=1 → b."""
    return QColor.fromRgbF(a.redF() + (b.redF() - a.redF()) * t,
                           a.greenF() + (b.greenF() - a.greenF()) * t,
                           a.blueF() + (b.blueF() - a.blueF()) * t)


def muted(text: QColor, bg: QColor, min_ratio: float = 4.5) -> QColor:
    """Самый «бледный» оттенок текста, который ещё читается на этом фоне."""
    for t in (0.45, 0.4, 0.35, 0.3, 0.25, 0.2, 0.15, 0.1, 0.0):
        c = blend(text, bg, t)
        if contrast(c, bg) >= min_ratio:
            return c
    return QColor(text)


@dataclass
class Colors:
    dark: bool
    text: QColor
    bg: QColor
    muted: QColor
    border: QColor
    ok: QColor
    err: QColor
    accent: QColor

    @classmethod
    def from_palette(cls, pal: QPalette) -> "Colors":
        text = pal.color(QPalette.WindowText)
        bg = pal.color(QPalette.Window)
        dark = _lum(bg) < _lum(text)
        return cls(
            dark=dark,
            text=text,
            bg=bg,
            muted=muted(text, bg),
            border=muted(text, bg, 3.0),   # рамки: не кричат, но видны
            ok=QColor("#3fb950" if dark else "#116329"),
            err=QColor("#ff7b72" if dark else "#cf222e"),
            accent=QColor("#58a6ff" if dark else "#2563eb"),
        )
