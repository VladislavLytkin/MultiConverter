"""PDF → «PDF (сжатый)». Работает и в цепочках: docx → pdf → pdf-small."""
from __future__ import annotations

from ..core.pdf_tools import compress_pdf
from ..core.registry import Converter


class PdfCompress(Converter):
    name = "Сжатие PDF"
    inputs = frozenset({"pdf"})
    outputs = frozenset({"pdf-small"})

    def available(self) -> bool:
        try:
            import pypdf  # noqa: F401
            return True
        except ImportError:
            return False

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        return compress_pdf(src, dst, int(options.get("pdf_compress_level", 2)), progress)
