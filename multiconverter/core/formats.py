"""Справочник форматов: расширения, группы, человекочитаемые названия."""
from __future__ import annotations

from pathlib import Path

# Специальный «формат» для папки (режим «весь проект в один файл»).
FOLDER = "folder"

# Расширения исходного кода и текстовых файлов, которые подсвечиваются Pygments.
CODE_EXTS = {
    # Python / data science
    "py", "pyw", "pyi", "pyx",
    # Web
    "js", "mjs", "cjs", "jsx", "ts", "tsx", "vue", "svelte", "css", "scss", "sass", "less",
    "htm", "xhtml",
    # JVM / .NET / native
    "java", "kt", "kts", "scala", "groovy", "gradle", "cs", "vb", "fs",
    "c", "h", "cpp", "cc", "cxx", "hpp", "hh", "hxx", "m", "mm", "rs", "go", "swift", "dart",
    "zig", "nim", "d",
    # Scripting
    "rb", "php", "pl", "pm", "lua", "r", "jl", "sh", "bash", "zsh", "fish", "ps1", "psm1",
    "bat", "cmd", "awk", "tcl",
    # Functional
    "hs", "ml", "mli", "clj", "cljs", "ex", "exs", "erl", "elm", "lisp", "el", "scm", "rkt",
    # Data / config
    "json", "jsonc", "yaml", "yml", "toml", "ini", "cfg", "conf", "env", "xml", "xsd", "xsl",
    "csv", "tsv", "properties", "proto", "graphql", "gql", "sql", "prisma",
    # Build / infra
    "dockerfile", "makefile", "cmake", "tf", "hcl", "nix", "bazel", "bzl",
    # Docs-ish
    "rst", "tex", "bib", "txt", "log", "diff", "patch",
    # Other
    "asm", "s", "v", "sv", "vhd", "vhdl", "sol", "ino", "glsl", "hlsl", "wgsl", "cu",
}

# Файлы без расширения, которые тоже считаем кодом.
CODE_FILENAMES = {
    "dockerfile", "makefile", "cmakelists.txt", "jenkinsfile", "vagrantfile", "gemfile",
    "rakefile", "procfile", ".gitignore", ".gitattributes", ".editorconfig", ".env",
    ".dockerignore", "license", "readme",
}

IMAGE_IN = {"png", "jpg", "jpeg", "webp", "bmp", "gif", "tif", "tiff", "ico", "heic", "heif", "avif"}
IMAGE_OUT = {"png", "jpg", "webp", "bmp", "tiff", "ico", "gif", "pdf"}

WORD_IN = {"doc", "docx", "docm", "dotx", "rtf", "odt", "pdf", "html", "htm", "txt"}
WORD_OUT = {"pdf", "docx", "doc", "rtf", "odt", "txt", "html", "xps"}
EXCEL_IN = {"xls", "xlsx", "xlsm", "xlsb", "ods", "csv"}
EXCEL_OUT = {"pdf", "xlsx", "xls", "ods", "csv", "html", "xps"}
PPT_IN = {"ppt", "pptx", "pptm", "pps", "ppsx", "odp"}
PPT_OUT = {"pdf", "pptx", "ppt", "odp", "xps", "mp4"}

LABELS = {
    "pdf": "PDF", "html": "HTML", "docx": "Word (.docx)", "doc": "Word 97-2003 (.doc)",
    "rtf": "RTF", "odt": "OpenDocument (.odt)", "txt": "Текст (.txt)", "xps": "XPS",
    "xlsx": "Excel (.xlsx)", "xls": "Excel 97-2003 (.xls)", "ods": "OpenDocument (.ods)",
    "csv": "CSV", "pptx": "PowerPoint (.pptx)", "ppt": "PowerPoint 97-2003 (.ppt)",
    "odp": "OpenDocument (.odp)", "mp4": "Видео (.mp4)", "png": "PNG", "jpg": "JPEG",
    "webp": "WebP", "bmp": "BMP", "tiff": "TIFF", "ico": "Иконка (.ico)", "gif": "GIF",
    "md": "Markdown", FOLDER: "Папка", "pdf-small": "PDF (сжатый)",
}

ALIASES = {"jpeg": "jpg", "tif": "tiff", "htm": "html", "markdown": "md", "yml": "yaml",
           "compress": "pdf-small", "pdf-compressed": "pdf-small", "small": "pdf-small"}

# «Виртуальные» целевые форматы: расширение файла и суффикс в имени результата.
OUT_SPEC = {"pdf-small": ("pdf", " (сжатый)")}


def out_ext(fmt: str) -> str:
    return OUT_SPEC.get(fmt, (fmt, ""))[0]


def out_suffix(fmt: str) -> str:
    return OUT_SPEC.get(fmt, (fmt, ""))[1]


def normalize(fmt: str) -> str:
    fmt = fmt.lower().lstrip(".")
    return ALIASES.get(fmt, fmt)


def detect(path: Path) -> str:
    """Определить формат файла (или папки) по пути."""
    if path.is_dir():
        return FOLDER
    name = path.name.lower()
    if name in CODE_FILENAMES:
        return name if name in CODE_EXTS else "txt"
    ext = path.suffix.lower().lstrip(".")
    if not ext:
        return "txt"
    return normalize(ext)


def label(fmt: str) -> str:
    return LABELS.get(fmt, fmt.upper())
