<div align="center">

<img src="assets/icon-mac.png" width="112" alt="Значок MultiConverter">

# MultiConverter

**Локальный конвертер файлов для Windows, macOS и Linux.**
Код, целые проекты, ноутбуки Jupyter, Markdown с формулами, документы Office и картинки →
PDF и другие форматы. Ничего не отправляется в интернет.

[![CI](https://github.com/VladislavLytkin/MultiConverter/actions/workflows/ci.yml/badge.svg)](https://github.com/VladislavLytkin/MultiConverter/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/VladislavLytkin/MultiConverter?label=скачать&sort=semver)](https://github.com/VladislavLytkin/MultiConverter/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[**Скачать**](https://github.com/VladislavLytkin/MultiConverter/releases/latest) ·
[Возможности](#возможности) · [Командная строка](#командная-строка) ·
[Сборка из исходников](#сборка-из-исходников) · [English](README.md)

<img src="docs/screenshot.png" width="860" alt="Главное окно MultiConverter">

</div>

## Возможности

| Откуда | Куда | Чем |
|---|---|---|
| Код (~150 языков: py, js, ts, java, cpp, cs, go, rs, sql, json, yaml…) | PDF, HTML | Pygments + встроенный Chromium |
| **Папка-проект** | один PDF/HTML: титул с деревом файлов, оглавление, закладки, каждый файл с новой страницы; учитывает `.gitignore` | то же |
| Jupyter `.ipynb` | PDF, HTML с выводами ячеек, графиками, таблицами pandas и **формулами** | то же + KaTeX |
| Markdown, HTML, SVG | PDF (в Markdown тоже работают формулы) | встроенный Chromium |
| doc, docx, rtf, odt, pdf, txt | pdf, docx, doc, rtf, odt, txt, html | Word (Windows) или LibreOffice |
| xls, xlsx, xlsm, ods, csv | pdf, xlsx, xls, ods, csv, html | Excel (Windows) или LibreOffice |
| ppt, pptx, odp | pdf, pptx, ppt, odp, mp4 (mp4 только с PowerPoint) | PowerPoint (Windows) или LibreOffice |
| png, jpg, webp, **heic**, avif, bmp, gif, tiff, ico | png, jpg, webp, bmp, tiff, ico, gif, pdf | Pillow |
| pdf | png / jpg по страницам, **сжатый PDF** (3 уровня) | pdfium, pypdf |
| несколько файлов | **один PDF** с закладкой на каждый файл | pypdf |

- **Цепочки.** Если прямого конвертера нет, программа сама строит путь:
  `md → html → docx`, `docx → pdf → png`, `код → pdf → сжатый pdf`.
- **Формулы** рисуются встроенным KaTeX, интернет не нужен: `$…$`, `$$…$$`, `\begin{align}`,
  матрицы, `\newcommand`, химия `\ce{…}`, выводы SymPy.
- **Проект → PDF** правильно читает cp1251 и другие старые кодировки и пропускает
  `node_modules`, виртуальные окружения, папки сборки, lock-файлы и бинарники.
- **В Windows** — пункты «Открыть в MultiConverter» и «MultiConverter: в PDF»
  в меню правой кнопки мыши и в «Отправить».
- Светлая и тёмная тема, настройки сохраняются между запусками.

<div align="center">
<img src="docs/project-pdf.png" width="860" alt="Папка проекта в одном PDF">
</div>

## Скачать

Установщики для всех систем лежат в [**последнем релизе**](https://github.com/VladislavLytkin/MultiConverter/releases/latest):

| Система | Файл |
|---|---|
| Windows 10/11 (64-бит) | `MultiConverter-…-windows-x64-setup.exe` (или переносной `.zip`) |
| macOS 14+, Apple Silicon (M1–M4) | `MultiConverter-…-macos-arm64.dmg` |
| macOS 14+, Intel | `MultiConverter-…-macos-x86_64.dmg` |
| Ubuntu 22.04+, Debian 12+, Mint 21+ | `multiconverter_…_amd64.deb` → `sudo apt install ./multiconverter_*_amd64.deb` |
| Другие Linux (x86_64, glibc 2.35+: Fedora 36+, openSUSE, Arch…) | `MultiConverter-…-x86_64.AppImage` (или `.tar.gz` с `install.sh` без sudo) |

**Что ещё нужно**

- Для кода, ноутбуков, Markdown, HTML и картинок — ничего: PDF печатает **встроенный Chromium**
  (Qt WebEngine), браузер не нужен.
- Для Word, Excel и PowerPoint — **Microsoft Office** в Windows или
  [**LibreOffice**](https://ru.libreoffice.org/) на любой системе.

**AppImage:** если не запускается, в системе может не быть FUSE — запусти с ключом
`--appimage-extract-and-run` или поставь `.deb` / `.tar.gz`.

**Первый запуск.** Сборки пока не подписаны платными сертификатами:

- *Windows:* если SmartScreen пишет «Windows защитила ваш компьютер», нажми
  **Подробнее → Выполнить в любом случае**.
- *macOS:* открой программу один раз, затем **Системные настройки → Конфиденциальность и
  безопасность → Всё равно открыть**, или в Терминале:
  `xattr -dr com.apple.quarantine /Applications/MultiConverter.app`

## Командная строка

```bash
multiconverter --cli main.py -t pdf                       # Linux, установлен из .deb или .tar.gz
./MultiConverter-0.4.0-x86_64.AppImage --cli main.py -t pdf  # Linux, AppImage
python app.py --cli ~/projects/my-app -t pdf --landscape  # из исходников
```

```text
-t pdf | html | docx | png | pdf-small …   во что конвертировать
-o ПАПКА                                   куда сохранять (по умолчанию рядом)
--merge-to all.pdf                         склеить все входы в один PDF
--compress-level 1|2|3                     для -t pdf-small: без потерь, среднее, сильное
--list                                     во что можно сконвертировать файл
--engines                                  какие браузеры и офисные пакеты найдены
```

В Windows из папки проекта работает `mc.bat`, на macOS и Linux — `bash mc.sh`.

## Сборка из исходников

Нужен Python 3.10+ (на Mac — macOS 14 и новее: этого требует Qt WebEngine).

```bash
git clone https://github.com/VladislavLytkin/MultiConverter.git
cd MultiConverter
python -m pip install -r requirements.txt
python app.py
```

| Система | Команда | Что получится |
|---|---|---|
| Windows | двойной клик по `build.bat` | программа в `%LOCALAPPDATA%\Programs\MultiConverter`, ярлыки |
| Windows | двойной клик по `installer.bat` | `MultiConverter-Setup-<версия>.exe` |
| macOS / Linux | `bash build.sh` | программа в `~/Applications` или `~/.local/share` и `.dmg` / `.tar.gz` |

Установщики для всех систем собирает GitHub Actions ([`release.yml`](.github/workflows/release.yml))
скриптом [`installer/build_release.py`](installer/build_release.py); его можно запустить и у себя.

## Участие

Сообщения об ошибках, идеи и pull request'ы приветствуются — см. [CONTRIBUTING.md](CONTRIBUTING.md).

## Лицензия

[MIT](LICENSE) © Vladislav. Установщики включают сторонние библиотеки со своими лицензиями,
см. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<div align="center"><sub>Made by Vladislav</sub></div>
