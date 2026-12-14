"""Smoke tests: the conversions people use most, run through the real CLI.

    python -m pytest -q
PDF tests (code/Markdown/notebook/project -> PDF) use the built-in Chromium (Qt WebEngine)
and are skipped only if PySide6-WebEngine is not installed. LibreOffice tests are skipped
without LibreOffice.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from multiconverter import __version__  # noqa: E402
from multiconverter.cli import main as cli  # noqa: E402
from multiconverter.converters import load_all  # noqa: E402
from multiconverter.converters import html_pdf  # noqa: E402
from multiconverter.core.engines import find_libreoffice, is_safe_executable  # noqa: E402
from multiconverter.core.formats import detect  # noqa: E402

needs_webengine = pytest.mark.skipif(not html_pdf.webengine_available(), reason="no PySide6-WebEngine")
needs_libreoffice = pytest.mark.skipif(find_libreoffice() is None, reason="no LibreOffice")

CODE = 'def привет(имя: str) -> str:\n    """Greeting."""\n    return f"Привет, {имя}!"\n'
MARKDOWN = "# Notes\n\nInline $a^2+b^2=c^2$ and a block:\n\n$$\\int_0^1 x^2\\,dx = \\frac{1}{3}$$\n"


@pytest.fixture()
def work(tmp_path: Path) -> Path:
    (tmp_path / "hello.py").write_text(CODE, encoding="utf-8")
    (tmp_path / "notes.md").write_text(MARKDOWN, encoding="utf-8")
    nb = {"cells": [
        {"cell_type": "markdown", "metadata": {}, "source": "# Title\n\n$f(x) = x^2$"},
        {"cell_type": "code", "execution_count": 1, "metadata": {}, "source": "print('hi')",
         "outputs": [{"output_type": "stream", "name": "stdout", "text": "hi\n"}]}],
        "metadata": {"kernelspec": {"language": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    (tmp_path / "nb.ipynb").write_text(json.dumps(nb), encoding="utf-8")
    from PIL import Image
    Image.new("RGB", (640, 400), "#4f7ff5").save(tmp_path / "img.png")
    proj = tmp_path / "project"
    (proj / "src").mkdir(parents=True)
    (proj / "src" / "main.py").write_text(CODE, encoding="utf-8")
    (proj / "README.md").write_text("# Project\n", encoding="utf-8")
    (proj / ".gitignore").write_text("secret.txt\n", encoding="utf-8")
    (proj / "secret.txt").write_text("do not include", encoding="utf-8")
    return tmp_path


def convert(*args) -> int:
    return cli([str(a) for a in args])


def test_version_and_engines(capsys):
    with pytest.raises(SystemExit):
        cli(["--version"])
    assert __version__ in capsys.readouterr().out
    assert cli(["--engines"]) == 0


def test_formats_and_targets(work: Path):
    reg = load_all()
    assert detect(work / "hello.py") == "py"
    assert detect(work / "project") == "folder"
    assert "html" in reg.targets("py")
    assert {"jpg", "pdf"} <= set(reg.targets("png"))
    assert "pdf-small" in reg.targets("pdf")


def test_code_to_html(work: Path):
    assert convert(work / "hello.py", "-t", "html", "-o", work / "out") == 0
    html = (work / "out" / "hello.html").read_text(encoding="utf-8")
    assert "привет" in html


def test_project_to_html_respects_gitignore(work: Path):
    assert convert(work / "project", "-t", "html", "-o", work / "out") == 0
    html = (work / "out" / "project.html").read_text(encoding="utf-8")
    assert "main.py" in html and "do not include" not in html


def test_image_conversions(work: Path):
    from PIL import Image
    assert convert(work / "img.png", "-t", "jpg", "-o", work / "out") == 0
    assert convert(work / "img.png", "-t", "pdf", "-o", work / "out") == 0
    with Image.open(work / "out" / "img.jpg") as im:
        assert im.format == "JPEG" and im.size == (640, 400)
    assert (work / "out" / "img.pdf").read_bytes().startswith(b"%PDF")


def _photo_pdf(path: Path, size: tuple[int, int], seed: int) -> None:
    """A PDF with a large, noisy (poorly compressible) photo-like image."""
    import random
    from PIL import Image
    rnd = random.Random(seed)
    img = Image.new("RGB", size)
    img.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256))
                 for _ in range(size[0] * size[1])])
    img.save(path, "PDF", resolution=100, quality=95)


def test_pdf_compress_makes_it_smaller(work: Path):
    src = work / "photo.pdf"
    _photo_pdf(src, (1600, 1200), seed=1)
    assert convert(src, "-t", "pdf-small", "--compress-level", "3", "-o", work / "out") == 0
    out = work / "out" / "photo (сжатый).pdf"
    assert out.read_bytes().startswith(b"%PDF")
    assert out.stat().st_size < src.stat().st_size * 0.7


def test_pdf_merge_keeps_order_and_content(work: Path):
    import pypdf
    _photo_pdf(work / "first.pdf", (300, 200), seed=2)     # landscape page
    from PIL import Image
    Image.new("RGB", (200, 500), "#6d40ee").save(work / "tall.png")  # portrait page
    assert convert(work / "first.pdf", work / "tall.png", "--merge-to", work / "all.pdf") == 0
    r = pypdf.PdfReader(work / "all.pdf")
    assert len(r.pages) == 2
    w0, h0 = float(r.pages[0].mediabox.width), float(r.pages[0].mediabox.height)
    w1, h1 = float(r.pages[1].mediabox.width), float(r.pages[1].mediabox.height)
    assert w0 > h0 and h1 > w1, "pages are not in the requested order"
    assert [o.title for o in r.outline] == ["first.pdf", "tall.png"]


def _pdf_text(path: Path) -> str:
    import pypdf
    return "\n".join(page.extract_text() or "" for page in pypdf.PdfReader(path).pages)


@needs_webengine
@pytest.mark.parametrize("name, marker", [
    ("hello.py", "Greeting"),
    ("notes.md", "Notes"),
    ("nb.ipynb", "Title"),
    ("project", "main.py"),
])
def test_to_pdf(work: Path, name: str, marker: str):
    assert convert(work / name, "-t", "pdf", "-o", work / "out") == 0
    pdf = work / "out" / (Path(name).stem + ".pdf")
    assert marker in _pdf_text(pdf)


@needs_webengine
def test_pdf_bookmarks_point_to_files_not_toc(work: Path):
    """Project PDF: a bookmark per file, leading to the file itself, not to its line in the TOC."""
    import pypdf
    assert convert(work / "project", "-t", "pdf", "-o", work / "out") == 0
    r = pypdf.PdfReader(work / "out" / "project.pdf")
    pages = {o.title: r.get_destination_page_number(o) for o in r.outline if not isinstance(o, list)}
    assert "src/main.py" in pages
    assert "Greeting" in (r.pages[pages["src/main.py"]].extract_text() or "")


@needs_webengine
def test_display_formula_is_not_lost(work: Path):
    """$$…$$ must survive printing without a window (it used to shrink to zero width)."""
    assert convert(work / "notes.md", "-t", "pdf", "-o", work / "out") == 0
    text = _pdf_text(work / "out" / "notes.pdf").replace(" ", "")
    assert "∫" in text or "1 3" in text or "13" in text


def test_renderer_retries_after_a_crash(monkeypatch, tmp_path: Path):
    """If the renderer process dies (no sandbox, no display), the next way to start it is tried."""
    calls = []

    def fake_run(cfg, work, progress, extra_env=None):
        calls.append((cfg["platform"], dict(extra_env or {})))
        if len(calls) == 1:
            return {"ok": False, "crashed": True, "error": "boom"}
        Path(cfg["dst"]).write_bytes(b"%PDF-1.4 fake")
        return {"ok": True, "notes": [], "headings": []}

    monkeypatch.setattr(html_pdf, "webengine_available", lambda: True)
    monkeypatch.setattr(html_pdf, "_run_worker", fake_run)
    src = tmp_path / "a.html"
    src.write_text("<h1>x</h1>", encoding="utf-8")
    html_pdf.html_to_pdf(src, tmp_path / "a.pdf")
    assert len(calls) == 2 and calls[0][0] == "offscreen"


@needs_libreoffice
def test_markdown_to_docx_and_back_to_pdf(work: Path):
    assert convert(work / "notes.md", "-t", "docx", "-o", work / "out") == 0
    assert convert(work / "out" / "notes.docx", "-t", "pdf", "-o", work / "out2") == 0
    assert "Notes" in _pdf_text(work / "out2" / "notes.pdf")


def test_rejects_unsafe_executables(tmp_path: Path):
    script = tmp_path / ("evil.bat" if sys.platform == "win32" else "noexec")
    script.write_text("x")
    assert not is_safe_executable(str(script))
    assert not is_safe_executable("relative/chrome")
    assert not is_safe_executable(None)
