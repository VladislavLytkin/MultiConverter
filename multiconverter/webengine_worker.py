"""Отдельный процесс, который печатает HTML/SVG в PDF встроенным Chromium (Qt WebEngine).

Зачем отдельный процесс:
  * Qt WebEngine работает только в главном потоке своего приложения, а конвертации идут
    параллельно в фоновых потоках (и ещё есть режим командной строки без окна);
  * окно программы не тянет за собой ~150 МБ Chromium, пока PDF не нужен;
  * если страница «повесит» движок, мы просто завершим этот процесс.

Запуск (это делает converters/html_pdf.py):
  MultiConverter --render-pdf <задание.json>                         — собранная программа
  python -m multiconverter.webengine_worker <задание.json>           — из исходников

Задание: {"src", "dst", "status", "paper", "landscape", "margins_mm",
          "load_timeout", "print_timeout", "platform"}.
Ответ пишется в файл "status" (а не в stdout: у оконной сборки для Windows его нет):
  {"ok": true} или {"ok": false, "error": "…"}, плюс "notes" — замечания для журнала.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Ждём, пока догрузятся шрифты и картинки, и только потом печатаем.
READY_JS = r"""
(function () {
  if (window.__mcReady !== undefined) return;
  window.__mcReady = false;
  var waits = [];
  try { if (document.fonts && document.fonts.ready) waits.push(document.fonts.ready); } catch (e) {}
  var imgs = document.images || [];
  for (var i = 0; i < imgs.length; i++) {
    var img = imgs[i];
    if (img.loading === 'lazy') img.loading = 'eager';   // при печати ленивые картинки не ждём
    if (img.decode) waits.push(img.decode().catch(function () { return null; }));
  }
  Promise.all(waits).then(function () { window.__mcReady = true; },
                          function () { window.__mcReady = true; });
})();
"""

# Заголовки по порядку — из них потом делаем закладки PDF (Qt сам их не создаёт)
HEADINGS_JS = r"""
(function () {
  function visible(el) {
    if (!el) return true;
    if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(el.tagName)) return false;
    var st = getComputedStyle(el);
    return st.display !== 'none' && st.visibility !== 'hidden';
  }
  // Начало текста сразу после заголовка: по нему заголовок в PDF отличается от такой же
  // строки в оглавлении
  function after(h) {
    var n = h;
    while (n.lastChild) n = n.lastChild;
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    w.currentNode = n;
    var out = '', node;
    while (out.length < 24 && (node = w.nextNode())) {
      if (!visible(node.parentElement)) continue;
      out += node.nodeValue.replace(/\s+/g, '');
    }
    return out.slice(0, 24);
  }
  var out = [];
  var hs = document.querySelectorAll('h1, h2, h3, h4, h5, h6');
  for (var i = 0; i < hs.length && out.length < 5000; i++) {
    var h = hs[i];
    if (!visible(h)) continue;
    var t = (h.innerText || h.textContent || '').replace(/\s+/g, ' ').trim();
    if (t) out.push([parseInt(h.tagName.charAt(1), 10), t.slice(0, 200), after(h)]);
  }
  return JSON.stringify(out);
})();
"""

CHROMIUM_FLAGS = [
    "--disable-gpu",
    "--disable-gpu-compositing",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--no-first-run",
    "--mute-audio",
    "--log-level=3",
]

PAPER = {"A3": "A3", "A4": "A4", "A5": "A5", "B4": "B4", "B5": "B5",
         "LETTER": "Letter", "LEGAL": "Legal", "TABLOID": "Tabloid"}


def _prepare_env(platform: str) -> None:
    """Настроить Qt и Chromium до того, как они загрузятся."""
    if platform:
        os.environ["QT_QPA_PLATFORM"] = platform
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "").split()
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join(flags + [f for f in CHROMIUM_FLAGS if f not in flags])
    # Под root (Docker, CI) песочница Chromium не запускается
    if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
        os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
    if sys.platform == "darwin":
        # Фоновый процесс без значка в Dock (если всё-таки поднимется Cocoa)
        os.environ["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"
    os.environ.setdefault("QT_LOGGING_RULES", "*.debug=false;qt.webenginecontext.info=false;"
                                              "qt.qpa.*=false;js.*=false")


def _write_status(path: str, data: dict) -> None:
    tmp = Path(path + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def render(cfg: dict) -> dict:
    """Напечатать cfg['src'] в cfg['dst']. Возвращает словарь-ответ (см. описание модуля)."""
    _prepare_env(cfg.get("platform", "offscreen"))

    from PySide6.QtCore import QCoreApplication, QMarginsF, Qt, QTimer, QUrl
    from PySide6.QtGui import QPageLayout, QPageSize
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication

    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication([sys.argv[0] if sys.argv else "MultiConverter"])
    app.setApplicationName("MultiConverter-render")

    src = Path(cfg["src"]).resolve()
    dst = Path(cfg["dst"])
    load_timeout = int(cfg.get("load_timeout", 120)) * 1000
    print_timeout = int(cfg.get("print_timeout", 900)) * 1000
    result: dict = {"ok": False, "error": "", "notes": [], "headings": []}

    # Лист «по умолчанию». Если в HTML есть @page { size; margin }, Chromium возьмёт его.
    name = str(cfg.get("paper", "A4")).upper()
    size_id = getattr(QPageSize.PageSizeId, PAPER.get(name, "A4"), QPageSize.PageSizeId.A4)
    orient = (QPageLayout.Orientation.Landscape if cfg.get("landscape")
              else QPageLayout.Orientation.Portrait)
    top, right, bottom, left = (float(x) for x in cfg.get("margins_mm", (12, 11, 14, 11)))
    layout = QPageLayout(QPageSize(size_id), orient, QMarginsF(left, top, right, bottom),
                         QPageLayout.Unit.Millimeter)
    # Ширина «экрана» = ширина печатной области в CSS-пикселях (96 на дюйм). Без окна у
    # страницы ширина 0, и скрипты, которые подгоняют формулы по ширине, их «схлопывают».
    printable = layout.paintRect(QPageLayout.Unit.Millimeter)
    view_w = max(320, round(printable.width() / 25.4 * 96))
    view_h = max(320, round(printable.height() / 25.4 * 96))

    profile = QWebEngineProfile(app)          # без имени — «инкогнито»: ничего не пишет на диск
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
    profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    s = profile.settings()
    A = QWebEngineSettings.WebAttribute
    s.setAttribute(A.JavascriptEnabled, True)            # KaTeX рисует формулы скриптом
    s.setAttribute(A.LocalContentCanAccessFileUrls, True)
    s.setAttribute(A.LocalContentCanAccessRemoteUrls, True)  # картинки-бейджи в README и т.п.
    s.setAttribute(A.AutoLoadImages, True)
    s.setAttribute(A.PrintElementBackgrounds, True)
    s.setAttribute(A.PluginsEnabled, False)
    s.setAttribute(A.PdfViewerEnabled, False)
    s.setAttribute(A.ErrorPageEnabled, False)
    s.setAttribute(A.JavascriptCanOpenWindows, False)
    s.setAttribute(A.ShowScrollBars, False)

    class Page(QWebEnginePage):
        """Страница, которая никуда не уходит с исходного файла и молчит в консоль."""

        def __init__(self, prof):
            super().__init__(prof)
            self.started = False

        def acceptNavigationRequest(self, url, nav_type, is_main_frame):  # noqa: N802
            if not is_main_frame:
                return True
            if not self.started:
                self.started = True
                return True
            return False      # ссылки, meta refresh, location = … — игнорируем

        def javaScriptConsoleMessage(self, *args):  # noqa: N802
            pass

    page = Page(profile)
    view = QWebEngineView()
    view.setPage(page)
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)   # окно не появляется
    view.resize(view_w, view_h)
    view.show()
    state = {"loaded": False, "printing": False, "polls": 0}
    part = dst.with_name(dst.name + ".part")

    def finish(ok: bool, error: str = "") -> None:
        if result.get("_done"):
            return
        result["_done"] = True
        result["ok"] = ok
        result["error"] = error
        load_timer.stop()
        watchdog.stop()
        # Сначала окно и страница, потом профиль — иначе Qt предупреждает о «висящей» странице
        view.deleteLater()
        page.deleteLater()
        profile.deleteLater()
        QTimer.singleShot(0, app.quit)

    def on_printed(path: str, ok: bool) -> None:
        if not ok or not part.exists() or part.stat().st_size == 0:
            part.unlink(missing_ok=True)
            finish(False, "встроенный Chromium не смог сохранить PDF")
            return
        part.replace(dst)
        finish(True)

    def do_print() -> None:
        if state["printing"]:
            return
        state["printing"] = True
        load_timer.stop()
        part.unlink(missing_ok=True)

        def got_headings(raw) -> None:
            try:
                result["headings"] = json.loads(raw) if raw else []
            except (TypeError, ValueError):
                result["headings"] = []
            page.printToPdf(str(part), layout)

        page.runJavaScript(HEADINGS_JS, 0, got_headings)

    def poll_ready() -> None:
        state["polls"] += 1
        if state["polls"] > 600:              # ~60 с: печатаем без ожидания шрифтов
            result["notes"].append("шрифты/картинки грузились дольше минуты")
            do_print()
            return
        page.runJavaScript("window.__mcReady === true", 0,
                           lambda ready: do_print() if ready else QTimer.singleShot(100, poll_ready))

    def on_loaded(ok: bool) -> None:
        if state["loaded"]:
            return
        state["loaded"] = True
        if not ok:
            result["notes"].append("страница загрузилась с ошибками — печатаю, что есть")
        page.runJavaScript(READY_JS, 0, lambda _r: poll_ready())

    def on_load_timeout() -> None:
        result["notes"].append(f"страница грузится дольше {load_timeout // 1000} с — "
                               "печатаю, что успело загрузиться")
        state["loaded"] = True
        do_print()

    def on_crash(status, code) -> None:
        finish(False, f"процесс отрисовки Chromium завершился аварийно (код {code})")

    def on_watchdog() -> None:
        finish(False, f"PDF не готов за {print_timeout // 1000} с")

    page.loadFinished.connect(on_loaded)
    page.pdfPrintingFinished.connect(on_printed)
    page.renderProcessTerminated.connect(on_crash)

    load_timer = QTimer(singleShot=True)
    load_timer.timeout.connect(on_load_timeout)
    load_timer.start(load_timeout)
    watchdog = QTimer(singleShot=True)
    watchdog.timeout.connect(on_watchdog)
    watchdog.start(load_timeout + print_timeout)

    page.load(QUrl.fromLocalFile(str(src)))
    app.exec()
    result.pop("_done", None)
    if not result["ok"]:
        part.unlink(missing_ok=True)
    return result


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # В оконной сборке Windows stdout/stderr нет — Qt и Python не должны падать при печати
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if not argv:
        print("usage: webengine_worker <задание.json>", file=sys.stderr)
        return 2
    cfg = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    try:
        res = render(cfg)
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "error": f"{type(e).__name__}: {e}", "notes": []}
    _write_status(cfg["status"], res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
