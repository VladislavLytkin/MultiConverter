"""Общие куски HTML: стили страницы для печати, подсветка кода, чтение текста."""
from __future__ import annotations

import html
import re
from pathlib import Path

from pygments import lex
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name, get_lexer_for_filename
from pygments.styles import get_all_styles, get_style_by_name
from pygments.util import ClassNotFound

DEFAULT_OPTIONS = {
    "theme": "default",
    "font": "JetBrains Mono, Cascadia Code, Consolas, SF Mono, Menlo, DejaVu Sans Mono, Ubuntu Mono",
    "font_size": 8.5,
    "line_numbers": True,
    "wrap": True,
    "landscape": False,
    "paper": "A4",
    "page_numbers": True,
    "header": True,
    "tab_size": 4,
    # Режим проекта
    "new_page_per_file": True,
    "use_gitignore": True,
    "max_file_kb": 512,
    "extra_excludes": "",
    "include_tree": True,
    # Office
    "excel_fit_width": True,
    # Картинки
    "jpeg_quality": 90,
    "pdf_dpi": 150,
    # PDF-инструменты
    "pdf_compress_level": 2,
    "merge_bookmarks": True,
}

# Темы, которые хорошо выглядят и на экране, и на печати (остальные тоже доступны).
PREFERRED_THEMES = ["default", "friendly", "vs", "xcode", "solarized-light", "github-dark",
                    "monokai", "one-dark", "dracula", "nord", "material", "lightbulb"]


def available_themes() -> list[str]:
    all_styles = set(get_all_styles())
    first = [t for t in PREFERRED_THEMES if t in all_styles]
    return first + sorted(all_styles - set(first))


def opt(options: dict, key: str):
    return options.get(key, DEFAULT_OPTIONS[key])


def read_text(path: Path) -> tuple[str, str]:
    """Прочитать текстовый файл, угадав кодировку (UTF-8, затем cp1251 для старых
    русских файлов, затем latin-1, который читает что угодно)."""
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace"), "utf-16"
    try:
        return raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        text = raw.decode("cp1251")
        printable = sum(c.isprintable() or c in "\r\n\t" for c in text)
        if printable >= 0.95 * max(1, len(text)):
            return text, "cp1251"
    except UnicodeDecodeError:
        pass
    return raw.decode("latin-1", errors="replace"), "latin-1"


def is_binary(path: Path, sniff: int = 8192) -> bool:
    try:
        with path.open("rb") as f:
            chunk = f.read(sniff)
    except OSError:
        return True
    return b"\x00" in chunk and not chunk.startswith((b"\xff\xfe", b"\xfe\xff"))


def pick_lexer(filename: str, code: str):
    lower = filename.lower()
    if lower.endswith((".txt", ".log")):
        return TextLexer()
    try:
        return get_lexer_for_filename(filename, code, stripnl=False)
    except ClassNotFound:
        pass
    special = {"dockerfile": "docker", "makefile": "make", "cmakelists.txt": "cmake",
               "jenkinsfile": "groovy", "gemfile": "ruby", "rakefile": "ruby", "vagrantfile": "ruby"}
    if lower in special:
        return get_lexer_by_name(special[lower], stripnl=False)
    return TextLexer(stripnl=False)


def highlight_lines(code: str, lexer, tab_size: int) -> list[str]:
    """Подсветить код и вернуть HTML построчно (Pygments закрывает span'ы на каждой строке)."""
    code = code.replace("\r\n", "\n").replace("\r", "\n").expandtabs(tab_size)
    if not code.endswith("\n"):
        code += "\n"
    fmt = HtmlFormatter(nowrap=True)
    out = []

    class _Sink:
        def write(self, s):
            out.append(s)

    fmt.format(lex(code, lexer), _Sink())
    lines = "".join(out).split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def code_block(code: str, filename: str, options: dict) -> tuple[str, int]:
    """HTML-таблица «номер строки | код». Возвращает (html, число строк)."""
    lexer = pick_lexer(filename, code)
    lines = highlight_lines(code, lexer, int(opt(options, "tab_size")))
    numbers = opt(options, "line_numbers")
    rows = []
    for i, line in enumerate(lines, 1):
        ln = f'<td class="ln">{i}</td>' if numbers else ""
        rows.append(f"<tr>{ln}<td class=\"lc\">{line or ' '}</td></tr>")
    return f'<table class="code">{"".join(rows)}</table>', len(lines)


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 1.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


SANS = ('"Segoe UI", -apple-system, BlinkMacSystemFont, "Ubuntu", "Noto Sans", "DejaVu Sans", '
        '"Helvetica Neue", Arial, sans-serif')


def page_css(options: dict, title: str) -> str:
    """CSS страницы: размер бумаги, поля, номера страниц, шрифт, тема подсветки."""
    theme = opt(options, "theme")
    try:
        style = get_style_by_name(theme)
    except ClassNotFound:
        style = get_style_by_name("default")
        theme = "default"
    bg = style.background_color or "#ffffff"
    dark = _luminance(bg) < 0.45
    fg = "#d8dee9" if dark else "#1f2328"
    muted = "#8b949e" if dark else "#6e7781"
    border = "#30363d" if dark else "#d0d7de"
    paper = opt(options, "paper")
    orient = "landscape" if opt(options, "landscape") else "portrait"
    fonts = ", ".join(f'"{f.strip()}"' for f in str(opt(options, "font")).split(",") if f.strip())
    size = float(opt(options, "font_size"))
    text = round(size * 1.18 * 2) / 2          # текст Markdown/ячеек чуть крупнее кода, как в Jupyter
    small = max(6.5, size - 1.5)
    # Шрифты интерфейса для Windows, macOS и Linux — что найдётся первым
    fonts += ', "SF Mono", Menlo, "DejaVu Sans Mono", "Ubuntu Mono", "Liberation Mono"'
    wrap = opt(options, "wrap")
    safe_title = title.replace("\\", "\\\\").replace('"', '\\"')

    margin_boxes = ""
    if opt(options, "page_numbers"):
        margin_boxes += ('@bottom-right { content: counter(page) " / " counter(pages); '
                         f'font: 7.5pt {SANS}; color: {muted}; }}')
    if opt(options, "header"):
        margin_boxes += (f'@bottom-left {{ content: "{safe_title}"; '
                         f'font: 7.5pt {SANS}; color: {muted}; }}')

    hl_css = HtmlFormatter(style=theme).get_style_defs(".hl")
    return f"""
@page {{ size: {paper} {orient}; margin: 12mm 11mm 14mm 11mm; background: {bg}; {margin_boxes} }}
html, body {{ background: {bg}; color: {fg}; }}
* {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; box-sizing: border-box; }}
body {{ margin: 0; font-family: {SANS}; font-size: 10pt; }}
h1.file {{ font: 600 10.5pt {SANS}; margin: 0 0 6px; padding: 6px 8px;
          border-bottom: 1px solid {border}; color: {fg}; word-break: break-all; }}
.file-head {{ display: flex; align-items: baseline; gap: 8px; border-bottom: 1px solid {border};
              margin-bottom: 6px; padding: 6px 8px; }}
.file-head h1.file {{ margin: 0; padding: 0; border: 0; }}
.file-head small {{ color: {muted}; font-size: 8pt; white-space: nowrap; }}
.file-block + .file-block {{ margin-top: 18px; }}
.new-page .file-block + .file-block {{ break-before: page; margin-top: 0; }}
table.code {{ border-collapse: collapse; width: 100%; table-layout: fixed;
              font-family: {fonts}, monospace; font-size: {size}pt; line-height: 1.38; }}
table.code td {{ padding: 0; vertical-align: top; }}
table.code tr {{ break-inside: avoid; }}
td.ln {{ width: {max(3.2, size * 0.42):.1f}em; text-align: right; padding-right: 10px !important;
         color: {muted}; user-select: none; border-right: 1px solid {border}; }}
td.lc {{ padding-left: 10px !important; white-space: {'pre-wrap' if wrap else 'pre'};
         overflow-wrap: anywhere; {'' if wrap else 'overflow: hidden;'} }}
.hl {{ background: {bg}; }}
{hl_css}
/* Титульная страница проекта */
.cover {{ break-after: page; padding-top: 30mm; }}
.cover h1 {{ font: 700 26pt {SANS}; margin: 0 0 8px; }}
.cover .meta {{ color: {muted}; font-size: 10.5pt; margin-bottom: 24px; }}
.cover pre.tree {{ font-family: {fonts}, monospace; font-size: {max(7.0, size - 0.5)}pt;
                   line-height: 1.3; white-space: pre-wrap; color: {fg}; }}
.toc {{ break-after: page; }}
.toc h1 {{ font: 700 16pt {SANS}; }}
.toc ol {{ padding-left: 0; list-style: none; font-family: {fonts}, monospace;
           font-size: {max(7.5, size)}pt; }}
.toc li {{ display: flex; gap: 6px; padding: 1px 0; }}
.toc li a {{ color: {fg}; text-decoration: none; word-break: break-all; }}
.toc li .dots {{ flex: 1; border-bottom: 1px dotted {border}; margin-bottom: 4px; }}
.toc li .lines {{ color: {muted}; }}
/* Markdown и Jupyter: все размеры считаются от размера кода */
.md {{ font-size: {text}pt; line-height: 1.55; }}
.md h1, .md h2, .md h3, .md h4, .md h5, .md h6 {{ font-family: {SANS}; font-weight: 650;
    line-height: 1.25; margin: 1em 0 0.4em; break-after: avoid; }}
.md h1 {{ font-size: 1.55em; }}
.md h2 {{ font-size: 1.32em; }}
.md h3 {{ font-size: 1.15em; }}
.md h4, .md h5, .md h6 {{ font-size: 1.02em; }}
.md p, .md ul, .md ol, .md dl {{ margin: 0.45em 0; }}
.md ul, .md ol {{ padding-left: 1.6em; }}
.md li + li {{ margin-top: 0.15em; }}
.md code {{ font-family: {fonts}, monospace; font-size: 0.86em; padding: 0.05em 0.3em;
            border-radius: 3px; background: rgba(127,127,127,0.13); }}
.md pre {{ padding: 6px 9px; border: 1px solid {border}; border-radius: 3px; white-space: pre-wrap;
           font-family: {fonts}, monospace; font-size: {size}pt; line-height: 1.38; }}
.md pre code {{ font-size: inherit; padding: 0; background: none; }}
.md blockquote {{ margin: 0.6em 0; padding: 0.1em 0.9em; border-left: 3px solid {border}; color: {muted}; }}
.md img {{ max-width: 100%; height: auto; }}
.md table {{ border-collapse: collapse; font-size: 0.92em; margin: 0.5em 0; }}
.md th, .md td {{ border: 1px solid {border}; padding: 3px 8px; }}
.md hr {{ border: 0; border-top: 1px solid {border}; margin: 1em 0; }}
.md > :first-child, .md-cell > :first-child {{ margin-top: 0; }}
/* Jupyter */
.jnb .cell {{ margin: 0.75em 0; }}
.jnb .prompt {{ font: {small}pt {fonts}, monospace; color: {muted}; margin-bottom: 2px; }}
.code-cell table.code {{ border: 1px solid {border}; border-radius: 3px; }}
.outputs {{ margin-top: 4px; }}
.output {{ padding: 4px 9px; border-left: 3px solid {border}; font: {size}pt {fonts}, monospace;
           line-height: 1.38; white-space: pre-wrap; overflow-wrap: anywhere; }}
.output + .output {{ margin-top: 3px; }}
.output.stderr {{ background: rgba(255,170,0,0.08); }}
.output.error-out {{ color: #cf222e; }}
.output-img, .output-html, .output-md, .output-latex {{ white-space: normal; font-family: {SANS};
           border-left-color: transparent; }}
.output-img img, .output-img svg {{ max-width: 100%; height: auto; max-height: 235mm; break-inside: avoid; }}
.output-html {{ font-size: {round(text * 0.9, 1)}pt; overflow: hidden; }}
.output-html table {{ border-collapse: collapse; font-size: 1em; }}
.output-html th, .output-html td {{ border: 1px solid {border}; padding: 2px 7px; text-align: right; }}
.output-html thead th {{ border-bottom-width: 2px; }}
.output-latex {{ font-size: {text}pt; }}
.skipped {{ color: {muted}; font-size: 8.5pt; }}
"""


def document(title: str, body: str, css: str, extra_class: str = "", head: str = "",
             tail: str = "", base: str | None = None) -> str:
    base_tag = f'<base href="{html.escape(base, quote=True)}">' if base else ""
    return (
        "<!DOCTYPE html><html lang=\"ru\"><head><meta charset=\"utf-8\">"
        f"{base_tag}<title>{html.escape(title)}</title><style>{css}</style>{head}</head>"
        f"<body class=\"hl {extra_class}\">{body}{tail}</body></html>"
    )


ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s)
