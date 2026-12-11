"""Командная строка: mc main.py -t pdf  |  mc big.pdf -t pdf-small  |  mc a.pdf b.docx --merge-to all.pdf"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .converters import load_all
from .converters.html_common import DEFAULT_OPTIONS
from .core.engines import engines_report
from .core.formats import detect, normalize
from .core.jobs import Job


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="mc", description="MultiConverter — конвертер файлов")
    p.add_argument("inputs", nargs="*", type=Path, help="файлы или папки")
    p.add_argument("-t", "--to", help="целевой формат: pdf, docx, png…")
    p.add_argument("-o", "--out-dir", type=Path, help="куда сохранять (по умолчанию рядом)")
    p.add_argument("--theme", help="тема подсветки (default, monokai, github-dark…)")
    p.add_argument("--font-size", type=float)
    p.add_argument("--landscape", action="store_true")
    p.add_argument("--no-wrap", action="store_true")
    p.add_argument("--no-line-numbers", action="store_true")
    p.add_argument("--merge-to", type=Path, metavar="ФАЙЛ.pdf",
                   help="склеить все входы (PDF и всё, что превращается в PDF) в один PDF")
    p.add_argument("--compress-level", type=int, choices=(1, 2, 3), default=2,
                   help="сила сжатия для -t pdf-small: 1 без потерь, 2 среднее, 3 сильное")
    p.add_argument("--overwrite", action="store_true", help="перезаписывать существующие файлы")
    p.add_argument("--list", action="store_true", help="показать, во что можно сконвертировать входы")
    p.add_argument("--engines", action="store_true", help="какие движки найдены")
    p.add_argument("--version", action="version", version=f"MultiConverter {__version__}")
    a = p.parse_args(argv)

    reg = load_all()
    if a.engines:
        for name, ok, info in engines_report():
            print(f"[{'+' if ok else '-'}] {name}: {info}")
        return 0
    if not a.inputs:
        p.print_help()
        return 1

    options = dict(DEFAULT_OPTIONS)
    if a.theme:
        options["theme"] = a.theme
    if a.font_size:
        options["font_size"] = a.font_size
    options["landscape"] = a.landscape
    options["wrap"] = not a.no_wrap
    options["line_numbers"] = not a.no_line_numbers
    options["overwrite"] = a.overwrite
    options["pdf_compress_level"] = a.compress_level

    if a.merge_to:
        from .core.pdf_tools import merge_pdfs
        items = []
        for src in a.inputs:
            if not src.exists():
                print(f"✗ {src}: не найден", file=sys.stderr)
                return 1
            items.append((src, detect(src)))
        try:
            res = merge_pdfs(items, a.merge_to, options, lambda m: print(f"  · {m}"))
        except Exception as e:  # noqa: BLE001
            print(f"✗ склейка: {e}", file=sys.stderr)
            return 1
        print(f"✓ {res}")
        return 0

    code = 0
    for src in a.inputs:
        if not src.exists():
            print(f"✗ {src}: не найден", file=sys.stderr)
            code = 1
            continue
        fmt = detect(src)
        if a.list or not a.to:
            print(f"{src} [{fmt}] → {', '.join(reg.targets(fmt)) or 'нечем конвертировать'}")
            continue
        job = Job(src=src, src_fmt=fmt, dst_fmt=normalize(a.to))
        try:
            res = job.run(options, a.out_dir, lambda m: print(f"  · {m}"))
            print(f"✓ {src} → {res}")
        except Exception as e:  # noqa: BLE001
            print(f"✗ {src}: {job.error or e}", file=sys.stderr)
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
