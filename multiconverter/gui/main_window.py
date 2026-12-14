"""Главное окно MultiConverter."""
from __future__ import annotations

import itertools
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QRunnable, QSettings, Qt, QThreadPool, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSpinBox,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import APP_NAME, AUTHOR, __version__
from ..converters import load_all
from ..converters.html_common import DEFAULT_OPTIONS, available_themes
from ..core.engines import engines_report
from ..core.formats import detect, label, normalize
from ..core.jobs import Job, unique_path
from ..core.pdf_tools import LEVEL_NAMES, merge_pdfs
from .theme import Colors

COL_FILE, COL_FROM, COL_TO, COL_STATUS = range(4)
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent)) / "assets"


# ---------------------------------------------------------------- платформа
def reveal_in_file_manager(path: Path) -> None:
    """Показать файл: Проводник (Windows), Finder (macOS), файловый менеджер (Linux)."""
    path = Path(path)
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(path)])
            return
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
            return
        # Linux: Nautilus/Dolphin/Nemo понимают «показать файл» через D-Bus
        if shutil.which("dbus-send"):
            r = subprocess.run(
                ["dbus-send", "--session", "--dest=org.freedesktop.FileManager1", "--type=method_call",
                 "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1.ShowItems",
                 f"array:string:{path.resolve().as_uri()}", "string:"],
                capture_output=True, timeout=5)
            if r.returncode == 0:
                return
    except (OSError, subprocess.SubprocessError):
        pass
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent if path.is_file() else path)))


def _mono_fonts() -> list[str]:
    """Моноширинные шрифты, которые реально есть в системе (+ первым — популярные)."""
    from PySide6.QtGui import QFontDatabase
    installed = set(QFontDatabase.families())
    wanted = ["JetBrains Mono", "Cascadia Code", "Consolas", "SF Mono", "Menlo", "Fira Code",
              "Ubuntu Mono", "DejaVu Sans Mono", "Liberation Mono", "Courier New"]
    have = [f for f in wanted if f in installed]
    return have or ["Consolas" if sys.platform == "win32" else "Menlo" if sys.platform == "darwin"
                    else "DejaVu Sans Mono"]


# ---------------------------------------------------------------- фоновые задачи
class WorkerSignals(QObject):
    progress = Signal(int, str)
    finished = Signal(int, bool, str)


class Worker(QRunnable):
    def __init__(self, job_id: int, job: Job, options: dict, out_dir: Path | None, cancel_flag):
        super().__init__()
        self.job_id, self.job, self.options, self.out_dir = job_id, job, options, out_dir
        self.cancel_flag = cancel_flag
        self.signals = WorkerSignals()

    def run(self):
        if self.cancel_flag():
            self.signals.finished.emit(self.job_id, False, "Отменено")
            return
        try:
            res = self.job.run(self.options, self.out_dir,
                               lambda m: self.signals.progress.emit(self.job_id, m))
            self.signals.finished.emit(self.job_id, True, str(res))
        except Exception as e:  # noqa: BLE001
            self.signals.finished.emit(self.job_id, False, self.job.error or str(e))


class MergeSignals(QObject):
    progress = Signal(str)
    finished = Signal(bool, str)


class MergeWorker(QRunnable):
    def __init__(self, items, dst: Path, options: dict):
        super().__init__()
        self.items, self.dst, self.options = items, dst, options
        self.signals = MergeSignals()

    def run(self):
        try:
            res = merge_pdfs(self.items, self.dst, self.options, self.signals.progress.emit)
            self.signals.finished.emit(True, str(res))
        except Exception as e:  # noqa: BLE001
            self.signals.finished.emit(False, str(e))


# ---------------------------------------------------------------- зона перетаскивания
class DropZone(QLabel):
    def __init__(self, parent=None):
        super().__init__("Перетащи сюда файлы или папки\nили нажми, чтобы выбрать", parent)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(92)
        self.setObjectName("DropZone")
        self.setCursor(Qt.PointingHandCursor)
        self._on = False
        self.colors = Colors.from_palette(self.palette())
        self._highlight(False)

    def set_colors(self, colors: Colors):
        self.colors = colors
        self._highlight(self._on)

    def _highlight(self, on: bool):
        self._on = on
        c = self.colors
        border = c.accent.name() if on else c.border.name()
        bg = (f"rgba({c.accent.red()},{c.accent.green()},{c.accent.blue()},0.12)"
              if on else "transparent")
        self.setStyleSheet(
            f"#DropZone {{ border: 2px dashed {border}; border-radius: 10px; font-size: 13px;"
            f" color: {c.text.name()}; background: {bg}; }}")

    clicked = Signal()

    def mouseReleaseEvent(self, e):
        self.clicked.emit()


# ---------------------------------------------------------------- окно
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.registry = load_all()
        self.settings = QSettings(APP_NAME, APP_NAME)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(max(2, min(4, (os.cpu_count() or 4) // 2)))
        self.jobs: dict[int, Job] = {}
        self._ids = itertools.count(1)
        self._running = 0
        self._merging = False
        self._cancel = False

        self.setWindowTitle(f"{APP_NAME} {__version__}")
        icon = ASSETS / "icon.ico"
        if icon.exists():
            self.setWindowIcon(QIcon(str(icon)))
        self.resize(1180, 720)
        self.setAcceptDrops(True)
        self._build_menu()
        self._build_ui()
        made_by = QLabel(f"Made by {AUTHOR}")
        made_by.setObjectName("Hint")
        made_by.setContentsMargins(0, 0, 8, 0)
        self.statusBar().addPermanentWidget(made_by)
        self._load_settings()
        self.colors = None
        self._apply_theme()
        hints = QApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):   # Qt 6.5+: переключение светлой/тёмной темы Windows
            hints.colorSchemeChanged.connect(lambda *_: self._apply_theme())

    # ---------------- интерфейс
    def _build_menu(self):
        m = self.menuBar()
        f = m.addMenu("&Файл")
        a = QAction("Добавить файлы…", self, shortcut=QKeySequence.Open, triggered=self.pick_files)
        f.addAction(a)
        f.addAction(QAction("Добавить папку (проект)…", self, shortcut="Ctrl+Shift+O",
                            triggered=self.pick_folder))
        f.addSeparator()
        f.addAction(QAction("Очистить список", self, triggered=self.clear_jobs))
        f.addSeparator()
        f.addAction(QAction("Выход", self, shortcut="Ctrl+Q", triggered=self.close))

        t = m.addMenu("&Сервис")
        self.act_shell = QAction("Пункты в контекстном меню Проводника", self, checkable=True,
                                 triggered=self.toggle_shell)
        t.addAction(self.act_shell)
        t.addAction(QAction("Найденные движки…", self, triggered=self.show_engines))
        t.addAction(QAction("Сбросить настройки", self, triggered=self.reset_settings))
        if sys.platform != "win32":
            self.act_shell.setEnabled(False)
        else:
            from ..shell_integration import is_registered
            self.act_shell.setChecked(is_registered())

        h = m.addMenu("&Справка")
        h.addAction(QAction("О программе", self, triggered=self.about))

    def _build_ui(self):
        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        # ----- левая часть: очередь
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(12, 12, 6, 12)

        self.drop = DropZone()
        self.drop.clicked.connect(self.pick_files)
        lv.addWidget(self.drop)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Все в:"))
        self.all_to = QComboBox()
        self.all_to.setMinimumWidth(160)
        self.all_to.activated.connect(self.apply_all_target)
        bar.addWidget(self.all_to)
        bar.addStretch(1)
        b_up = QPushButton("↑")
        b_down = QPushButton("↓")
        for b, d in ((b_up, -1), (b_down, 1)):
            b.setFixedWidth(34)
            b.setToolTip("Передвинуть выбранные строки (порядок важен для склейки)")
            b.clicked.connect(lambda _=False, d=d: self.move_selected(d))
        self.btn_merge = QPushButton("Склеить в PDF…")
        self.btn_merge.setToolTip("Склеить выбранные файлы (или все, если ничего не выбрано) в один PDF.\n"
                                  "Не-PDF сначала превращаются в PDF автоматически.")
        self.btn_merge.clicked.connect(self.merge_selected)
        b_folder = QPushButton("Папка-проект…")
        b_folder.clicked.connect(self.pick_folder)
        b_clear = QPushButton("Очистить")
        b_clear.clicked.connect(self.clear_jobs)
        bar.addWidget(b_up)
        bar.addWidget(b_down)
        bar.addWidget(self.btn_merge)
        bar.addWidget(b_folder)
        bar.addWidget(b_clear)
        lv.addLayout(bar)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Файл", "Тип", "Во что", "Статус"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(COL_FILE, QHeaderView.Stretch)
        hh.setSectionResizeMode(COL_FROM, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(COL_TO, QHeaderView.Fixed)
        hh.setSectionResizeMode(COL_STATUS, QHeaderView.Stretch)
        self.table.setColumnWidth(COL_TO, 170)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._row_menu)
        self.table.cellDoubleClicked.connect(lambda r, c: self.open_result(r, reveal=True))
        lv.addWidget(self.table, 1)

        out = QHBoxLayout()
        out.addWidget(QLabel("Сохранять:"))
        self.out_mode = QComboBox()
        self.out_mode.addItems(["рядом с исходником", "в папку:"])
        self.out_dir = QLineEdit()
        self.out_dir.setPlaceholderText("выбери папку…")
        b_out = QPushButton("…")
        b_out.setFixedWidth(32)
        b_out.clicked.connect(self.pick_out_dir)
        self.out_mode.currentIndexChanged.connect(
            lambda i: (self.out_dir.setEnabled(i == 1), b_out.setEnabled(i == 1)))
        self.overwrite = QCheckBox("перезаписывать")
        out.addWidget(self.out_mode)
        out.addWidget(self.out_dir, 1)
        out.addWidget(b_out)
        out.addWidget(self.overwrite)
        lv.addLayout(out)

        run = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(True)
        self.btn_run = QPushButton("Конвертировать")
        self.btn_run.setMinimumHeight(34)
        self.btn_run.setStyleSheet("QPushButton { font-weight: 600; padding: 0 22px; }")
        self.btn_run.clicked.connect(self.start)
        self.btn_cancel = QPushButton("Стоп")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel)
        run.addWidget(self.progress, 1)
        run.addWidget(self.btn_cancel)
        run.addWidget(self.btn_run)
        lv.addLayout(run)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(3000)
        self.log.setFixedHeight(110)
        self.log.setPlaceholderText("Журнал")
        lv.addWidget(self.log)
        splitter.addWidget(left)

        # ----- правая часть: настройки
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        panel = QWidget()
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(6, 12, 12, 12)

        g = QGroupBox("Код → PDF / HTML")
        fl = QFormLayout(g)
        self.o_theme = QComboBox()
        self.o_theme.addItems(available_themes())
        self.o_font = QComboBox()
        self.o_font.setEditable(True)
        self.o_font.addItems(_mono_fonts())
        self.o_size = QDoubleSpinBox()
        self.o_size.setRange(5, 16)
        self.o_size.setDecimals(1)
        self.o_size.setSingleStep(0.5)
        self.o_size.setSuffix(" pt")
        self.o_paper = QComboBox()
        self.o_paper.addItems(["A4", "A3", "A5", "Letter", "Legal"])
        self.o_ln = QCheckBox("Номера строк")
        self.o_wrap = QCheckBox("Переносить длинные строки")
        self.o_land = QCheckBox("Альбомная ориентация")
        self.o_pages = QCheckBox("Номера страниц")
        self.o_header = QCheckBox("Имя файла внизу страницы")
        fl.addRow("Тема:", self.o_theme)
        fl.addRow("Шрифт:", self.o_font)
        fl.addRow("Размер:", self.o_size)
        fl.addRow("Бумага:", self.o_paper)
        for w in (self.o_ln, self.o_wrap, self.o_land, self.o_pages, self.o_header):
            fl.addRow(w)
        pv.addWidget(g)

        g = QGroupBox("Папка-проект → один PDF")
        fl = QFormLayout(g)
        self.o_newpage = QCheckBox("Каждый файл с новой страницы")
        self.o_gitignore = QCheckBox("Учитывать .gitignore")
        self.o_tree = QCheckBox("Дерево файлов на титуле")
        self.o_maxkb = QSpinBox()
        self.o_maxkb.setRange(1, 100_000)
        self.o_maxkb.setSuffix(" КБ")
        self.o_excl = QPlainTextEdit()
        self.o_excl.setPlaceholderText("Доп. исключения, по одному в строке:\ntests/\n*.generated.ts")
        self.o_excl.setFixedHeight(70)
        for w in (self.o_newpage, self.o_gitignore, self.o_tree):
            fl.addRow(w)
        fl.addRow("Файлы до:", self.o_maxkb)
        fl.addRow(self.o_excl)
        hint = QLabel("node_modules, .venv, .git, build, lock-файлы и бинарники пропускаются всегда.")
        hint.setWordWrap(True)
        hint.setObjectName("Hint")
        fl.addRow(hint)
        pv.addWidget(g)

        g = QGroupBox("Office и картинки")
        fl = QFormLayout(g)
        self.o_xlfit = QCheckBox("Excel → PDF: вписать лист по ширине")
        self.o_quality = QSpinBox()
        self.o_quality.setRange(10, 100)
        self.o_quality.setSuffix(" %")
        self.o_dpi = QSpinBox()
        self.o_dpi.setRange(36, 600)
        self.o_dpi.setSuffix(" dpi")
        fl.addRow(self.o_xlfit)
        fl.addRow("Качество JPEG/WebP:", self.o_quality)
        fl.addRow("PDF ↔ картинки:", self.o_dpi)
        pv.addWidget(g)

        g = QGroupBox("PDF: сжатие и склейка")
        fl = QFormLayout(g)
        self.o_level = QComboBox()
        for lv, name in LEVEL_NAMES.items():
            self.o_level.addItem(name, lv)
        self.o_bookmarks = QCheckBox("Склейка: закладка на каждый файл")
        fl.addRow("Сжатие:", self.o_level)
        fl.addRow(self.o_bookmarks)
        hint = QLabel("Сжатие: выбери в колонке «Во что» пункт «PDF (сжатый)». Среднее и сильное "
                      "пережимают картинки внутри PDF; текст остаётся текстом. Если файл уже "
                      "оптимален, он остаётся как есть.")
        hint.setWordWrap(True)
        hint.setObjectName("Hint")
        fl.addRow(hint)
        pv.insertWidget(0, g)
        pv.addStretch(1)

        scroll.setWidget(panel)
        scroll.setMinimumWidth(320)
        splitter.addWidget(scroll)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([820, 360])

    # ---------------- настройки
    def options(self) -> dict:
        font = self.o_font.currentText().strip() or "Consolas"
        return {
            **DEFAULT_OPTIONS,
            "theme": self.o_theme.currentText(),
            "font": f"{font}, Cascadia Code, Consolas",
            "font_size": self.o_size.value(),
            "paper": self.o_paper.currentText(),
            "line_numbers": self.o_ln.isChecked(),
            "wrap": self.o_wrap.isChecked(),
            "landscape": self.o_land.isChecked(),
            "page_numbers": self.o_pages.isChecked(),
            "header": self.o_header.isChecked(),
            "new_page_per_file": self.o_newpage.isChecked(),
            "use_gitignore": self.o_gitignore.isChecked(),
            "include_tree": self.o_tree.isChecked(),
            "max_file_kb": self.o_maxkb.value(),
            "extra_excludes": self.o_excl.toPlainText(),
            "excel_fit_width": self.o_xlfit.isChecked(),
            "jpeg_quality": self.o_quality.value(),
            "pdf_dpi": self.o_dpi.value(),
            "pdf_compress_level": self.o_level.currentData(),
            "merge_bookmarks": self.o_bookmarks.isChecked(),
            "overwrite": self.overwrite.isChecked(),
            "_font_name": font,
            "_out_mode": self.out_mode.currentIndex(),
            "_out_dir": self.out_dir.text(),
        }

    def _apply_options(self, o: dict):
        o = {**DEFAULT_OPTIONS, **o}
        self.o_theme.setCurrentText(o["theme"])
        self.o_font.setCurrentText(o.get("_font_name") or o["font"].split(",")[0].strip())
        self.o_size.setValue(float(o["font_size"]))
        self.o_paper.setCurrentText(o["paper"])
        self.o_ln.setChecked(bool(o["line_numbers"]))
        self.o_wrap.setChecked(bool(o["wrap"]))
        self.o_land.setChecked(bool(o["landscape"]))
        self.o_pages.setChecked(bool(o["page_numbers"]))
        self.o_header.setChecked(bool(o["header"]))
        self.o_newpage.setChecked(bool(o["new_page_per_file"]))
        self.o_gitignore.setChecked(bool(o["use_gitignore"]))
        self.o_tree.setChecked(bool(o["include_tree"]))
        self.o_maxkb.setValue(int(o["max_file_kb"]))
        self.o_excl.setPlainText(o["extra_excludes"])
        self.o_xlfit.setChecked(bool(o["excel_fit_width"]))
        self.o_quality.setValue(int(o["jpeg_quality"]))
        self.o_dpi.setValue(int(o["pdf_dpi"]))
        self.o_level.setCurrentIndex(max(0, self.o_level.findData(int(o["pdf_compress_level"]))))
        self.o_bookmarks.setChecked(bool(o["merge_bookmarks"]))
        self.overwrite.setChecked(bool(o.get("overwrite", False)))
        self.out_mode.setCurrentIndex(int(o.get("_out_mode", 0)))
        self.out_dir.setText(o.get("_out_dir", ""))
        self.out_dir.setEnabled(self.out_mode.currentIndex() == 1)

    def _load_settings(self):
        raw = self.settings.value("options", "")
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            data = {}
        self._apply_options(data)
        geo = self.settings.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        self._refresh_all_to()

    def _save_settings(self):
        self.settings.setValue("options", json.dumps(self.options(), ensure_ascii=False))
        self.settings.setValue("geometry", self.saveGeometry())

    def reset_settings(self):
        self._apply_options({})

    # ---------------- тема
    def _apply_theme(self):
        """Пересчитать цвета под текущую палитру (светлая/тёмная тема)."""
        colors = Colors.from_palette(QApplication.palette())
        if self.colors and self.colors.muted == colors.muted and self.colors.text == colors.text:
            return
        self.colors = colors
        m = colors.muted.name()
        self.setStyleSheet(
            f"QLabel#Hint {{ color: {m}; font-size: 11px; }}"
            f"QStatusBar {{ color: {colors.text.name()}; }}")
        # Плейсхолдеры полей ввода («выбери папку…», «Журнал»…)
        for w in (self.out_dir, self.o_excl, self.log):
            pal = w.palette()
            for grp in (QPalette.Active, QPalette.Inactive):
                pal.setColor(grp, QPalette.PlaceholderText, colors.muted)
            # В отключённом поле — чуть бледнее, но всё ещё читаемо (контраст ≥ 3:1)
            pal.setColor(QPalette.Disabled, QPalette.PlaceholderText, colors.border)
            w.setPalette(pal)
        self.drop.set_colors(colors)
        # Перекрасить уже показанные статусы ✓/✗
        for r in range(self.table.rowCount()):
            jid = self.table.item(r, COL_FILE).data(Qt.UserRole)
            job = self.jobs.get(jid)
            it = self.table.item(r, COL_STATUS)
            if job and job.status_kind and it:
                it.setForeground(colors.ok if job.status_kind == "ok" else colors.err)

    def changeEvent(self, e):
        if e.type() in (QEvent.ApplicationPaletteChange, QEvent.PaletteChange):
            self._apply_theme()
        super().changeEvent(e)

    def closeEvent(self, e):
        self._save_settings()
        super().closeEvent(e)

    # ---------------- добавление файлов
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.drop._highlight(True)

    def dragLeaveEvent(self, e):
        self.drop._highlight(False)

    def dropEvent(self, e):
        self.drop._highlight(False)
        self.add_paths([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])

    def pick_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Выбери файлы", self.settings.value("last_dir", ""))
        if files:
            self.settings.setValue("last_dir", str(Path(files[0]).parent))
            self.add_paths([Path(f) for f in files])

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Папка проекта", self.settings.value("last_dir", ""))
        if d:
            self.add_paths([Path(d)])

    def pick_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Куда сохранять", self.out_dir.text())
        if d:
            self.out_dir.setText(d)
            self.out_mode.setCurrentIndex(1)

    def add_paths(self, paths: list[Path], target: str | None = None) -> list[int]:
        added = []
        existing = {j.src.resolve() for j in self.jobs.values()}
        for p in paths:
            if not p.exists() or p.resolve() in existing:
                continue
            fmt = detect(p)
            targets = self.registry.targets(fmt)
            if not targets:
                self._log(f"Пропущен {p.name}: не знаю, во что конвертировать .{fmt}")
                continue
            default = normalize(target) if target and normalize(target) in targets else (
                "pdf" if "pdf" in targets else "pdf-small" if "pdf-small" in targets else targets[0])
            job_id = next(self._ids)
            job = Job(src=p, src_fmt=fmt, dst_fmt=default)
            self.jobs[job_id] = job
            self._add_row(job_id, job, targets)
            added.append(job_id)
        self._refresh_all_to()
        return added

    def _add_row(self, job_id: int, job: Job, targets: list[str]):
        r = self.table.rowCount()
        self.table.insertRow(r)
        name = QTableWidgetItem(("📁 " if job.is_folder else "") + job.src.name)
        name.setToolTip(str(job.src))
        name.setData(Qt.UserRole, job_id)
        self.table.setItem(r, COL_FILE, name)
        self.table.setItem(r, COL_FROM, QTableWidgetItem(label(job.src_fmt)))
        combo = QComboBox()
        for t in targets:
            combo.addItem(label(t), t)
        combo.setCurrentIndex(max(0, targets.index(job.dst_fmt)))
        combo.currentIndexChanged.connect(lambda _i, c=combo, j=job: setattr(j, "dst_fmt", c.currentData()))
        self.table.setCellWidget(r, COL_TO, combo)
        st = QTableWidgetItem(job.status)
        st.setToolTip(job.status)
        if job.status_kind:
            st.setForeground(self.colors.ok if job.status_kind == "ok" else self.colors.err)
        self.table.setItem(r, COL_STATUS, st)

    def _row_of(self, job_id: int) -> int:
        for r in range(self.table.rowCount()):
            if self.table.item(r, COL_FILE).data(Qt.UserRole) == job_id:
                return r
        return -1

    def _job_at(self, row: int) -> tuple[int, Job]:
        jid = self.table.item(row, COL_FILE).data(Qt.UserRole)
        return jid, self.jobs[jid]

    def _refresh_all_to(self):
        """«Все в:» — форматы, доступные хотя бы для одного файла в списке."""
        fmts = sorted({t for j in self.jobs.values() for t in self.registry.targets(j.src_fmt)})
        self.all_to.blockSignals(True)
        self.all_to.clear()
        self.all_to.addItem("— выбрать —", None)
        for f in fmts:
            self.all_to.addItem(label(f), f)
        self.all_to.blockSignals(False)

    def apply_all_target(self, idx: int):
        fmt = self.all_to.itemData(idx)
        if not fmt:
            return
        for r in range(self.table.rowCount()):
            combo: QComboBox = self.table.cellWidget(r, COL_TO)
            i = combo.findData(fmt)
            if i >= 0:
                combo.setCurrentIndex(i)

    def clear_jobs(self):
        if self._running or self._merging:
            return
        self.jobs.clear()
        self.table.setRowCount(0)
        self.progress.setValue(0)
        self._refresh_all_to()

    def _row_menu(self, pos):
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        jid, job = self._job_at(row)
        m = QMenu(self)
        a_open = m.addAction("Открыть результат", lambda: self.open_result(row))
        a_show = m.addAction("Показать в папке", lambda: self.open_result(row, reveal=True))
        a_open.setEnabled(job.result is not None)
        a_show.setEnabled(job.result is not None)
        m.addSeparator()
        a_del = m.addAction("Убрать из списка", lambda: self._remove(jid))
        a_del.setEnabled(not self._running)
        m.exec(self.table.viewport().mapToGlobal(pos))

    def _remove(self, jid: int):
        r = self._row_of(jid)
        if r >= 0:
            self.table.removeRow(r)
        self.jobs.pop(jid, None)
        self._refresh_all_to()

    def open_result(self, row: int, reveal: bool = False):
        _, job = self._job_at(row)
        if not job.result:
            return
        if reveal:
            reveal_in_file_manager(job.result)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(job.result)))

    def _rebuild_table(self, select_ids=()):
        self.table.setRowCount(0)
        for jid, job in self.jobs.items():
            self._add_row(jid, job, self.registry.targets(job.src_fmt))
        self.table.clearSelection()
        for jid in select_ids:
            r = self._row_of(jid)
            if r >= 0:
                self.table.selectRow(r)

    def _selected_ids(self) -> list[int]:
        rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        return [self._job_at(r)[0] for r in rows]

    def move_selected(self, delta: int):
        if self._running or self._merging:
            return
        ids = self._selected_ids()
        if not ids:
            return
        order = list(self.jobs)
        idx = sorted(order.index(i) for i in ids)
        if delta < 0 and idx[0] == 0 or delta > 0 and idx[-1] == len(order) - 1:
            return
        for i in (idx if delta < 0 else reversed(idx)):
            order[i], order[i + delta] = order[i + delta], order[i]
        self.jobs = {jid: self.jobs[jid] for jid in order}
        self._rebuild_table(ids)

    def merge_selected(self):
        if self._running or self._merging:
            return
        ids = self._selected_ids()
        if len(ids) < 2:
            ids = list(self.jobs)
        items, skipped = [], []
        for jid in ids:
            job = self.jobs[jid]
            if job.src_fmt == "pdf" or "pdf" in self.registry.targets(job.src_fmt):
                items.append((job.src, job.src_fmt))
            else:
                skipped.append(job.src.name)
        if len(items) < 2:
            QMessageBox.information(self, APP_NAME, "Для склейки нужно хотя бы два файла, "
                                    "которые можно превратить в PDF. Добавь их в список.")
            return
        o = self.options()
        folder = Path(o["_out_dir"]) if o["_out_mode"] == 1 and o["_out_dir"] else items[0][0].parent
        default = unique_path(folder / "Объединённый.pdf")
        path, _ = QFileDialog.getSaveFileName(self, "Куда сохранить объединённый PDF",
                                              str(default), "PDF (*.pdf)")
        if not path:
            return
        if skipped:
            self._log("В склейку не вошли (нельзя превратить в PDF): " + ", ".join(skipped))
        self._merging = True
        self.btn_merge.setEnabled(False)
        self.btn_run.setEnabled(False)
        self.progress.setRange(0, 0)   # «бегущая» полоса: число шагов заранее неизвестно
        self._log(f"Склеиваю {len(items)} файлов…")
        w = MergeWorker(items, Path(path), o)
        w.signals.progress.connect(self._log)
        w.signals.finished.connect(self._on_merged)
        self.pool.start(w)

    def _on_merged(self, ok: bool, info: str):
        self._merging = False
        self.btn_merge.setEnabled(True)
        self.btn_run.setEnabled(True)
        self.progress.setRange(0, 1)
        self.progress.setValue(1 if ok else 0)
        if ok:
            self._log(f"✓ Склеено: {info}")
            self.statusBar().showMessage(f"Склеено: {info}", 10000)
            reveal_in_file_manager(Path(info))
            QApplication.alert(self)
        else:
            self._log(f"✗ Склейка: {info}")
            QMessageBox.warning(self, APP_NAME, f"Склейка не удалась:\n{info}")

    # ---------------- запуск
    def start(self):
        if self._merging:
            return
        pending = [(jid, j) for jid, j in self.jobs.items() if j.result is None]
        if not pending:
            if self.jobs:   # всё уже сделано — разрешаем перезапуск
                for j in self.jobs.values():
                    j.result, j.error = None, ""
                pending = list(self.jobs.items())
            else:
                self.pick_files()
                return
        o = self.options()
        out_dir = Path(o["_out_dir"]) if o["_out_mode"] == 1 and o["_out_dir"] else None
        if o["_out_mode"] == 1 and not out_dir:
            QMessageBox.warning(self, APP_NAME, "Укажи папку для сохранения")
            return
        self._save_settings()
        self._cancel = False
        self._running = len(pending)
        self._total = len(pending)
        self.progress.setRange(0, self._total)
        self.progress.setValue(0)
        self.btn_run.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        for jid, job in pending:
            self._set_status(jid, "В очереди…")
            w = Worker(jid, job, o, out_dir, lambda: self._cancel)
            w.signals.progress.connect(self._on_progress)
            w.signals.finished.connect(self._on_finished)
            self.pool.start(w)

    def cancel(self):
        self._cancel = True
        self._log("Остановка: текущие задачи доделаются, остальные отменены")

    def _set_status(self, jid: int, text: str, color: str | None = None):
        job = self.jobs.get(jid)
        if job:
            job.status, job.status_kind = text, color or ""
        r = self._row_of(jid)
        if r < 0:
            return
        it = self.table.item(r, COL_STATUS)
        it.setText(text)
        it.setToolTip(text)
        if color:
            it.setForeground(self.colors.ok if color == "ok" else self.colors.err)

    def _on_progress(self, jid: int, msg: str):
        self._set_status(jid, msg)
        self._log(f"[{self.jobs[jid].src.name}] {msg}")

    def _on_finished(self, jid: int, ok: bool, info: str):
        job = self.jobs.get(jid)
        if ok:
            self._set_status(jid, f"✓ {Path(info).name}", "ok")
            self._log(f"✓ {job.src.name} → {info}")
        else:
            self._set_status(jid, f"✗ {info}", "err")
            self._log(f"✗ {job.src.name}: {info}")
            if job and job.log:
                self._log(job.log[-1])
        self._running -= 1
        self.progress.setValue(self._total - self._running)
        if self._running == 0:
            self.btn_run.setEnabled(True)
            self.btn_cancel.setEnabled(False)
            done = sum(1 for j in self.jobs.values() if j.result)
            self.statusBar().showMessage(f"Готово: {done} из {len(self.jobs)}", 8000)
            QApplication.alert(self)

    def _log(self, text: str):
        self.log.appendPlainText(text)

    # ---------------- внешние команды (контекстное меню / второй запуск)
    def handle_payload(self, payload: dict):
        paths = [Path(p) for p in payload.get("paths", [])]
        ids = self.add_paths(paths, payload.get("to"))
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if payload.get("auto") and ids and not self._running:
            self.start()

    # ---------------- сервис
    def toggle_shell(self, checked: bool):
        from .. import shell_integration as si
        try:
            si.register() if checked else si.unregister()
            QMessageBox.information(
                self, APP_NAME,
                "Готово. В Windows 11 пункты видны в «Показать дополнительные параметры» "
                "(или Shift + правый клик). Ещё MultiConverter появился в меню «Отправить»."
                if checked else "Пункты убраны из контекстного меню.")
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, APP_NAME, f"Не получилось: {e}")
            self.act_shell.setChecked(si.is_registered())

    def show_engines(self):
        rows = "".join(
            f"<tr><td>{'✅' if ok else '⚠️'}</td><td><b>{n}</b></td><td>{info}</td></tr>"
            for n, ok, info in engines_report())
        QMessageBox.information(self, "Движки", f"<table cellpadding=4>{rows}</table>")

    def about(self):
        QMessageBox.about(
            self, APP_NAME,
            f"<h3>{APP_NAME} {__version__}</h3>"
            "<p>Локальный конвертер файлов. Ничего не отправляет в интернет.</p>"
            "<p>Код, Markdown, Jupyter → PDF: Pygments + встроенный Chromium (Qt WebEngine)<br>"
            "Документы: Word, Excel, PowerPoint через COM или LibreOffice<br>"
            "Картинки: Pillow, pdfium</p>"
            f"<p style='margin-top:12px'><b>Made by {AUTHOR}</b></p>")
