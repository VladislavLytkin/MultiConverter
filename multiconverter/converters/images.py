"""Картинки через Pillow (AVIF он читает сам, HEIC с iPhone — через pi-heif) и PDF → картинки через pdfium."""
from __future__ import annotations


from ..core.formats import IMAGE_IN, IMAGE_OUT
from ..core.registry import ConversionError, Converter

# pi-heif — только чтение HEIC (libheif + libde265, LGPL). pillow-heif умеет ещё и записывать,
# но везёт кодировщик x265 под GPL, а записывать HEIC программа не умеет. Его берём, только
# если pi-heif не установлен (например, в старом окружении).
try:
    import pi_heif as _heif
except ImportError:
    try:
        import pillow_heif as _heif
    except ImportError:
        _heif = None
if _heif is not None:
    _heif.register_heif_opener()
HEIF = _heif is not None

PIL_FORMAT = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP", "bmp": "BMP", "tiff": "TIFF",
              "ico": "ICO", "gif": "GIF", "pdf": "PDF"}


def _flatten(im, bg=(255, 255, 255)):
    """Убрать прозрачность (для JPEG/PDF/BMP) — подложить белый фон."""
    from PIL import Image
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        base = Image.new("RGB", im.size, bg)
        base.paste(im, mask=im.split()[-1])
        return base
    return im.convert("RGB") if im.mode != "RGB" else im


class ImageConverter(Converter):
    name = "Pillow"
    inputs = frozenset(IMAGE_IN if HEIF else IMAGE_IN - {"heic", "heif"})
    outputs = frozenset(IMAGE_OUT)

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        from PIL import Image, ImageOps, ImageSequence
        try:
            im = Image.open(src)
        except Exception as e:  # noqa: BLE001
            raise ConversionError(f"Не удалось открыть картинку: {e}") from e
        fmt = PIL_FORMAT[dst_fmt]
        frames = getattr(im, "n_frames", 1)
        if frames > 1 and dst_fmt in ("gif", "webp", "pdf", "tiff"):
            seq = [f.copy() for f in ImageSequence.Iterator(im)]
            if dst_fmt == "pdf":
                seq = [_flatten(f) for f in seq]
            seq[0].save(dst, fmt, save_all=True, append_images=seq[1:],
                        duration=im.info.get("duration", 100), loop=0)
            return dst
        im = ImageOps.exif_transpose(im)
        kwargs = {}
        if dst_fmt in ("jpg", "bmp", "pdf"):
            im = _flatten(im)
        if dst_fmt == "jpg":
            kwargs.update(quality=int(options.get("jpeg_quality", 90)), optimize=True, progressive=True)
        elif dst_fmt == "webp":
            kwargs.update(quality=int(options.get("jpeg_quality", 90)), method=6)
        elif dst_fmt == "png":
            kwargs.update(optimize=True)
        elif dst_fmt == "ico":
            im = im.convert("RGBA")
            sizes = [s for s in (16, 24, 32, 48, 64, 128, 256) if s <= max(im.size)] or [16]
            kwargs.update(sizes=[(s, s) for s in sizes])
        elif dst_fmt == "pdf":
            kwargs.update(resolution=float(options.get("pdf_dpi", 150)))
        elif dst_fmt == "gif" and im.mode not in ("P", "L"):
            im = im.convert("RGBA") if "A" in im.mode else im.convert("RGB")
        im.save(dst, fmt, **kwargs)
        return dst


class PdfToImages(Converter):
    """PDF → PNG/JPG. Одна страница — один файл; много страниц — папка с файлами."""
    name = "PDF → картинки"
    inputs = frozenset({"pdf"})
    outputs = frozenset({"png", "jpg"})
    terminal = True   # результат может быть папкой, поэтому дальше по цепочке не идём

    def available(self) -> bool:
        try:
            import pypdfium2  # noqa: F401
            return True
        except ImportError:
            return False

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(str(src))
        scale = float(options.get("pdf_dpi", 150)) / 72
        n = len(pdf)
        target_dir = dst.parent if n == 1 else dst.with_suffix("")
        target_dir.mkdir(parents=True, exist_ok=True)
        fmt = PIL_FORMAT[dst_fmt]
        for i in range(n):
            progress(f"Страница {i + 1}/{n}")
            img = pdf[i].render(scale=scale).to_pil()
            out = dst if n == 1 else target_dir / f"{dst.stem}_{i + 1:03d}.{dst_fmt}"
            if dst_fmt == "jpg":
                img = _flatten(img)
                img.save(out, fmt, quality=int(options.get("jpeg_quality", 90)))
            else:
                img.save(out, fmt)
        pdf.close()
        return dst if n == 1 else target_dir
