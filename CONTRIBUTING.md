# Contributing to MultiConverter

Thanks for helping! Issues and pull requests in English or Russian are both fine.

## Reporting a bug

Open an [issue](https://github.com/VladislavLytkin/MultiConverter/issues/new/choose) and include:

- your system (Windows 11, macOS 15 on M2, Ubuntu 24.04…) and the MultiConverter version
  (*Справка → О программе*, or `--cli --version`);
- what you converted and into which format, and the text from the status column or log;
- the output of `--cli --engines` (which engines were found).

## Development setup

```bash
git clone https://github.com/VladislavLytkin/MultiConverter.git
cd MultiConverter
python -m pip install -r requirements-dev.txt
python app.py                  # run the GUI
python app.py --cli --help     # command line
python -m pytest               # tests
python -m ruff check .         # lint
```

PDF tests use the built-in Chromium from PySide6-WebEngine (in `requirements.txt`).
Tests that need LibreOffice are skipped automatically when it is missing.

Release builds install exact, hash-checked versions from `installer/requirements-build.txt`.
After changing `requirements.txt`, regenerate it (needs [uv](https://docs.astral.sh/uv/)):

```bash
uv pip compile installer/requirements-build.in --universal --python-version 3.12 \
    --generate-hashes -o installer/requirements-build.txt
```
On Linux the GUI test needs `libxcb-cursor0` (`sudo apt install libxcb-cursor0`).

## Project layout

```
app.py                      entry point (GUI / --cli / --register-shell / --render-pdf)
multiconverter/
  core/registry.py          format graph, finds a conversion chain, runs the steps
  core/formats.py           file extensions and format names
  core/engines.py           reports engines; finds LibreOffice / Office, validates executables
  core/pdf_tools.py         PDF compression and merging
  core/jobs.py              a conversion job and its output file name
  converters/code_html.py   code, notebooks, Markdown and project folders → HTML
  converters/html_pdf.py    HTML → PDF with the built-in Chromium, PDF bookmarks from headings
  webengine_worker.py       renderer process (Qt WebEngine): waits for formulas/fonts, prints
  converters/mathtex.py     formulas with bundled KaTeX
  converters/libreoffice.py office documents via LibreOffice
  converters/office.py      Word / Excel / PowerPoint via COM (Windows)
  converters/images.py      images, PDF → images
  gui/                      PySide6 window, single instance, theme colours
  shell_integration.py      Windows Explorer context menu and “Send to”
installer/
  build_release.py          builds release packages for the current OS
  MultiConverter.iss        Windows installer (Inno Setup)
  dmg_settings.py           macOS disk image layout (dmgbuild)
  make_artwork.py           installer images
  collect_licenses.py       license texts → licenses/ inside the app
tests/                      pytest smoke tests
```

## Adding a converter

```python
class MyConverter(Converter):
    name = "My tool"
    inputs = frozenset({"abc"})
    outputs = frozenset({"pdf", "html"})
    cost = 1                      # higher = used less often inside chains

    def available(self):          # e.g. check that an external program is installed
        return shutil.which("tool") is not None

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        progress("Working…")
        ...
        return dst
```

Add the class to `_ALL` in `multiconverter/converters/__init__.py`. The window, the command
line and automatic chains pick it up. When starting external programs, pass arguments as a
list (never `shell=True`) and check the executable with `core.engines.checked_executable`.

## Pull requests

- Keep a pull request focused on one change; add a test when you fix a bug.
- `python -m pytest` and `python -m ruff check .` should pass; GitHub runs them on
  Windows, macOS and Linux for every pull request.
- Add a line to the `[Unreleased]` section of [CHANGELOG.md](CHANGELOG.md).

## Making a release (maintainers)

1. Set `__version__` in `multiconverter/__init__.py` and move the `[Unreleased]` notes in
   `CHANGELOG.md` under the new version.
2. Commit, then tag and push: `git tag v0.5.0 && git push origin main v0.5.0`.
3. GitHub Actions builds all installers and creates a **draft** release. Check it on the
   Releases page and press **Publish release**.

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE).
