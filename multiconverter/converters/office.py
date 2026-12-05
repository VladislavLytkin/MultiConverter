"""Word / Excel / PowerPoint через COM — тот же движок, что «Сохранить как» в самом Office.

Поэтому качество как у Office: шрифты, колонтитулы, оглавления, закладки — всё на месте.
Каждая задача запускает свой скрытый экземпляр приложения и закрывает его в конце.
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from pathlib import Path

from ..core.engines import office_app_installed
from ..core.formats import EXCEL_IN, EXCEL_OUT, PPT_IN, PPT_OUT, WORD_IN, WORD_OUT
from ..core.registry import ConversionError, Converter

_locks = {"Word": threading.Lock(), "Excel": threading.Lock(), "PowerPoint": threading.Lock()}


@contextmanager
def com_app(prog_id: str):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    app = None
    try:
        app = win32com.client.DispatchEx(prog_id)
        yield app
    finally:
        if app is not None:
            try:
                app.Quit()
            except Exception:  # noqa: BLE001
                pass
        del app
        pythoncom.CoUninitialize()


def _abs(p: Path) -> str:
    return str(p.resolve())


class _OfficeConverter(Converter):
    prog_id = ""
    app_name = ""
    cost = 3

    @property
    def requires(self):  # type: ignore[override]
        return f"Microsoft {self.app_name}"

    def available(self) -> bool:
        return office_app_installed(self.prog_id)


# ------------------------------------------------------------------ Word
WORD_SAVE = {"docx": 16, "doc": 0, "rtf": 6, "odt": 23, "txt": 7, "html": 10}


class WordConverter(_OfficeConverter):
    name = "Word"
    prog_id = "Word.Application"
    app_name = "Word"
    inputs = frozenset(WORD_IN)
    outputs = frozenset(WORD_OUT)

    def can(self, src, dst):
        if src == dst or src not in self.inputs or dst not in self.outputs:
            return False
        if src in ("txt", "html") and dst in ("txt", "html"):
            return False
        return True

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        if src_fmt == "pdf":
            progress("Word распознаёт PDF (это может занять время, сложная вёрстка может поплыть)…")
        with _locks["Word"], com_app(self.prog_id) as word:
            word.Visible = False
            word.DisplayAlerts = 0
            doc = word.Documents.Open(_abs(src), ConfirmConversions=False, ReadOnly=True,
                                      AddToRecentFiles=False, Visible=False)
            try:
                if dst_fmt in ("pdf", "xps"):
                    doc.ExportAsFixedFormat(OutputFileName=_abs(dst),
                                            ExportFormat=17 if dst_fmt == "pdf" else 18,
                                            OpenAfterExport=False, OptimizeFor=0,
                                            CreateBookmarks=1, DocStructureTags=True)
                elif dst_fmt == "txt":
                    doc.SaveAs2(_abs(dst), FileFormat=7, Encoding=65001)
                else:
                    doc.SaveAs2(_abs(dst), FileFormat=WORD_SAVE[dst_fmt])
            finally:
                doc.Close(SaveChanges=0)
        return dst


# ------------------------------------------------------------------ Excel
EXCEL_SAVE = {"xlsx": 51, "xls": 56, "ods": 60, "csv": 62, "html": 44}


class ExcelConverter(_OfficeConverter):
    name = "Excel"
    prog_id = "Excel.Application"
    app_name = "Excel"
    inputs = frozenset(EXCEL_IN)
    outputs = frozenset(EXCEL_OUT)

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        with _locks["Excel"], com_app(self.prog_id) as xl:
            xl.Visible = False
            xl.DisplayAlerts = False
            xl.ScreenUpdating = False
            wb = xl.Workbooks.Open(_abs(src), UpdateLinks=0, ReadOnly=True)
            try:
                if dst_fmt in ("pdf", "xps"):
                    if options.get("excel_fit_width", True):
                        progress("Подгоняю листы по ширине страницы…")
                        for ws in wb.Worksheets:
                            try:
                                ps = ws.PageSetup
                                ps.Zoom = False
                                ps.FitToPagesWide = 1
                                ps.FitToPagesTall = False
                            except Exception:  # noqa: BLE001 — у листа может не быть принтера
                                pass
                    wb.ExportAsFixedFormat(0 if dst_fmt == "pdf" else 1, _abs(dst))
                else:
                    if dst_fmt == "csv" and wb.Worksheets.Count > 1:
                        progress("CSV хранит только один лист — сохраняю активный")
                    wb.SaveAs(_abs(dst), FileFormat=EXCEL_SAVE[dst_fmt])
            finally:
                wb.Close(SaveChanges=False)
        return dst


# ------------------------------------------------------------------ PowerPoint
PPT_SAVE = {"pdf": 32, "xps": 33, "pptx": 24, "ppt": 1, "odp": 35}


class PowerPointConverter(_OfficeConverter):
    name = "PowerPoint"
    prog_id = "PowerPoint.Application"
    app_name = "PowerPoint"
    inputs = frozenset(PPT_IN)
    outputs = frozenset(PPT_OUT)

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        with _locks["PowerPoint"], com_app(self.prog_id) as ppt:
            pres = ppt.Presentations.Open(_abs(src), ReadOnly=True, Untitled=False, WithWindow=False)
            try:
                if dst_fmt == "mp4":
                    progress("PowerPoint рендерит видео…")
                    pres.CreateVideo(_abs(dst), True, 5, 1080, 30, 85)
                    while True:   # 1 — идёт, 2 — в очереди, 3 — готово, 4 — ошибка
                        status = pres.CreateVideoStatus
                        if status == 3:
                            break
                        if status == 4:
                            raise ConversionError("PowerPoint не смог создать видео")
                        time.sleep(1)
                else:
                    pres.SaveAs(_abs(dst), PPT_SAVE[dst_fmt])
            finally:
                pres.Close()
        return dst
