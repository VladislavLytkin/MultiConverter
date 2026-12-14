# Third-party software

MultiConverter's own source code is released under the [MIT License](LICENSE).

The ready-made installers on the [Releases page](https://github.com/VladislavLytkin/MultiConverter/releases)
also bundle the Python runtime and the libraries below. Each keeps its own license.

| Component | Used for | License |
|---|---|---|
| [Python](https://www.python.org/) | runtime | PSF License |
| [Qt for Python (PySide6)](https://doc.qt.io/qtforpython/) | user interface | LGPL-3.0 |
| [Qt WebEngine](https://doc.qt.io/qt-6/qtwebengine-index.html) (PySide6-WebEngine) | built-in Chromium: HTML, code, Markdown, notebooks → PDF | LGPL-3.0; Chromium: BSD-3-Clause and others |
| [Pygments](https://pygments.org/) | syntax highlighting | BSD-2-Clause |
| [Python-Markdown](https://python-markdown.github.io/) | Markdown rendering | BSD-3-Clause |
| [pathspec](https://github.com/cpburnz/python-pathspec) | `.gitignore` handling | MPL-2.0 |
| [Pillow](https://python-pillow.org/) | images | MIT-CMU (HPND) |
| [pi-heif](https://github.com/bigcat88/pillow_heif) | reading HEIC photos | BSD-3-Clause; bundles libheif and libde265 (LGPL-3.0) |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) / PDFium | PDF rendering | Apache-2.0 / BSD-3-Clause |
| [pypdf](https://github.com/py-pdf/pypdf) | PDF compression and merging | BSD-3-Clause |
| [pywin32](https://github.com/mhammond/pywin32) (Windows only) | Microsoft Office automation | PSF |
| [KaTeX](https://katex.org/) | math formulas | MIT |
| [PyInstaller](https://pyinstaller.org/) bootloader | packaging | GPL-2.0 with a bootloader exception |

The full license texts are shipped inside the installed program, in the `licenses` folder
(collected by `installer/collect_licenses.py`; the KaTeX license is in `assets/katex/LICENSE`).
The complete source code of MultiConverter is in this repository, and the sources of every
bundled component are linked above.

LGPL libraries (Qt, libheif, libde265) are shipped as separate shared libraries and can be
replaced by the user.

External programs that MultiConverter can call but does **not** bundle — LibreOffice and
Microsoft Office — are used only if they are already installed on the computer.
