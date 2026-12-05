"""Запуск графического интерфейса (Windows, macOS, Linux)."""
from __future__ import annotations

import sys


def run(payload: dict) -> int:
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from .. import APP_NAME
    from ..core.paths import assets_dir
    from .single_instance import InstanceServer, send_to_running

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setDesktopFileName("multiconverter")       # Linux: окно ↔ значок из .desktop-файла
    icon = assets_dir() / ("icon.ico" if sys.platform == "win32" else "icon.png")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))

    # macOS: «Открыть с помощью», перетаскивание на значок в Dock — приходят событием FileOpen
    pending: list[str] = []
    state: dict = {"win": None}

    class FileOpenFilter(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.FileOpen and ev.file():
                if state["win"] is not None:
                    state["win"].handle_payload({"paths": [ev.file()]})
                else:
                    pending.append(ev.file())
                return True
            return False

    file_filter = FileOpenFilter()
    app.installEventFilter(file_filter)

    # Уже запущен? Передаём файлы ему и выходим.
    if send_to_running(payload):
        return 0
    server = InstanceServer()
    if not server.listen() and send_to_running(payload, 1500):
        return 0   # кто-то успел стартовать одновременно с нами

    from .main_window import MainWindow
    win = MainWindow()
    state["win"] = win
    server.received.connect(win.handle_payload)
    win.show()
    app.processEvents()
    paths = list(payload.get("paths") or []) + pending
    if paths:
        win.handle_payload({**payload, "paths": paths})
    return app.exec()
