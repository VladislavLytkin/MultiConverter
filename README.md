# MultiConverter

*Made by Vladislav*

Локальный конвертер файлов для **Windows 10/11, macOS и Linux** (Ubuntu, Debian, Fedora, Mint…).
Работает офлайн и ничего не отправляет в интернет.

## Что умеет (версия 0.3)

| Откуда | Куда | Чем |
|---|---|---|
| Код (~150 расширений: py, js, ts, java, cpp, cs, go, rs, sql, json, yaml…) | PDF, HTML | Pygments + Microsoft Edge |
| **Папка-проект** | один PDF/HTML: титул с деревом файлов, оглавление, закладки, каждый файл с новой страницы | то же, учитывает `.gitignore` |
| Jupyter `.ipynb` | PDF, HTML: выводы ячеек, графики, таблицы pandas, **формулы** | то же + KaTeX |
| Markdown, HTML, SVG | PDF (в Markdown тоже работают формулы) | Edge / Chrome / Chromium |
| doc, docx, rtf, odt, **pdf**, txt, html | pdf, docx, doc, rtf, odt, txt, html, xps | Word (COM); на macOS/Linux — LibreOffice |
| xls, xlsx, xlsm, xlsb, ods, csv | pdf, xlsx, xls, ods, csv, html, xps | Excel (COM) / LibreOffice |
| ppt, pptx, odp | pdf, pptx, ppt, odp, xps, **mp4** (mp4 только с PowerPoint) | PowerPoint (COM) / LibreOffice |
| png, jpg, webp, heic, avif, bmp, gif, tiff, ico | png, jpg, webp, bmp, tiff, ico, gif, pdf | Pillow |
| pdf | png, jpg (каждая страница отдельным файлом) | pdfium |
| pdf | **PDF (сжатый)**: три уровня, картинки внутри пережимаются, текст остаётся текстом | pypdf + Pillow |
| несколько файлов | **один PDF** (кнопка «Склеить в PDF…»): PDF, код, Word, картинки в любом сочетании, закладка на каждый файл | pypdf |

**Формулы** в ноутбуках и Markdown рисуются встроенным KaTeX — интернет не нужен.
Понимает `$…$`, `$$…$$`, `\(…\)`, `\[…\]`, окружения `\begin{align}`, `equation`, `cases`, матрицы,
`\newcommand` (действует на весь ноутбук), химию `\ce{…}`, выводы SymPy (`text/latex`).
Доллары в коде и суммы вроде «$5 и $10» формулами не считаются. Слишком широкая формула
уменьшается до ширины страницы. Если формулу KaTeX разобрать не может (редкие команды MathJax),
она показывается красным исходником, а остальной документ не страдает.

**Сжатие** работает и в цепочках: например, «код → PDF (сжатый)» или «docx → PDF (сжатый)» делаются за один шаг.
Уровни: *лёгкое* (без потерь, меняется только структура файла), *среднее* (картинки до 1800 px, качество 75),
*сильное* (до 1200 px, качество 55). Если файл и так оптимален, он остаётся как есть, хуже не станет.

**Склейка:** выдели файлы (или не выделяй, тогда возьмутся все), расставь порядок кнопками ↑ ↓ и нажми
«Склеить в PDF…». Файлы, которые нельзя превратить в PDF, пропускаются, об этом будет строка в журнале.

Если прямого конвертера нет, приложение само строит цепочку: `md → html → docx`,
`docx → pdf → png`, `svg → pdf → png`. Список «Во что» показывает только то, что реально доступно.

## Установка

> **Эта папка — копия для Mac (версия 0.3.1).** Windows-файлов (`*.bat`, скрипт Inno Setup) в ней нет:
> они лежат в папке проекта на компьютере с Windows. Разделы про Windows ниже оставлены для справки.
>
> **На Mac нужно:** Python 3.9+ (python.org или `brew install python`), **Google Chrome** (или Edge,
> Chromium, Brave — без него не делается PDF из кода, ноутбуков и Markdown; Safari и Firefox не подходят)
> и, для Word/Excel/PowerPoint, LibreOffice. Дальше одна команда в Терминале: `bash build.sh`.

### Windows

Нужен Python 3.10+ (подойдёт Anaconda или python.org).

1. Двойной клик по **`build.bat`**. Первый раз занимает несколько минут: скрипт ставит
   зависимости и собирает приложение.
2. Приложение появится в `%LOCALAPPDATA%\Programs\MultiConverter`, ярлыки будут
   на рабочем столе и в меню «Пуск».
3. Пункты в контекстное меню Проводника включаются в приложении: Сервис → «Пункты в контекстном меню Проводника».

Окружение Python и временные файлы сборки лежат в `%LOCALAPPDATA%\MultiConverter-dev`,
а не в этой папке: так OneDrive не синхронизирует сотни мегабайт библиотек.

### macOS и Linux

```
bash build.sh
```

Нужны Python 3.9+ и браузер на Chromium (Chrome, Edge, Chromium или Brave), для документов Office ещё LibreOffice.
sudo не нужен.

- **macOS:** программа ставится в `~/Applications` (видна в Launchpad), рядом появляется
  `MultiConverter-<версия>-mac-<arm64|x86_64>.dmg` для другого Mac с таким же процессором.
  Программа не подписана сертификатом Apple, поэтому на другом Mac первый раз её нужно
  открыть правым кликом → «Открыть».
- **Linux:** программа ставится в `~/.local/share/MultiConverter`, значок появляется в меню
  приложений и на рабочем столе, в терминале работает команда `multiconverter`. Рядом появляется
  `MultiConverter-<версия>-linux-x86_64.tar.gz`: на другом компьютере его нужно распаковать
  и запустить `install.sh` (удаление: `~/.local/share/MultiConverter/uninstall.sh --uninstall`).
- **Ubuntu:**
  ```
  sudo apt install python3-venv libxcb-cursor0 libreoffice
  ```
  Chromium из snap тоже подходит, программа это учитывает.
- `bash run.sh` запускает программу из исходников, `bash mc.sh файл -t pdf` — командная строка.

### Установщик для другого компьютера с Windows

**`installer.bat`** собирает один файл `MultiConverter-Setup-<версия>.exe` прямо в этой папке.
В первый раз он сам поставит бесплатный Inno Setup через winget. Установщик:
- работает без прав администратора и без Python, на Windows 10/11 x64;
- показывает мастер на русском, создаёт ярлыки на рабочем столе и в «Пуске»;
- по желанию добавляет пункты в меню правой кнопки мыши;
- удаляется через «Параметры → Приложения», при удалении убирает и пункты меню;
- при повторном запуске обновляет установленную версию.

Программа на этом компьютере при сборке установщика не меняется.

- **`run.bat`** запускает приложение из исходников без сборки (удобно, пока правишь код).
- **`mc.bat`** — командная строка:
  ```
  mc main.py -t pdf
  mc C:\Projects\my-app -t pdf --landscape --theme github-dark
  mc report.docx slides.pptx -t pdf -o C:\out
  mc scan.pdf -t pdf-small --compress-level 3     # сжать PDF
  mc a.pdf b.docx main.py --merge-to all.pdf      # склеить в один PDF
  mc file.md --list          # во что можно сконвертировать
  mc --engines               # какие движки найдены
  ```

## Как пользоваться

- Перетащи файлы или папку в окно, выбери формат в колонке «Во что» (или сразу для
  всех через «Все в:») и нажми **Конвертировать**.
- Двойной клик по готовой строке откроет файл в Проводнике. Правый клик — открыть
  результат или убрать строку из списка.
- Справа настройки PDF из кода: тема, шрифт, размер, номера строк, перенос, ориентация.
  Они сохраняются между запусками.
- Контекстное меню (Сервис → «Пункты в контекстном меню Проводника»): «Открыть в
  MultiConverter» и «MultiConverter: в PDF» (сразу конвертирует). В Windows 11 они
  в «Показать дополнительные параметры» (Shift + правый клик). Ещё приложение
  появляется в меню «Отправить», и туда можно отправить сразу много файлов.
- Если окно уже открыто, файлы из Проводника добавляются в него, второе окно не появляется.

## Устройство

```
app.py                      точка входа (GUI / --cli / --register-shell)
multiconverter/
  core/registry.py          граф форматов, поиск цепочки (Дейкстра), запуск шагов
  core/formats.py           расширения и названия форматов
  core/engines.py           поиск Edge/Chrome и Office
  core/pdf_tools.py         сжатие и склейка PDF
  core/jobs.py              задача и имя выходного файла (без перезаписи: file (1).pdf)
  converters/code_html.py   код, ipynb, markdown, папка-проект → HTML
  converters/html_common.py стили печати, подсветка, угадывание кодировки (utf-8/cp1251)
  converters/html_pdf.py    HTML → PDF: Edge/Chrome/Chromium через DevTools (запасной способ — --print-to-pdf)
  converters/mathtex.py     формулы: поиск $…$ и т.п., KaTeX внутри документа
  converters/libreoffice.py документы Office на macOS/Linux
  converters/office.py      Word / Excel / PowerPoint через COM
  converters/images.py      картинки, PDF → картинки
  gui/                      окно на PySide6, один экземпляр
  shell_integration.py      контекстное меню и «Отправить»
```

### Как добавить конвертер

```python
class MyConverter(Converter):
    name = "Мой"
    inputs = frozenset({"abc"})
    outputs = frozenset({"pdf", "html"})
    cost = 1                      # чем выше, тем реже выбирается в цепочках

    def available(self):          # например, проверить, что установлена программа
        return shutil.which("tool") is not None

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        progress("Работаю…")
        ...
        return dst
```

Потом добавь класс в список `_ALL` в `converters/__init__.py`. Интерфейс и цепочки
подхватят его автоматически.

## Что дальше

- Pandoc: md ↔ docx ↔ epub ↔ rst ↔ latex
- FFmpeg: видео и аудио (mp4 → mp3/gif, mkv → mp4, сжатие)
- PDF-инструменты: разбиение на части, поворот, водяной знак, пароль
- json ↔ yaml ↔ toml, csv ↔ xlsx без Excel
- Пресеты, режим «наблюдать за папкой», установка движков через winget
