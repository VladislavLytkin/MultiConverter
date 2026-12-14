"""HTML / SVG → PDF встроенным Chromium из Qt WebEngine — без Edge, Chrome и других программ.

Как это работает:
  1) пишем задание во временный JSON;
  2) запускаем самого себя в режиме рендерера (multiconverter/webengine_worker.py): он
     открывает страницу, ждёт формулы KaTeX, шрифты и картинки и печатает PDF;
  3) по заголовкам страницы добавляем в PDF закладки (Qt сам их не делает).

Отдельный процесс нужен потому, что Qt WebEngine живёт только в главном потоке своего
приложения, а конвертации идут параллельно в фоне и в режиме командной строки.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ..core.registry import ConversionError, Converter

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

LOAD_TIMEOUT = 120      # сколько ждать загрузки страницы (потом печатаем что есть)
PRINT_TIMEOUT = 900     # сколько ждать сам PDF (огромные проекты/ноутбуки)
MARGINS_MM = (12, 11, 14, 11)   # как в @page из html_common.page_css: сверху, справа, снизу, слева

NO_ENGINE = ("Нет встроенного движка PDF (Qt WebEngine). Переустанови программу "
             "или в исходниках выполни: pip install -r requirements.txt")


def webengine_available() -> bool:
    try:
        return importlib.util.find_spec("PySide6.QtWebEngineCore") is not None
    except (ImportError, ValueError):
        return False


def webengine_version() -> str:
    """Версия встроенного Chromium — для окна «Найденные движки». Модуль не загружаем."""
    if not webengine_available():
        return ""
    try:
        from importlib.metadata import version
        return f"Qt WebEngine {version('PySide6-WebEngine')}"
    except Exception:  # noqa: BLE001 — в собранной программе метаданных пакета может не быть
        return "Qt WebEngine"


def _kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=CREATE_NO_WINDOW)
    else:
        proc.kill()
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        pass


def _worker_command(job: Path, extra_env: dict | None = None) -> tuple[list[str], dict]:
    """Команда запуска рендерера: собранная программа запускает сама себя с --render-pdf."""
    env = {**os.environ, **(extra_env or {})}
    if getattr(sys, "frozen", False):
        return [sys.executable, "--render-pdf", str(job)], env
    root = str(Path(__file__).resolve().parent.parent.parent)   # папка, где лежит пакет
    env["PYTHONPATH"] = root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return [sys.executable, "-m", "multiconverter.webengine_worker", str(job)], env


def _attempts() -> list[tuple[str, dict]]:
    """Варианты запуска рендерера по очереди: («экран» Qt, доп. переменные окружения).
    offscreen — без окон и без значка в Dock. В Linux песочница Chromium может не запуститься
    (Ubuntu 23.10+ ограничивает её через AppArmor) — тогда повторяем без неё: страница
    собрана самой программой из файлов пользователя. В конце — обычный режим Qt."""
    forced = os.environ.get("MCONV_QPA")
    if forced:
        return [(forced, {})]
    out = [("offscreen", {})]
    if sys.platform.startswith("linux") and not os.environ.get("QTWEBENGINE_DISABLE_SANDBOX"):
        out.append(("offscreen", {"QTWEBENGINE_DISABLE_SANDBOX": "1"}))
    out.append(("", {}))
    return out


def _run_worker(cfg: dict, work: Path, progress, extra_env: dict | None = None) -> dict:
    job = work / "job.json"
    status = Path(cfg["status"])
    job.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    cmd, env = _worker_command(job, extra_env)
    status.unlink(missing_ok=True)
    with (work / "worker.log").open("w+b") as log:
        proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                shell=False, creationflags=CREATE_NO_WINDOW)
        try:
            proc.wait(LOAD_TIMEOUT + PRINT_TIMEOUT + 60)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            raise ConversionError(f"Встроенный Chromium не уложился в {LOAD_TIMEOUT + PRINT_TIMEOUT} с")
        finally:
            _kill_tree(proc)
        if status.exists():
            return json.loads(status.read_text(encoding="utf-8"))
        log.seek(0)
        tail = log.read().decode("utf-8", "replace").strip().splitlines()[-6:]
    return {"ok": False, "crashed": True,
            "error": f"рендерер завершился с кодом {proc.returncode}. " + " | ".join(tail)}


def html_to_pdf(src: Path, dst: Path, progress=lambda m: None, options: dict | None = None) -> Path:
    if not webengine_available():
        raise ConversionError(NO_ENGINE)
    options = options or {}
    dst = dst.resolve()
    if dst.exists():
        dst.unlink()
    work = Path(tempfile.mkdtemp(prefix="mconv_pdf_"))
    try:
        base = {
            "src": str(Path(src).resolve()),
            "dst": str(dst),
            "status": str(work / "status.json"),
            "paper": options.get("paper", "A4"),
            "landscape": bool(options.get("landscape", False)),
            "margins_mm": MARGINS_MM,
            "load_timeout": LOAD_TIMEOUT,
            "print_timeout": PRINT_TIMEOUT,
        }
        errors = []
        res: dict = {}
        for platform, extra_env in _attempts():
            res = _run_worker({**base, "platform": platform}, work, progress, extra_env)
            if res.get("ok") or not res.get("crashed"):
                break           # сработало или «честная» ошибка страницы — повторять незачем
            mode = (platform or "обычный режим") + (" без песочницы" if extra_env else "")
            errors.append(f"{mode}: {res.get('error')}")
        if not res.get("ok"):
            detail = "; ".join(errors) if res.get("crashed") else res.get("error", "")
            raise ConversionError(f"Не удалось сделать PDF: {detail}")
        for note in res.get("notes", []):
            progress(note.capitalize())
        if not dst.exists() or dst.stat().st_size == 0:
            raise ConversionError("Встроенный Chromium вернул пустой PDF")
        if res.get("headings"):
            try:
                add_outline(dst, res["headings"])
            except Exception as e:  # noqa: BLE001 — без закладок PDF всё равно годится
                progress(f"Закладки не добавлены: {e}")
        return dst
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --------------------------------------------------------------------- закладки
_SPACES = re.compile(r"\s+")


_INVISIBLE = {"\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad"}


def _skip(ch: str) -> bool:
    return ch.isspace() or ch in _INVISIBLE


def _compact(text: str) -> str:
    """Текст без пробелов и переносов, в нижнем регистре. pdfium иногда отдаёт текст
    страницы «по букве на строку», поэтому сравниваем без пробельных символов вообще."""
    return "".join(ch for ch in text.lower() if not _skip(ch))


def _needles(title: str, context: str) -> list[str]:
    """Что искать: заголовок вместе с началом следующего текста (так он не спутается с той
    же строкой в оглавлении), потом заголовок отдельно, потом его начало."""
    t = _compact(title)
    ctx = _compact(context)
    out = []
    # Чем короче контекст, тем меньше шанс, что его «перемешают» формулы или колонтитул
    for k in (24, 12, 6):
        if len(ctx) >= k or (ctx and k == 6):
            out.append(t + ctx[:k])
    out.append(t)
    if len(t) > 32:
        out.append(t[:32])
    return [x for x in out if len(x) >= 2]


def add_outline(pdf: Path, headings: list) -> int:
    """Закладки PDF из заголовков h1–h6. Каждый заголовок ищем в тексте страниц по порядку,
    начиная с места, где нашли предыдущий. Возвращает число добавленных закладок."""
    import pypdfium2 as pdfium
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import Fit

    data = pdf.read_bytes()
    doc = pdfium.PdfDocument(data)          # из памяти — чтобы файл не был занят (Windows)
    found: list[tuple[int, str, int, float]] = []   # уровень, заголовок, страница, y
    try:
        n = len(doc)
        pages: dict[int, tuple] = {}

        def page_info(i):
            """(страница, textpage, высота, сжатый текст, индексы символов сжатого текста)."""
            if i not in pages:
                pg = doc[i]
                tp = pg.get_textpage()
                raw = tp.get_text_range()
                chars, index = [], []
                for k, ch in enumerate(raw):
                    if not _skip(ch):
                        low = ch.lower()
                        chars.append(low)
                        index.extend([k] * len(low))
                pages[i] = (pg, tp, pg.get_height(), "".join(chars), index)
            return pages[i]

        cur_page, cur_pos = 0, -1
        for item in headings:
            try:
                level, title = int(item[0]), str(item[1])
                context = str(item[2]) if len(item) > 2 else ""
            except (TypeError, ValueError, IndexError):
                continue
            hit = None
            for needle in _needles(title, context):
                for p in range(cur_page, min(n, cur_page + 50)):   # дальше 50 страниц не ищем
                    text = page_info(p)[3]
                    pos = text.find(needle, cur_pos + 1 if p == cur_page else 0)
                    if pos >= 0:
                        hit = (p, pos)
                        break
                if hit:
                    break
            if not hit:
                continue
            p, pos = hit
            _pg, tp, height, _text, index = page_info(p)
            try:
                top = tp.get_charbox(index[pos])[3]
            except Exception:  # noqa: BLE001
                top = height
            found.append((level, _SPACES.sub(" ", title).strip(), p, min(height, top + 6)))
            cur_page, cur_pos = p, pos
    finally:
        for pg, tp, *_rest in pages.values():
            tp.close()
            pg.close()
        doc.close()

    if not found:
        return 0
    from io import BytesIO
    writer = PdfWriter(clone_from=PdfReader(BytesIO(data)))
    stack: list[tuple[int, object]] = []      # (уровень, закладка-родитель)
    for level, title, page, top in found:
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent = stack[-1][1] if stack else None
        item = writer.add_outline_item(title, page, parent=parent, fit=Fit.xyz(top=top))
        stack.append((level, item))
    part = pdf.with_name(pdf.name + ".part")
    with part.open("wb") as f:
        writer.write(f)
    for _ in range(5):          # Windows: антивирус может на миг занять только что записанный файл
        try:
            part.replace(pdf)
            break
        except PermissionError:
            time.sleep(0.3)
    else:
        part.unlink(missing_ok=True)
        raise RuntimeError("файл занят другой программой")
    return len(found)


class HtmlToPdf(Converter):
    name = "HTML → PDF"
    inputs = frozenset({"html", "svg"})
    outputs = frozenset({"pdf"})
    requires = "встроенный движок Qt WebEngine (входит в программу)"

    def available(self) -> bool:
        return webengine_available()

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        progress("Рендер PDF встроенным Chromium…")
        return html_to_pdf(src, dst, progress, options)
