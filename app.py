"""Точка входа MultiConverter.

  MultiConverter.exe                       — открыть окно
  MultiConverter.exe file1 file2           — открыть окно с этими файлами
  MultiConverter.exe --to pdf --auto file  — сразу сконвертировать (так работает пункт
                                             «MultiConverter: в PDF» в Проводнике)
  MultiConverter.exe --register-shell      — добавить пункты в контекстное меню
  MultiConverter.exe --unregister-shell    — убрать их
  python app.py --cli main.py -t pdf       — режим командной строки (см. mc.bat)
  MultiConverter.exe --render-pdf job.json — служебный: встроенный Chromium печатает HTML в PDF
"""
from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    argv = sys.argv[1:]
    if argv and argv[0] == "--render-pdf":
        # Служебный режим: программа запускает сама себя, чтобы напечатать HTML в PDF
        from multiconverter.webengine_worker import main as worker_main
        return worker_main(argv[1:])
    if argv and argv[0] == "--cli":
        from multiconverter.cli import main as cli_main
        return cli_main(argv[1:])
    if "--register-shell" in argv:
        from multiconverter.shell_integration import register
        register()
        return 0
    if "--unregister-shell" in argv:
        from multiconverter.shell_integration import unregister
        unregister()
        return 0

    payload: dict = {"paths": [], "to": None, "auto": False}
    it = iter(argv)
    for a in it:
        if a == "--to":
            payload["to"] = next(it, None)
        elif a == "--auto":
            payload["auto"] = True
        else:
            payload["paths"].append(str(Path(a).resolve()))

    from multiconverter.gui import run
    return run(payload)


if __name__ == "__main__":
    sys.exit(main())
