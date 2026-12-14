"""Собирает тексты лицензий для готовой программы — их нужно класть рядом с библиотеками.

  python collect_licenses.py <папка>

Кладёт в <папка>:
  LICENSE, THIRD_PARTY_NOTICES.md   — из корня проекта
  LGPL-3.0.txt, GPL-3.0.txt          — для Qt / PySide6 (в их пакетах текстов лицензий нет)
  Python-LICENSE.txt                 — лицензия самого Python
  <пакет>/…                          — тексты лицензий из установленных пакетов

Сборка подключает эту папку к программе как licenses/ (installer/build_release.py,
а также build.sh и _build_exe.bat для сборки дома).
"""
from __future__ import annotations

import shutil
import sys
import sysconfig
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PACKAGES = ["PySide6_Essentials", "PySide6_Addons", "PySide6_WebEngine", "shiboken6",
            "Pygments", "Markdown", "pathspec", "Pillow", "pi-heif", "pypdfium2", "pypdf",
            "pywin32"]
KEYWORDS = ("licen", "copying", "notice", "authors")


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    out = Path(sys.argv[1])
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / name, out / name)
    for f in (ROOT / "licenses").glob("*.txt"):
        shutil.copy2(f, out / f.name)

    # Лицензия Python: в Windows лежит рядом с python.exe, в macOS/Linux — в папке стандартной библиотеки
    for cand in (Path(sys.base_prefix) / "LICENSE.txt", Path(sysconfig.get_paths()["stdlib"]) / "LICENSE.txt"):
        if cand.is_file():
            shutil.copy2(cand, out / "Python-LICENSE.txt")
            break

    copied = 0
    for pkg in PACKAGES:
        try:
            dist = distribution(pkg)
        except PackageNotFoundError:
            continue                    # pywin32 есть только в Windows
        for rel in dist.files or []:
            if not any(k in part.lower() for part in rel.parts for k in KEYWORDS):
                continue
            src = Path(dist.locate_file(rel))
            if not src.is_file() or src.suffix in (".py", ".pyc", ".pyi"):
                continue
            dst = out / pkg / rel.name
            dst.parent.mkdir(exist_ok=True)
            if dst.exists():                         # одинаковые имена из разных подпапок
                dst = dst.with_name(f"{rel.parent.name}-{rel.name}")
            shutil.copy2(src, dst)
            copied += 1
    print(f"licenses: {copied} файлов из пакетов → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
