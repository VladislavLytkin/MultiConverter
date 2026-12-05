"""Интеграция с Проводником: пункты контекстного меню и ярлык в «Отправить».

В Windows 11 классические пункты меню видны в «Показать дополнительные параметры»
(или Shift+ПКМ). Всё пишется в HKEY_CURRENT_USER — права администратора не нужны.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

VERBS = {
    # ключ: (текст пункта, аргументы)
    "MultiConverter.Open": ("Открыть в MultiConverter", ""),
    "MultiConverter.ToPdf": ("MultiConverter: в PDF", "--to pdf --auto"),
}
TARGETS = [r"Software\Classes\*\shell", r"Software\Classes\Directory\shell"]


def launcher() -> tuple[str, str]:
    """(exe, префикс аргументов) для запуска приложения."""
    if getattr(sys, "frozen", False):
        return sys.executable, ""
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    app = Path(__file__).resolve().parent.parent / "app.py"
    return str(pyw if pyw.exists() else exe), f'"{app}"'


def register() -> None:
    import winreg
    exe, prefix = launcher()
    icon = exe if getattr(sys, "frozen", False) else str(Path(__file__).resolve().parent.parent / "assets" / "icon.ico")
    for base in TARGETS:
        for key, (text, args) in VERBS.items():
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\{key}") as k:
                winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, text)
                winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, icon)
                winreg.SetValueEx(k, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\{key}\command") as k:
                cmd = f'"{exe}" {prefix} {args} "%1"'.replace("  ", " ")
                winreg.SetValueEx(k, None, 0, winreg.REG_SZ, cmd)
    _sendto_shortcut(create=True, exe=exe, args=prefix, icon=icon)
    _notify_shell()


def unregister() -> None:
    import winreg
    for base in TARGETS:
        for key in VERBS:
            for sub in (rf"{base}\{key}\command", rf"{base}\{key}"):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
                except OSError:
                    pass
    _sendto_shortcut(create=False)
    _notify_shell()


def is_registered() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{TARGETS[0]}\MultiConverter.Open"):
            return True
    except OSError:
        return False


def _sendto_path() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "SendTo" / "MultiConverter.lnk"


def _sendto_shortcut(create: bool, exe: str = "", args: str = "", icon: str = "") -> None:
    lnk = _sendto_path()
    if not create:
        lnk.unlink(missing_ok=True)
        return
    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        sc = shell.CreateShortCut(str(lnk))
        sc.TargetPath = exe
        sc.Arguments = args
        sc.IconLocation = icon
        sc.Save()
    except Exception:  # noqa: BLE001 — ярлык необязателен
        pass


def _notify_shell() -> None:
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)  # SHCNE_ASSOCCHANGED
    except Exception:  # noqa: BLE001
        pass
