"""Какие движки есть на компьютере: встроенный Chromium (Qt WebEngine, входит в программу),
а также необязательные Microsoft Office и LibreOffice. Работает в Windows, macOS и Linux."""
from __future__ import annotations

import os
import shutil
import sys
from functools import lru_cache
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


def _mac_apps(*bundles: tuple[str, str]) -> list[str]:
    """Пути к исполняемым файлам внутри .app в /Applications и ~/Applications."""
    out = []
    for app, exe in bundles:
        for root in ("/Applications", str(Path.home() / "Applications")):
            out.append(f"{root}/{app}.app/Contents/MacOS/{exe}")
    return out


# Windows запускает .bat/.cmd через cmd.exe даже без shell=True, и тогда аргументы
# (имена файлов) могут стать командами. Такие «программы» не принимаем.
_SHELL_SCRIPT_EXTS = {".bat", ".cmd"}


def is_safe_executable(path: str | None) -> bool:
    """Абсолютный путь к существующему исполняемому файлу, который не идёт через оболочку."""
    if not path:
        return False
    p = Path(path)
    if not p.is_absolute() or not p.is_file():
        return False
    if IS_WINDOWS:
        return p.suffix.lower() not in _SHELL_SCRIPT_EXTS
    return os.access(p, os.X_OK)


def checked_executable(path: str | None, what: str) -> str:
    """Вернуть путь к программе для subprocess (списком аргументов) или выбросить ValueError."""
    if not is_safe_executable(path):
        raise ValueError(f"{what}: недопустимый путь к программе ({path!r})")
    return str(Path(path))


@lru_cache(maxsize=None)
def office_app_installed(prog_id: str) -> bool:
    """Проверить, зарегистрировано ли COM-приложение Office (Word.Application и т.п.)."""
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, prog_id + r"\CLSID"):
            pass
    except OSError:
        return False
    try:
        import win32com.client  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache(maxsize=1)
def find_libreoffice() -> str | None:
    """soffice из LibreOffice — замена Microsoft Office на macOS и Linux (и в Windows без Office)."""
    env = os.environ.get("MCONV_SOFFICE")
    if env and is_safe_executable(env):
        return env
    candidates: list[str | None] = []
    if IS_WINDOWS:
        for pf in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                   os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            candidates.append(rf"{pf}\LibreOffice\program\soffice.exe")
    elif IS_MAC:
        candidates += _mac_apps(("LibreOffice", "soffice"))
        candidates += [f"{d}/soffice" for d in ("/opt/homebrew/bin", "/usr/local/bin")]
    candidates += [shutil.which("soffice"), shutil.which("libreoffice")]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def engines_report() -> list[tuple[str, bool, str]]:
    """Список движков для окна «Найденные движки»: (название, найден, подробность)."""
    from ..converters.html_pdf import webengine_available, webengine_version
    rows = [("Встроенный Chromium (код, Markdown, Jupyter, HTML → PDF)", webengine_available(),
             webengine_version() or "нет — pip install -r requirements.txt")]
    if IS_WINDOWS:
        for title, pid in (("Microsoft Word", "Word.Application"),
                           ("Microsoft Excel", "Excel.Application"),
                           ("Microsoft PowerPoint", "PowerPoint.Application")):
            ok = office_app_installed(pid)
            rows.append((title, ok, "через COM" if ok else "не найден"))
    lo = find_libreoffice()
    rows.append(("LibreOffice (документы Office)", bool(lo),
                 lo or ("не обязателен, есть MS Office" if IS_WINDOWS else "не найден — поставь LibreOffice")))
    try:
        from ..converters.images import HEIF
        if not HEIF:
            raise ImportError
        rows.append(("Фото HEIC с iPhone (pi-heif)", True, "установлен"))
    except ImportError:
        rows.append(("Фото HEIC с iPhone (pi-heif)", False, "pip install pi-heif"))
    return rows
