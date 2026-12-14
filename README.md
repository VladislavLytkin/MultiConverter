<div align="center">

<img src="assets/icon-mac.png" width="112" alt="MultiConverter icon">

# MultiConverter

**A local desktop file converter for Windows, macOS and Linux.**
Source code, whole projects, Jupyter notebooks, Markdown with formulas, office documents and
images → PDF and other formats. Nothing is uploaded anywhere.

[![CI](https://github.com/VladislavLytkin/MultiConverter/actions/workflows/ci.yml/badge.svg)](https://github.com/VladislavLytkin/MultiConverter/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/VladislavLytkin/MultiConverter?label=download&sort=semver)](https://github.com/VladislavLytkin/MultiConverter/releases/latest)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-5b5df1)](#download)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[**Download**](https://github.com/VladislavLytkin/MultiConverter/releases/latest) ·
[Features](#features) · [Command line](#command-line) · [Build from source](#build-from-source) ·
[Русская версия](README.ru.md)

<img src="docs/screenshot.png" width="860" alt="MultiConverter main window">

</div>

> The interface is currently in **Russian**. An English interface is planned —
> contributions are welcome.

## Features

| From | To | Engine |
|---|---|---|
| Source code (~150 languages: py, js, ts, java, cpp, cs, go, rs, sql, json, yaml…) | PDF, HTML | Pygments + built-in Chromium |
| **A whole project folder** | one PDF/HTML: cover page with the file tree, table of contents, bookmarks, every file on a new page; respects `.gitignore` | same |
| Jupyter `.ipynb` | PDF, HTML with cell outputs, plots, pandas tables and **formulas** | same + KaTeX |
| Markdown, HTML, SVG | PDF (formulas work in Markdown too) | built-in Chromium |
| doc, docx, rtf, odt, pdf, txt | pdf, docx, doc, rtf, odt, txt, html | Microsoft Word (Windows) or LibreOffice |
| xls, xlsx, xlsm, ods, csv | pdf, xlsx, xls, ods, csv, html | Microsoft Excel (Windows) or LibreOffice |
| ppt, pptx, odp | pdf, pptx, ppt, odp, mp4 (mp4 with PowerPoint only) | Microsoft PowerPoint (Windows) or LibreOffice |
| png, jpg, webp, **heic**, avif, bmp, gif, tiff, ico | png, jpg, webp, bmp, tiff, ico, gif, pdf | Pillow |
| pdf | png / jpg per page, **compressed PDF** (3 levels) | pdfium, pypdf |
| several files | **one merged PDF** with a bookmark per file | pypdf |

- **Automatic chains.** If there is no direct converter, MultiConverter finds a path:
  `md → html → docx`, `docx → pdf → png`, `code → pdf → compressed pdf`.
- **Formulas** are rendered offline with bundled KaTeX: `$…$`, `$$…$$`, `\begin{align}`,
  matrices, `\newcommand`, chemistry `\ce{…}`, SymPy output.
- **Project to PDF** handles cp1251 and other legacy encodings and skips `node_modules`,
  virtual environments, build folders, lock files and binaries.
- **Explorer integration on Windows:** “Open in MultiConverter” and “MultiConverter: to PDF”
  in the right-click menu and in “Send to”.
- Light and dark themes, settings are remembered between runs.

<div align="center">
<img src="docs/project-pdf.png" width="860" alt="A project folder converted to one PDF: cover with file tree, table of contents, highlighted code">
<br><sub>A project folder as one PDF: file tree, table of contents, highlighted code with line numbers.</sub>
</div>

## Download

Get the installer for your system from the
[**latest release**](https://github.com/VladislavLytkin/MultiConverter/releases/latest):

| System | File |
|---|---|
| Windows 10/11 (64-bit) | `MultiConverter-…-windows-x64-setup.exe` (or the portable `.zip`) |
| macOS 14+, Apple Silicon | `MultiConverter-…-macos-arm64.dmg` |
| macOS 14+, Intel | `MultiConverter-…-macos-x86_64.dmg` |
| Ubuntu 22.04+, Debian 12+, Mint 21+ | `multiconverter_…_amd64.deb` → `sudo apt install ./multiconverter_*_amd64.deb` |
| Other Linux (x86_64, glibc 2.35+: Fedora 36+, openSUSE, Arch…) | `MultiConverter-…-x86_64.AppImage` (or the `.tar.gz` with a no-sudo `install.sh`) |

**What else you need**

- Nothing for code, notebooks, Markdown, HTML and images: PDF is printed by a **built-in
  Chromium** (Qt WebEngine), so no browser is required.
- For Word, Excel and PowerPoint files: **Microsoft Office** on Windows, or
  [**LibreOffice**](https://www.libreoffice.org/) on any system.

**AppImage:** if it does not start, your system may lack FUSE — run it with
`--appimage-extract-and-run`, or install the `.deb` / `.tar.gz` instead.

**First launch.** The builds are not signed with paid certificates yet:

- *Windows:* if SmartScreen says “Windows protected your PC”, click **More info → Run anyway**.
- *macOS:* open the app once, then **System Settings → Privacy & Security → Open Anyway**,
  or run `xattr -dr com.apple.quarantine /Applications/MultiConverter.app`.

## Command line

The same converter works without the window:

```bash
multiconverter --cli main.py -t pdf                       # Linux, installed from .deb or .tar.gz
./MultiConverter-0.4.0-x86_64.AppImage --cli main.py -t pdf                           # Linux, AppImage
"/Applications/MultiConverter.app/Contents/MacOS/MultiConverter" --cli notes.md -t pdf   # macOS
python app.py --cli ~/projects/my-app -t pdf --landscape --theme github-dark          # from source
```

```text
-t pdf | html | docx | png | pdf-small …   target format
-o DIR                                     output folder (default: next to the input)
--merge-to all.pdf                         merge all inputs into one PDF
--compress-level 1|2|3                     for -t pdf-small: lossless, medium, strong
--list                                     show what an input can be converted to
--engines                                  show which engines were found (built-in Chromium, Office…)
```

## Build from source

Requires Python 3.10+ (on macOS: macOS 14+, as required by Qt WebEngine).

```bash
git clone https://github.com/VladislavLytkin/MultiConverter.git
cd MultiConverter
python -m pip install -r requirements.txt
python app.py                                   # run the app
```

Build and install a native app on your own machine:

| System | Command | Result |
|---|---|---|
| Windows | double-click `build.bat` | app in `%LOCALAPPDATA%\Programs\MultiConverter`, shortcuts |
| Windows | double-click `installer.bat` | `MultiConverter-Setup-<version>.exe` |
| macOS / Linux | `bash build.sh` | app in `~/Applications` or `~/.local/share`, plus a `.dmg` / `.tar.gz` |

Release packages for every platform are built by GitHub Actions
([`release.yml`](.github/workflows/release.yml)) with
[`installer/build_release.py`](installer/build_release.py); you can run that script locally too.

## Contributing

Bug reports, ideas and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Adding a new format is usually one small class.

Planned: English interface, Pandoc (md ↔ docx ↔ epub ↔ LaTeX), FFmpeg (video and audio),
more PDF tools (split, rotate, watermark), json ↔ yaml ↔ toml.

## License

[MIT](LICENSE) © Vladislav. The installers bundle third-party libraries with their own licenses,
see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<div align="center"><sub>Made by Vladislav</sub></div>
