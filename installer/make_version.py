"""Готовит данные о версии для сборки.

  python make_version.py <папка>

Пишет в <папка>:
  version.txt       — номер версии одной строкой (для build-скриптов и Inno Setup)
  version_info.txt  — ресурс версии для PyInstaller: «Свойства → Подробно» у MultiConverter.exe
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
init = (ROOT / "multiconverter" / "__init__.py").read_text(encoding="utf-8")
version = re.search(r'__version__\s*=\s*"([^"]+)"', init).group(1)
author = re.search(r'AUTHOR\s*=\s*"([^"]+)"', init).group(1)
nums = [int(x) for x in re.findall(r"\d+", version)][:4]
nums += [0] * (4 - len(nums))
tup = tuple(nums)

VERSION_INFO = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={tup}, prodvers={tup}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', '{author}'),
        StringStruct('FileDescription', 'MultiConverter - file converter'),
        StringStruct('FileVersion', '{version}'),
        StringStruct('InternalName', 'MultiConverter'),
        StringStruct('LegalCopyright', 'Made by {author}'),
        StringStruct('OriginalFilename', 'MultiConverter.exe'),
        StringStruct('ProductName', 'MultiConverter'),
        StringStruct('ProductVersion', '{version}')])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""

out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
out.mkdir(parents=True, exist_ok=True)
(out / "version_info.txt").write_text(VERSION_INFO, encoding="utf-8")
(out / "version.txt").write_text(version, encoding="ascii")
print(version)
