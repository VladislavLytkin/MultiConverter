"""Код, Jupyter-ноутбуки, Markdown и целые папки-проекты → HTML (дальше встроенный Chromium делает PDF)."""
from __future__ import annotations

import html
import json
import os
from datetime import datetime
from pathlib import Path

from ..core.formats import CODE_EXTS, FOLDER, detect
from ..core.registry import ConversionError, Converter
from .html_common import code_block, document, is_binary, opt, page_css, read_text, strip_ansi
from .mathtex import MathStore, math_head, math_tail


def _write(dst: Path, text: str) -> Path:
    dst.write_text(text, encoding="utf-8")
    return dst


# ---------------------------------------------------------------- Markdown
def markdown_to_html(text: str, math: MathStore | None = None) -> str:
    """Markdown → HTML. Если передан MathStore, формулы $…$ и т.п. сохраняются для KaTeX."""
    import markdown
    if math is not None:
        text = math.protect(text)
    out = markdown.markdown(
        text,
        extensions=["extra", "sane_lists", "toc", "codehilite"],
        extension_configs={"codehilite": {"css_class": "hl", "guess_lang": False}},
    )
    return math.restore(out) if math is not None else out


def _doc(title: str, body: str, css: str, math: MathStore, base: Path | None = None,
         extra_class: str = "") -> str:
    return document(title, body, css, extra_class=extra_class, head=math_head(math),
                    tail=math_tail(math), base=base.as_uri() + "/" if base else None)


class MarkdownToHtml(Converter):
    name = "Markdown"
    inputs = frozenset({"md"})
    outputs = frozenset({"html"})

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        text, _ = read_text(src)
        math = MathStore()
        body = f'<article class="md">{markdown_to_html(text, math)}</article>'
        css = page_css(options, src.name) + "body { padding: 0 4mm; }"
        # base: относительные картинки ![](img/x.png) ищутся рядом с исходным .md
        return _write(dst, _doc(src.stem, body, css, math, base=src.resolve().parent))


# ---------------------------------------------------------------- Один файл кода
def file_section(path: Path, display: str, options: dict) -> tuple[str, int]:
    """HTML одного файла для документа: заголовок + подсвеченный код."""
    text, enc = read_text(path)
    table, n = code_block(text, path.name, options)
    enc_note = f" · {enc}" if enc not in ("utf-8",) else ""
    title = (f'<div class="file-head"><h1 class="file">{html.escape(display)}</h1>'
             f"<small>строк: {n}{enc_note}</small></div>")
    return title + table, n


class CodeToHtml(Converter):
    name = "Подсветка кода"
    inputs = frozenset(CODE_EXTS - {"htm"})
    outputs = frozenset({"html"})

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        section, n = file_section(src, src.name, options)
        progress(f"{n} строк")
        body = f'<div class="file-block">{section}</div>'
        return _write(dst, document(src.name, body, page_css(options, src.name)))


# ---------------------------------------------------------------- Jupyter
def _join(v) -> str:
    return "".join(v) if isinstance(v, list) else (v or "")


def _img(mime: str, data, meta: dict) -> str:
    b64 = _join(data).replace("\n", "")
    # Jupyter хранит «экранный» размер картинки (например, у retina-графиков) в metadata
    m = (meta or {}).get(mime, {}) or {}
    size = "".join(f' {k}="{int(m[k])}"' for k in ("width", "height")
                   if isinstance(m.get(k), (int, float)))
    return f'<div class="output output-img"><img src="data:{mime};base64,{b64}"{size}></div>'


def _attachments(src: str, cell: dict) -> str:
    """![](attachment:image.png) — картинки, вставленные прямо в ячейку Markdown."""
    for name, bundle in (cell.get("attachments") or {}).items():
        for mime, data in (bundle or {}).items():
            if mime.startswith("image/"):
                b64 = _join(data).replace("\n", "")
                src = src.replace(f"attachment:{name}", f"data:{mime};base64,{b64}")
                break
    return src


def _output_html(o: dict, math: MathStore) -> str:
    ot = o.get("output_type")
    if ot == "stream":
        cls = "output stderr" if o.get("name") == "stderr" else "output"
        return f'<div class="{cls}">{html.escape(strip_ansi(_join(o.get("text"))))}</div>'
    if ot == "error":
        tb = strip_ansi("\n".join(o.get("traceback", [])))
        return f'<div class="output error-out">{html.escape(tb)}</div>'
    if ot not in ("execute_result", "display_data"):
        return ""
    data, meta = o.get("data", {}), o.get("metadata", {})
    for mime in ("image/png", "image/jpeg", "image/gif", "image/webp"):
        if mime in data:
            return _img(mime, data[mime], meta)
    if "image/svg+xml" in data:
        return f'<div class="output output-img">{_join(data["image/svg+xml"])}</div>'
    if "text/html" in data:
        return f'<div class="output output-html">{_join(data["text/html"])}</div>'
    if "text/markdown" in data:
        return f'<div class="output output-md md">{markdown_to_html(_join(data["text/markdown"]), math)}</div>'
    if "text/latex" in data:
        return f'<div class="output output-latex">{math.text_to_html(_join(data["text/latex"]))}</div>'
    if "text/plain" in data:
        return f'<div class="output">{html.escape(strip_ansi(_join(data["text/plain"])))}</div>'
    return ""


def notebook_body(path: Path, options: dict, math: MathStore) -> str:
    nb = json.loads(read_text(path)[0])
    meta = nb.get("metadata", {})
    lang = ((meta.get("kernelspec") or {}).get("language")
            or (meta.get("language_info") or {}).get("name") or "python")
    fake_name = {"python": "x.py", "r": "x.r", "julia": "x.jl", "scala": "x.scala",
                 "c++": "x.cpp", "javascript": "x.js", "typescript": "x.ts"}.get(lang.lower(), "x.py")
    parts = []
    for cell in nb.get("cells", []):
        src = _join(cell.get("source"))
        ctype = cell.get("cell_type")
        if ctype == "markdown":
            md_html = markdown_to_html(_attachments(src, cell), math)
            parts.append(f'<div class="cell md-cell md">{md_html}</div>')
            continue
        if ctype != "code":
            parts.append(f'<div class="cell raw-cell"><pre>{html.escape(src)}</pre></div>')
            continue
        count = cell.get("execution_count")
        table, _ = code_block(src, fake_name, options) if src.strip() else ("", 0)
        outs = "".join(_output_html(o, math) for o in cell.get("outputs", []))
        if not table and not outs:
            continue
        prompt = f'<div class="prompt">In [{count if count is not None else " "}]:</div>' if table else ""
        parts.append(f'<div class="cell code-cell">{prompt}{table}'
                     f'{f"<div class=outputs>{outs}</div>" if outs else ""}</div>')
    return f'<div class="jnb">{"".join(parts)}</div>'


class NotebookToHtml(Converter):
    name = "Jupyter"
    inputs = frozenset({"ipynb"})
    outputs = frozenset({"html"})

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        math = MathStore()
        body = (f'<div class="file-head"><h1 class="file">{html.escape(src.name)}</h1></div>'
                f'{notebook_body(src, options, math)}')
        if math:
            progress(f"Формул: {len(math.items)}")
        return _write(dst, _doc(src.name, body, page_css(options, src.name), math,
                                base=src.resolve().parent))


# ---------------------------------------------------------------- Папка-проект
DEFAULT_EXCLUDES = [
    ".git/", ".hg/", ".svn/", "node_modules/", ".venv/", "venv/", "env/", "__pycache__/",
    ".idea/", ".vscode/", ".vs/", "dist/", "build/", "out/", "target/", "bin/", "obj/",
    ".mypy_cache/", ".pytest_cache/", ".ruff_cache/", ".tox/", ".next/", ".nuxt/",
    "coverage/", ".ipynb_checkpoints/", ".gradle/", ".dart_tool/",
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock",
    "*.min.js", "*.min.css", "*.map", "*.svg", "*.pyc", "*.class", "*.o", "*.dll", "*.exe",
]

DOC_EXTS = {"md", "ipynb"}


def _spec(lines):
    import pathspec
    return pathspec.PathSpec.from_lines("gitwildmatch", lines)


def collect_project(root: Path, options: dict, progress) -> tuple[list[Path], list[tuple[Path, str]]]:
    """Собрать файлы проекта с учётом .gitignore. Возвращает (файлы, пропущенные с причиной)."""
    extra = [l.strip() for l in str(opt(options, "extra_excludes")).replace(";", "\n").splitlines() if l.strip()]
    base_spec = _spec(DEFAULT_EXCLUDES + extra)
    use_gi = opt(options, "use_gitignore")
    max_bytes = int(opt(options, "max_file_kb")) * 1024
    specs: list[tuple[Path, object]] = []   # (папка, правила её .gitignore)
    files, skipped = [], []

    def ignored(p: Path, is_dir: bool) -> bool:
        rel = p.relative_to(root).as_posix() + ("/" if is_dir else "")
        if base_spec.match_file(rel):
            return True
        for d, sp in specs:
            try:
                r = p.relative_to(d).as_posix() + ("/" if is_dir else "")
            except ValueError:
                continue
            if sp.match_file(r):
                return True
        return False

    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        # Убираем .gitignore-правила папок, из которых мы уже вышли
        specs[:] = [(sd, sp) for sd, sp in specs if d == sd or sd in d.parents]
        if use_gi and (d / ".gitignore").is_file():
            specs.append((d, _spec(read_text(d / ".gitignore")[0].splitlines())))
        dirnames[:] = sorted(n for n in dirnames if not ignored(d / n, True))
        for name in sorted(filenames, key=str.lower):
            p = d / name
            if ignored(p, False):
                continue
            fmt = detect(p)
            if fmt not in CODE_EXTS and fmt not in DOC_EXTS:
                if is_binary(p) or p.suffix:
                    skipped.append((p, "не код"))
                    continue
            if p.stat().st_size > max_bytes:
                skipped.append((p, f"больше {max_bytes // 1024} КБ"))
                continue
            if is_binary(p):
                skipped.append((p, "бинарный"))
                continue
            files.append(p)
    progress(f"Найдено файлов: {len(files)}, пропущено: {len(skipped)}")
    return files, skipped


def tree_text(root: Path, files: list[Path]) -> str:
    """Дерево как у команды tree, только по включённым файлам."""
    tree: dict = {}
    for f in files:
        node = tree
        for part in f.relative_to(root).parts:
            node = node.setdefault(part, {})
    lines = [root.name + "/"]

    def walk(node: dict, prefix: str):
        items = sorted(node.items(), key=lambda kv: (not kv[1], kv[0].lower()))
        for i, (name, child) in enumerate(items):
            last = i == len(items) - 1
            lines.append(prefix + ("└── " if last else "├── ") + name + ("/" if child else ""))
            if child:
                walk(child, prefix + ("    " if last else "│   "))

    walk(tree, "")
    return "\n".join(lines)


class ProjectToHtml(Converter):
    name = "Проект целиком"
    inputs = frozenset({FOLDER})
    outputs = frozenset({"html"})

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        files, skipped = collect_project(src, options, progress)
        if not files:
            raise ConversionError("В папке не нашлось файлов с кодом (проверь исключения и .gitignore)")
        sections, toc, total = [], [], 0
        math = MathStore()
        for i, f in enumerate(files, 1):
            rel = f.relative_to(src).as_posix()
            if i % 20 == 0 or i == len(files):
                progress(f"Подсветка {i}/{len(files)}")
            anchor = f"f{i}"
            fmt = detect(f)
            try:
                if fmt == "md":
                    text, _ = read_text(f)
                    n = text.count("\n") + 1
                    inner = (f'<h1 class="file">{html.escape(rel)}</h1>'
                             f'<div class="md">{markdown_to_html(text, math)}</div>')
                elif fmt == "ipynb":
                    n = 0
                    inner = f'<h1 class="file">{html.escape(rel)}</h1>{notebook_body(f, options, math)}'
                else:
                    inner, n = file_section(f, rel, options)
            except Exception as e:  # noqa: BLE001
                skipped.append((f, f"ошибка: {e}"))
                continue
            total += n
            sections.append(f'<section class="file-block" id="{anchor}">{inner}</section>')
            toc.append(f'<li><a href="#{anchor}">{html.escape(rel)}</a><span class="dots"></span>'
                       f'<span class="lines">{n or ""}</span></li>')

        title = src.name
        meta = (f"{len(sections)} файлов · {total:,} строк · {datetime.now():%d.%m.%Y %H:%M}"
                .replace(",", " "))
        cover = f'<div class="cover"><h1>{html.escape(title)}</h1><div class="meta">{meta}</div>'
        if opt(options, "include_tree"):
            cover += f'<pre class="tree">{html.escape(tree_text(src, files))}</pre>'
        cover += "</div>"
        toc_html = f'<div class="toc"><h1>Оглавление</h1><ol>{"".join(toc)}</ol>'
        if skipped:
            sk = "".join(f"<li>{html.escape(p.relative_to(src).as_posix())} — {html.escape(r)}</li>"
                         for p, r in skipped[:300])
            more = f"<li>…и ещё {len(skipped) - 300}</li>" if len(skipped) > 300 else ""
            toc_html += f'<div class="skipped"><p>Пропущено файлов: {len(skipped)}</p><ul>{sk}{more}</ul></div>'
        toc_html += "</div>"
        cls = "new-page" if opt(options, "new_page_per_file") else ""
        body = cover + toc_html + f'<main class="{cls}">{"".join(sections)}</main>'
        return _write(dst, _doc(title, body, page_css(options, title), math))
