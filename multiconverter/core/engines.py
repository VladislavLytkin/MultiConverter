"""Поиск внешних движков на компьютере: браузер (Edge/Chrome/Chromium), Microsoft Office,
LibreOffice. Работает в Windows, macOS и Linux."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


def _app_path_from_registry(exe: str) -> str | None:
    if not IS_WINDOWS:
        return None
    import winreg
    key = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, key) as k:
                val, _ = winreg.QueryValueEx(k, None)
                if val and Path(val).exists():
                    return val
        except OSError:
            continue
    return None


def _mac_apps(*bundles: tuple[str, str]) -> list[str]:
    """Пути к исполняемым файлам внутри .app в /Applications и ~/Applications."""
    out = []
    for app, exe in bundles:
        for root in ("/Applications", str(Path.home() / "Applications")):
            out.append(f"{root}/{app}.app/Contents/MacOS/{exe}")
    return out


def _is_snap(path: str) -> bool:
    try:
        return "/snap/" in str(Path(path).resolve()) or path.startswith("/snap/")
    except OSError:
        return False


@lru_cache(maxsize=1)
def find_browser() -> str | None:
    """Браузер на движке Chromium для HTML → PDF.
    Windows: Edge (есть всегда) → Chrome. macOS: Chrome → Edge → Chromium → Brave.
    Linux: Chrome/Edge/Chromium из пакетов, а Chromium из snap — в последнюю очередь.
    Переменная окружения MCONV_BROWSER позволяет указать свой путь."""
    env = os.environ.get("MCONV_BROWSER")
    if env and Path(env).exists():
        return env
    candidates: list[str | None] = []
    if IS_WINDOWS:
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        local = os.environ.get("LOCALAPPDATA", "")
        candidates += [
            _app_path_from_registry("msedge.exe"),
            rf"{pf86}\Microsoft\Edge\Application\msedge.exe",
            rf"{pf}\Microsoft\Edge\Application\msedge.exe",
            _app_path_from_registry("chrome.exe"),
            rf"{pf}\Google\Chrome\Application\chrome.exe",
            rf"{local}\Google\Chrome\Application\chrome.exe",
        ]
    elif IS_MAC:
        candidates += _mac_apps(("Google Chrome", "Google Chrome"),
                                ("Microsoft Edge", "Microsoft Edge"),
                                ("Chromium", "Chromium"),
                                ("Brave Browser", "Brave Browser"))
    names = ("google-chrome", "google-chrome-stable", "microsoft-edge", "microsoft-edge-stable",
             "msedge", "chromium", "chromium-browser", "brave-browser")
    found = [shutil.which(n) for n in names]
    # Пакетные версии раньше snap: у snap-Chromium своя «песочница» с отдельной /tmp
    candidates += [p for p in found if p and not _is_snap(p)]
    candidates += [p for p in found if p and _is_snap(p)]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def browser_scratch_dir(browser: str) -> Path:
    """Папка для временных файлов, которую браузер точно может читать.
    Snap-Chromium (Ubuntu) не видит общую /tmp — ему нужна папка в ~/snap/<имя>/common."""
    if IS_LINUX and _is_snap(browser):
        name = Path(browser).name.replace("-browser", "")
        base = Path.home() / "snap" / name / "common" / "multiconverter"
        base.mkdir(parents=True, exist_ok=True)
        return base
    return Path(tempfile.gettempdir())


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
    if env and Path(env).exists():
        return env
    candidates: list[str | None] = []
    if IS_WINDOWS:
        for pf in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                   os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            candidates.append(rf"{pf}\LibreOffice\program\soffice.exe")
    elif IS_MAC:
        candidates += _mac_apps(("LibreOffice", "soffice"))
    candidates += [shutil.which("soffice"), shutil.which("libreoffice")]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def engines_report() -> list[tuple[str, bool, str]]:
    """Список движков для окна «Найденные движки»: (название, найден, подробность)."""
    browser = find_browser()
    rows = [("Браузер для HTML → PDF", bool(browser), browser or "Edge/Chrome/Chromium не найден")]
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
        import pillow_heif  # noqa: F401
        rows.append(("HEIC/AVIF (pillow-heif)", True, "установлен"))
    except ImportError:
        rows.append(("HEIC/AVIF (pillow-heif)", False, "pip install pillow-heif"))
    return rows
