# Third-party software

MultiConverter's own source code is released under the [MIT License](LICENSE).

The ready-made installers on the [Releases page](https://github.com/VladislavLytkin/MultiConverter/releases)
also bundle the Python runtime and the libraries below. Each keeps its own license.

| Component | Used for | License |
|---|---|---|
| [Python](https://www.python.org/) | runtime | PSF License |
| [Qt for Python (PySide6)](https://doc.qt.io/qtforpython/) | user interface | LGPL-3.0 |
| [Pygments](https://pygments.org/) | syntax highlighting | BSD-2-Clause |
| [Python-Markdown](https://python-markdown.github.io/) | Markdown rendering | BSD-3-Clause |
| [pathspec](https://github.com/cpburnz/python-pathspec) | `.gitignore` handling | MPL-2.0 |
| [Pillow](https://python-pillow.org/) | images | MIT-CMU (HPND) |
| [pillow-heif](https://github.com/bigcat88/pillow_heif) | HEIC/AVIF images | BSD-3-Clause; its binary wheels bundle libheif and libde265 (LGPL-3.0) and **x265 (GPL-2.0)** |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) / PDFium | PDF rendering | Apache-2.0 / BSD-3-Clause |
| [pypdf](https://github.com/py-pdf/pypdf) | PDF compression and merging | BSD-3-Clause |
| [websocket-client](https://github.com/websocket-client/websocket-client) | browser control for HTML → PDF | Apache-2.0 |
| [pywin32](https://github.com/mhammond/pywin32) (Windows only) | Microsoft Office automation | PSF |
| [KaTeX](https://katex.org/) | math formulas | MIT |
| [PyInstaller](https://pyinstaller.org/) bootloader | packaging | GPL-2.0 with a bootloader exception |

Because the pillow-heif binaries include x265, the **installers as a whole** are distributed
under terms compatible with the GPL-2.0. The complete source code of MultiConverter is
available in this repository, and the sources of every bundled component are linked above.

LGPL libraries (Qt, libheif, libde265) are shipped as separate shared libraries and can be
replaced by the user.

External programs that MultiConverter can call but does **not** bundle — Microsoft Edge,
Google Chrome, Chromium, LibreOffice and Microsoft Office — are used only if they are already
installed on the computer.
