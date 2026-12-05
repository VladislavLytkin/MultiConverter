"""Где лежат ресурсы программы (иконка, KaTeX) — и в исходниках, и в собранном .exe/.app."""
from __future__ import annotations

import sys
from pathlib import Path


def assets_dir() -> Path:
    base = getattr(sys, "_MEIPASS", None)   # PyInstaller распаковывает ресурсы сюда
    if base:
        return Path(base) / "assets"
    return Path(__file__).resolve().parent.parent.parent / "assets"
