"""Сжатие и склейка PDF на чистом Python (pypdf + Pillow), без внешних программ."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .registry import ConversionError, Progress, registry

# Уровень сжатия: (максимальная длинная сторона картинки в px, качество JPEG).
# None — картинки не трогаем, оптимизируем только структуру файла (без потерь).
LEVELS: dict[int, tuple[int, int] | None] = {
    1: None,
    2: (1800, 75),
    3: (1200, 55),
}
LEVEL_NAMES = {1: "Лёгкое (без потерь)", 2: "Среднее", 3: "Сильное"}


def _open_reader(path: Path):
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            # Многие файлы «зашифрованы» пустым паролем только ради запрета печати/копирования.
            if not reader.decrypt(""):
                raise ConversionError(f"{path.name}: PDF защищён паролем")
        return reader
    except PdfReadError as e:
        raise ConversionError(f"{path.name}: не удаётся прочитать PDF ({e})") from e


def _shrink_image(img, max_side: int, quality: int) -> bool:
    """Пережать одну картинку страницы. True, если заменили."""
    try:
        pil = img.image
    except Exception:  # noqa: BLE001 — экзотические фильтры (JBIG2, CCITT и т.п.)
        return False
    if pil is None or min(pil.size) < 48:
        return False
    # Прозрачность и палитру не трогаем: перекодирование в JPEG их сломает.
    if pil.mode not in ("RGB", "L", "CMYK"):
        return False
    w, h = pil.size
    longest = max(w, h)
    if longest > max_side:
        k = max_side / longest
        from PIL import Image
        pil = pil.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    if pil.mode == "CMYK":
        pil = pil.convert("RGB")
    try:
        img.replace(pil, quality=quality)
    except Exception:  # noqa: BLE001
        return False
    return True


def compress_pdf(src: Path, dst: Path, level: int, progress: Progress) -> Path:
    from pypdf import PdfWriter
    level = level if level in LEVELS else 2
    params = LEVELS[level]
    reader = _open_reader(src)
    writer = PdfWriter(clone_from=reader)
    pages = len(writer.pages)
    replaced = 0
    for i, page in enumerate(writer.pages, 1):
        if params:
            if i == 1 or i % 5 == 0 or i == pages:
                progress(f"Страница {i}/{pages}")
            for img in list(page.images):
                if _shrink_image(img, *params):
                    replaced += 1
        try:
            page.compress_content_streams()
        except Exception:  # noqa: BLE001
            pass
    # pypdf 7 renamed the arguments (remove_identicals → remove_duplicates,
    # remove_orphans → remove_unreferenced); support both.
    for kwargs in ({"remove_duplicates": True, "remove_unreferenced": True},
                   {"remove_identicals": True, "remove_orphans": True}):
        try:
            writer.compress_identical_objects(**kwargs)
            break
        except TypeError:
            continue
        except Exception:  # noqa: BLE001
            break
    tmp = dst.with_name(dst.name + ".part")
    with tmp.open("wb") as f:
        writer.write(f)
    before, after = src.stat().st_size, tmp.stat().st_size
    if after >= before:
        # Файл и так уже оптимален: не делаем хуже, отдаём копию оригинала.
        tmp.unlink()
        shutil.copyfile(src, dst)
        progress(f"Уже хорошо сжат ({before / 1024:.0f} КБ), оставил как есть")
    else:
        tmp.replace(dst)
        saved = 100 - after * 100 / before
        extra = f", пережато картинок: {replaced}" if params else ""
        progress(f"{before / 1024:.0f} КБ → {after / 1024:.0f} КБ (−{saved:.0f}%){extra}")
    return dst


def merge_pdfs(sources: list[tuple[Path, str]], dst: Path, options: dict,
               progress: Progress) -> Path:
    """Склеить файлы в один PDF в заданном порядке.

    sources — [(путь, формат)]. Не-PDF сначала превращаются в PDF обычной цепочкой
    конвертеров (docx → pdf, код → pdf, картинка → pdf…), закладка ставится на каждый файл.
    """
    from pypdf import PdfWriter
    if len(sources) < 2:
        raise ConversionError("Для склейки нужно хотя бы два файла")
    tmp_dir = Path(tempfile.mkdtemp(prefix="mconv_merge_"))
    writer = PdfWriter()
    bookmarks = options.get("merge_bookmarks", True)
    try:
        total = len(sources)
        for n, (path, fmt) in enumerate(sources, 1):
            progress(f"{n}/{total}: {path.name}")
            if fmt == "pdf":
                pdf_path = path
            else:
                pdf_path = tmp_dir / f"{n:03d}_{path.stem or path.name}.pdf"
                registry.run(path, fmt, "pdf", pdf_path, options, lambda m: progress(f"  {m}"))
            reader = _open_reader(pdf_path)
            title = path.name if path.is_file() else path.name + "/"
            writer.append(reader, outline_item=title if bookmarks else None)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("wb") as f:
            writer.write(f)
        progress(f"Склеено файлов: {total}, страниц: {len(writer.pages)}")
        return dst
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


__all__ = ["compress_pdf", "merge_pdfs", "LEVELS", "LEVEL_NAMES"]
