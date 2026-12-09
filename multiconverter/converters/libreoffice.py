"""Документы Office через LibreOffice (soffice --headless --convert-to).

Нужен на macOS и Linux, где нет Microsoft Office с COM. В Windows с установленным Office
этот путь «дороже» и выбирается, только если Office не умеет нужное преобразование.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from ..core.engines import checked_executable, find_libreoffice
from ..core.registry import ConversionError, Converter

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

DOCS = {"doc", "docx", "docm", "dotx", "rtf", "odt", "html", "txt"}
SHEETS = {"xls", "xlsx", "xlsm", "xlsb", "ods", "csv"}
SLIDES = {"ppt", "pptx", "pptm", "pps", "ppsx", "odp"}

# Целевой формат → аргумент --convert-to (расширение:фильтр[:параметры])
FILTERS = {
    "docs": {"pdf": "pdf:writer_pdf_Export", "docx": "docx:MS Word 2007 XML", "doc": "doc:MS Word 97",
             "odt": "odt", "rtf": "rtf", "txt": "txt:Text (encoded):UTF8", "html": "html:HTML (StarWriter)"},
    "sheets": {"pdf": "pdf:calc_pdf_Export", "xlsx": "xlsx:Calc MS Excel 2007 XML", "xls": "xls:MS Excel 97",
               "ods": "ods", "csv": "csv:Text - txt - csv (StarCalc):44,34,76", "html": "html:HTML (StarCalc)"},
    "slides": {"pdf": "pdf:impress_pdf_Export", "pptx": "pptx:Impress MS PowerPoint 2007 XML",
               "ppt": "ppt:MS PowerPoint 97", "odp": "odp"},
}

_lock = threading.Lock()   # один общий профиль LibreOffice — конвертируем по очереди


def _family(fmt: str) -> str | None:
    for name, exts in (("docs", DOCS), ("sheets", SHEETS), ("slides", SLIDES)):
        if fmt in exts:
            return name
    return None


def _profile_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    d = base / "MultiConverter" / "libreoffice-profile"
    d.mkdir(parents=True, exist_ok=True)
    return d


class LibreOfficeConverter(Converter):
    name = "LibreOffice"
    inputs = frozenset(DOCS | SHEETS | SLIDES)
    outputs = frozenset({f for fam in FILTERS.values() for f in fam})
    cost = 4            # MS Office (cost 3), если он есть, выбирается раньше
    requires = "LibreOffice"

    def available(self) -> bool:
        return find_libreoffice() is not None

    def can(self, src: str, dst: str) -> bool:
        fam = _family(src)
        return bool(fam) and src != dst and dst in FILTERS[fam]

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        try:
            soffice = checked_executable(find_libreoffice(), "LibreOffice")
        except ValueError as e:
            raise ConversionError(str(e)) from e
        filt = FILTERS[_family(src_fmt)][dst_fmt]
        out_dir = Path(tempfile.mkdtemp(prefix="mconv_lo_"))
        cmd = [soffice, "--headless", "--norestore", "--nolockcheck", "--nodefault",
               f"-env:UserInstallation={_profile_dir().as_uri()}",
               "--convert-to", filt, "--outdir", str(out_dir), str(src.resolve())]
        try:
            with _lock:
                progress("LibreOffice конвертирует…")
                try:
                    proc = subprocess.run(cmd, capture_output=True, timeout=600,
                                          shell=False, creationflags=CREATE_NO_WINDOW)
                except subprocess.TimeoutExpired as e:
                    raise ConversionError("LibreOffice не уложился в 10 минут") from e
            produced = list(out_dir.glob(f"*.{dst_fmt}"))
            if not produced:
                err = (proc.stderr or proc.stdout).decode("utf-8", "replace").strip()[-500:]
                raise ConversionError(f"LibreOffice не создал файл (код {proc.returncode}). {err}")
            shutil.move(str(produced[0]), str(dst))
            return dst
        finally:
            shutil.rmtree(out_dir, ignore_errors=True)
