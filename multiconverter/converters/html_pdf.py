"""HTML → PDF через браузер на движке Chromium: Edge в Windows (он там уже есть),
Google Chrome / Edge / Chromium / Brave на macOS и Linux.

Основной способ — управлять Edge через DevTools-протокол (как Playwright/Puppeteer):
  1) запускаем Edge в фоне с отдельным временным профилем;
  2) открываем страницу и ждём, пока она загрузится вместе со шрифтами и картинками;
  3) вызываем Page.printToPDF и забираем PDF потоком прямо из браузера.
Так мы точно знаем, когда PDF готов, и получаем настоящую причину ошибки.

Запасной способ — старый `msedge --print-to-pdf`; он используется, только если
DevTools не завёлся, и умеет подождать файл, который Edge дописывает уже после выхода.
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from ..core.engines import browser_scratch_dir, checked_executable, find_browser
from ..core.registry import ConversionError, Converter

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

COMMON_FLAGS = [
    "--headless=new",
    "--disable-gpu",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-sync",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-features=msEdgeSidebarV2,EdgeCollections,msEdgeStartupBoost,"
    "msImplicitSignin,msEdgeShopping",
    "--mute-audio",
]
if sys.platform == "darwin":
    # macOS: не обращаться к «Связке ключей», иначе фоновый Chrome может спросить её пароль
    COMMON_FLAGS += ["--use-mock-keychain", "--password-store=basic"]

if sys.platform == "win32":
    NO_BROWSER = "Не найден Microsoft Edge или Google Chrome"
elif sys.platform == "darwin":
    NO_BROWSER = ("Не найден Google Chrome (подойдут также Edge, Chromium, Brave). "
                  "Safari и Firefox не годятся — поставь Chrome: google.com/chrome")
else:
    NO_BROWSER = "Не найден Google Chrome, Chromium или Microsoft Edge"

LOAD_TIMEOUT = 120      # сколько ждать загрузки страницы (потом печатаем что есть)
PRINT_TIMEOUT = 900     # сколько ждать сам PDF (огромные проекты/ноутбуки)


def _kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=CREATE_NO_WINDOW)
    else:
        proc.kill()
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        pass


# --------------------------------------------------------------------- DevTools
class _CDP:
    """Минимальный клиент DevTools-протокола поверх одного websocket."""

    def __init__(self, ws_url: str):
        import websocket   # пакет websocket-client
        # suppress_origin: иначе Chromium 111+ отклоняет подключение (нужен --remote-allow-origins)
        self.ws = websocket.create_connection(ws_url, timeout=30, suppress_origin=True,
                                              http_no_proxy=["127.0.0.1", "localhost"])
        self._id = 0
        self.events: list[dict] = []

    def call(self, method: str, params: dict | None = None, session: str | None = None,
             timeout: float = 60) -> dict:
        self._id += 1
        msg_id = self._id
        msg = {"id": msg_id, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError(f"{method}: нет ответа за {timeout:.0f} с")
            self.ws.settimeout(min(left, 30))
            try:
                data = json.loads(self.ws.recv())
            except Exception as e:  # noqa: BLE001 — таймаут чтения: крутимся до дедлайна
                if type(e).__name__ == "WebSocketTimeoutException":
                    continue
                raise
            if data.get("id") == msg_id:
                if "error" in data:
                    raise RuntimeError(f"{method}: {data['error'].get('message')}")
                return data.get("result", {})
            if "method" in data:
                self.events.append(data)

    def wait_event(self, name: str, session: str | None, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while True:
            for i, ev in enumerate(self.events):
                if ev.get("method") == name and (session is None or ev.get("sessionId") == session):
                    del self.events[: i + 1]
                    return True
            left = deadline - time.monotonic()
            if left <= 0:
                return False
            self.ws.settimeout(min(left, 5))
            try:
                data = json.loads(self.ws.recv())
            except Exception as e:  # noqa: BLE001
                if type(e).__name__ == "WebSocketTimeoutException":
                    continue
                raise
            if "method" in data:
                self.events.append(data)

    def close(self):
        try:
            self.ws.close()
        except Exception:  # noqa: BLE001
            pass


def _wait_port(profile: Path, proc: subprocess.Popen, timeout: float = 40) -> int:
    """Edge пишет выбранный порт в <профиль>/DevToolsActivePort."""
    f = profile / "DevToolsActivePort"
    deadline = time.monotonic() + timeout
    exited_at = None
    while time.monotonic() < deadline:
        # Процесс-«запускатель» Edge может выйти сразу, передав работу дочернему:
        # даём тому ещё 15 с, но не ждём впустую все 40 с, если браузер просто упал.
        if exited_at is None and proc.poll() is not None:
            exited_at = time.monotonic()
        if exited_at is not None and time.monotonic() - exited_at > 15:
            break
        if f.exists():
            try:
                port = int(f.read_text().splitlines()[0])
                if port:
                    return port
            except (ValueError, IndexError, OSError):
                pass
        time.sleep(0.1)
    state = "завершился" if proc.poll() is not None else "не ответил"
    raise RuntimeError(f"браузер {state} при запуске (нет DevToolsActivePort)")


def _browser_visible_copy(browser: str, src: Path, work: Path) -> Path:
    """Snap-Chromium не видит /tmp — кладём HTML в папку, доступную браузеру."""
    if browser_scratch_dir(browser) == Path(tempfile.gettempdir()):
        return src
    copy = work / ("page" + src.suffix)
    shutil.copyfile(src, copy)
    return copy


def _print_via_devtools(browser: str, src: Path, dst: Path, progress) -> Path:
    browser = checked_executable(browser, "браузер")
    profile = Path(tempfile.mkdtemp(prefix="mconv_edge_", dir=browser_scratch_dir(browser)))
    src = _browser_visible_copy(browser, src, profile)
    log = tempfile.TemporaryFile()
    proc = subprocess.Popen(
        [browser, *COMMON_FLAGS, "--remote-debugging-port=0",
         f"--user-data-dir={profile}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=log, stdin=subprocess.DEVNULL,
        shell=False, creationflags=CREATE_NO_WINDOW)
    cdp = None
    try:
        port = _wait_port(profile, proc)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # мимо системного прокси
        info = json.loads(opener.open(f"http://127.0.0.1:{port}/json/version", timeout=10).read())
        cdp = _CDP(info["webSocketDebuggerUrl"])

        target = cdp.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        session = cdp.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        cdp.call("Page.enable", session=session)
        cdp.call("Page.navigate", {"url": src.resolve().as_uri()}, session=session, timeout=60)
        if not cdp.wait_event("Page.loadEventFired", session, LOAD_TIMEOUT):
            progress(f"Страница грузится дольше {LOAD_TIMEOUT} с — печатаю, что успело загрузиться")
        # Дождаться веб-шрифтов и декодирования картинок
        try:
            cdp.call("Runtime.evaluate", {
                "expression": "Promise.all([document.fonts.ready, ...Array.from(document.images)"
                              ".map(i => i.decode().catch(() => null))]).then(() => true)",
                "awaitPromise": True, "returnByValue": True}, session=session, timeout=60)
        except (TimeoutError, RuntimeError):
            pass

        params = {
            "printBackground": True,
            "preferCSSPageSize": True,
            "displayHeaderFooter": False,
            "generateDocumentOutline": True,   # закладки PDF из заголовков
            "generateTaggedPDF": True,
            "transferMode": "ReturnAsStream",
        }
        try:
            res = cdp.call("Page.printToPDF", params, session=session, timeout=PRINT_TIMEOUT)
        except RuntimeError:
            # Старый Edge не знает новых параметров — печатаем без закладок
            for k in ("generateDocumentOutline", "generateTaggedPDF"):
                params.pop(k, None)
            res = cdp.call("Page.printToPDF", params, session=session, timeout=PRINT_TIMEOUT)

        part = dst.with_name(dst.name + ".part")
        with part.open("wb") as out:
            if res.get("stream"):
                handle = res["stream"]
                while True:
                    chunk = cdp.call("IO.read", {"handle": handle, "size": 4 << 20},
                                     session=session, timeout=120)
                    data = chunk.get("data", "")
                    out.write(base64.b64decode(data) if chunk.get("base64Encoded") else data.encode("latin-1"))
                    if chunk.get("eof"):
                        break
                cdp.call("IO.close", {"handle": handle}, session=session)
            else:
                out.write(base64.b64decode(res["data"]))
        if part.stat().st_size == 0:
            part.unlink()
            raise RuntimeError("браузер вернул пустой PDF")
        part.replace(dst)
        try:
            cdp.call("Browser.close", timeout=10)
        except Exception:  # noqa: BLE001
            pass
        return dst
    finally:
        if cdp:
            cdp.close()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            pass
        _kill_tree(proc)
        log.close()
        shutil.rmtree(profile, ignore_errors=True)


# --------------------------------------------------------------------- запасной способ
def _print_via_cli(browser: str, src: Path, dst: Path, timeout: int = 900) -> Path:
    browser = checked_executable(browser, "браузер")
    profile = Path(tempfile.mkdtemp(prefix="mconv_edge_", dir=browser_scratch_dir(browser)))
    src = _browser_visible_copy(browser, src, profile)
    out = profile / "out.pdf"       # пишем туда, куда браузеру точно можно, потом переносим
    final_dst, dst = dst, out
    cmd = [browser, *COMMON_FLAGS, f"--user-data-dir={profile / 'p'}",
           "--no-pdf-header-footer", "--print-to-pdf-no-header",
           "--generate-pdf-document-outline", "--run-all-compositor-stages-before-draw",
           "--virtual-time-budget=10000", f"--print-to-pdf={dst}", src.resolve().as_uri()]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout,
                              shell=False, creationflags=CREATE_NO_WINDOW)
        # Edge в Windows иногда передаёт работу дочернему процессу и выходит раньше,
        # чем допишет PDF: ждём, пока файл появится и перестанет расти.
        deadline = time.monotonic() + 60
        last = -1
        while time.monotonic() < deadline:
            size = dst.stat().st_size if dst.exists() else -1
            if size > 0 and size == last:
                shutil.move(str(dst), str(final_dst))
                return final_dst
            last = size
            time.sleep(1)
        err = proc.stderr.decode("utf-8", "replace").strip()[-600:]
        raise RuntimeError(f"Браузер завершился (код {proc.returncode}), но PDF не появился. {err}")
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"Браузер не уложился в {timeout} с") from e
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def html_to_pdf(src: Path, dst: Path, progress=lambda m: None) -> Path:
    browser = find_browser()
    if not browser:
        raise ConversionError(NO_BROWSER)
    try:
        browser = checked_executable(browser, "браузер")
    except ValueError as e:
        raise ConversionError(str(e)) from e
    dst = dst.resolve()
    if dst.exists():
        dst.unlink()
    try:
        return _print_via_devtools(browser, src, dst, progress)
    except Exception as e:  # noqa: BLE001
        first = f"{type(e).__name__}: {e}" if not isinstance(e, RuntimeError) else str(e)
    progress(f"Основной способ не сработал ({first}) — пробую запасной")
    try:
        return _print_via_cli(browser, src, dst)
    except Exception as e:  # noqa: BLE001
        raise ConversionError(f"Не удалось сделать PDF. DevTools: {first}. Запасной способ: {e}") from e


class HtmlToPdf(Converter):
    name = "Edge → PDF" if sys.platform == "win32" else "Браузер → PDF"
    inputs = frozenset({"html", "svg"})
    outputs = frozenset({"pdf"})
    requires = "Microsoft Edge или Google Chrome" if sys.platform == "win32" else "Google Chrome (или Edge, Chromium, Brave)"

    def available(self) -> bool:
        return find_browser() is not None

    def convert(self, src, dst, src_fmt, dst_fmt, options, progress):
        progress("Рендер PDF в Edge…" if sys.platform == "win32" else "Рендер PDF в браузере…")
        return html_to_pdf(src, dst, progress)
