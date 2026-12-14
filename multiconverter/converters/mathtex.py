"""Формулы LaTeX/KaTeX в Markdown и Jupyter → HTML, который встроенный Chromium рисует офлайн.

Как это работает:
  1. До Markdown находим формулы ($…$, $$…$$, \\(…\\), \\[…\\], \\begin{align}…) и прячем
     их за безобидными метками — иначе Markdown превращает `_` в курсив, съедает `\\\\` и т.п.
     Код (```…``` и `…`) не трогаем: доллары в коде — не формулы.
  2. После Markdown возвращаем формулы как <span class="math" data-tex="…">.
  3. В конец документа вставляем KaTeX (JS + CSS со шрифтами внутри файла) и маленький
     скрипт, который рисует формулы до того, как браузер начнёт печать.
"""
from __future__ import annotations

import base64
import html
import re
from functools import lru_cache

from ..core.paths import assets_dir

_FENCE = re.compile(r"^([ \t]*)(`{3,}|~{3,})[^\n]*\n.*?^\1?\2[ \t]*$", re.M | re.S)
_INLINE_CODE = re.compile(r"(`+)(?!`).+?(?<!`)\1(?!`)", re.S)

_ENVS = (r"equation|align|gather|multline|alignat|flalign|eqnarray|split|"
         r"displaymath|math|cases|matrix|pmatrix|bmatrix|vmatrix|Bmatrix|Vmatrix")
_MATH = re.compile(
    r"(?P<dd>(?<!\\)\$\$(?P<dd_t>.+?)(?<!\\)\$\$)"
    r"|(?P<br>\\\[(?P<br_t>.+?)\\\])"
    r"|(?P<env>\\begin\{(?P<env_n>" + _ENVS + r")(?P<env_s>\*?)\}.+?\\end\{(?P=env_n)(?P=env_s)\})"
    r"|(?P<pa>\\\((?P<pa_t>.+?)\\\))"
    # $…$: не «$ 5», не «5 $», не «$5 и $10»; можно перенести на одну строку, но не через пустую
    r"|(?P<d>(?<![\\$\w])\$(?![\s$])(?P<d_t>(?:\\.|[^$\\\n]|\n(?![ \t]*\n))+?)(?<![\s\\])\$(?![\d$]))",
    re.S,
)

_TOKEN = "MCMATHQ{}QHTAMCM"           # только буквы и цифры — Markdown их не тронет
_TOKEN_RE = re.compile(r"MCMATHQ(\d+)QHTAMCM")


class MathStore:
    """Формулы одного документа (общие на все ячейки, чтобы \\newcommand работал везде)."""

    def __init__(self) -> None:
        self.items: list[tuple[str, bool]] = []

    def __bool__(self) -> bool:
        return bool(self.items)

    def _add(self, tex: str, display: bool) -> str:
        self.items.append((tex, display))
        return _TOKEN.format(len(self.items) - 1)

    def _protect_text(self, text: str) -> str:
        def repl(m: re.Match) -> str:
            if m.group("dd"):
                return self._add(m.group("dd_t").strip(), True)
            if m.group("br"):
                return self._add(m.group("br_t").strip(), True)
            if m.group("env"):
                src = m.group("env")
                name = m.group("env_n")
                if name in ("displaymath", "math"):
                    src = re.sub(r"^\\begin\{\w+\*?\}|\\end\{\w+\*?\}$", "", src).strip()
                elif name == "eqnarray":          # в KaTeX нет eqnarray — ближайший аналог align
                    src = src.replace("eqnarray", "align")
                return self._add(src, True)
            if m.group("pa"):
                return self._add(m.group("pa_t").strip(), False)
            return self._add(m.group("d_t").strip(), False)

        text = _MATH.sub(repl, text)
        return text.replace("\\$", "&#36;")      # экранированный доллар — просто «$»

    def protect(self, text: str) -> str:
        """Спрятать формулы в Markdown-тексте, не трогая блоки и строки кода."""
        out, pos = [], 0
        for m in _FENCE.finditer(text):
            out.append(self._protect_inline_code(text[pos:m.start()]))
            out.append(m.group(0))
            pos = m.end()
        out.append(self._protect_inline_code(text[pos:]))
        return "".join(out)

    def _protect_inline_code(self, text: str) -> str:
        out, pos = [], 0
        for m in _INLINE_CODE.finditer(text):
            out.append(self._protect_text(text[pos:m.start()]))
            out.append(m.group(0))
            pos = m.end()
        out.append(self._protect_text(text[pos:]))
        return "".join(out)

    def restore(self, html_text: str) -> str:
        def repl(m: re.Match) -> str:
            i = int(m.group(1))
            if i >= len(self.items):
                return m.group(0)
            tex, display = self.items[i]
            cls = "math math-display" if display else "math math-inline"
            esc = html.escape(tex, quote=True)
            # Внутри — исходник: если вдруг KaTeX не отработает, будет виден TeX, а не пусто
            return f'<span class="{cls}" data-tex="{esc}">{esc}</span>'
        return _TOKEN_RE.sub(repl, html_text)

    def text_to_html(self, text: str) -> str:
        """Обычный текст с формулами (вывод text/latex в Jupyter) → HTML."""
        protected = self._protect_text(text)
        parts = _TOKEN_RE.split(protected)
        out = []
        for i, part in enumerate(parts):
            out.append(_TOKEN.format(part) if i % 2 else html.escape(part).replace("&amp;#36;", "$"))
        return self.restore("".join(out))


# ----------------------------------------------------------------- KaTeX в документ
@lru_cache(maxsize=1)
def _katex_css() -> str:
    """CSS KaTeX со шрифтами прямо внутри (data:), чтобы HTML был самодостаточным."""
    kdir = assets_dir() / "katex"
    css = (kdir / "katex.min.css").read_text(encoding="utf-8")

    def font(m: re.Match) -> str:
        name = m.group(1)
        data = base64.b64encode((kdir / "fonts" / name).read_bytes()).decode()
        return f'url(data:font/woff2;base64,{data}) format("woff2")'

    # Оставляем только woff2 (его понимают все современные браузеры)
    css = re.sub(r'url\(fonts/([\w-]+\.woff2)\) format\("woff2"\)(?:,url\([^)]*\) format\("[^"]*"\))*',
                 font, css)
    return css


@lru_cache(maxsize=1)
def _katex_js() -> str:
    kdir = assets_dir() / "katex"
    js = (kdir / "katex.min.js").read_text(encoding="utf-8")
    js += "\n" + (kdir / "mhchem.min.js").read_text(encoding="utf-8")   # \ce{H2O} для химии
    return js.replace("</script", "<\\/script")


RENDER_JS = r"""
(function () {
  var macros = {};
  var els = document.querySelectorAll('.math');
  for (var i = 0; i < els.length; i++) {
    var el = els[i];
    var display = el.classList.contains('math-display');
    var tex = el.getAttribute('data-tex');
    var opts = { displayMode: display, throwOnError: false, strict: 'ignore', trust: true,
                 macros: macros, globalGroup: true, output: 'html' };
    try {
      katex.render(tex, el, opts);
      // MathJax (Jupyter) молча переопределяет команды через \newcommand, KaTeX — ругается
      if (el.querySelector('.katex-error') && /\\newcommand/.test(tex)) {
        katex.render(tex.replace(/\\newcommand/g, '\\renewcommand'), el, opts);
      }
    } catch (e) { el.classList.add('math-error'); }
  }
  // Слишком широкие формулы уменьшаем до ширины страницы, а не обрезаем
  var ds = document.querySelectorAll('.math-display');
  for (var j = 0; j < ds.length; j++) {
    var d = ds[j];
    if (!d.clientWidth) continue;   // ширина неизвестна (нет окна) — не трогаем, иначе формула исчезнет
    for (var k = 0; k < 3 && d.scrollWidth > d.clientWidth + 1; k++) {
      var cur = parseFloat(getComputedStyle(d).fontSize);
      d.style.fontSize = (cur * d.clientWidth / d.scrollWidth * 0.98) + 'px';
    }
  }
  document.documentElement.setAttribute('data-math', 'done');
})();
"""

MATH_CSS = """
.math-display { display: block; margin: 0.6em 0; text-align: center; overflow: hidden;
                break-inside: avoid; }
.math-display .katex-display { margin: 0; }
.katex { font-size: 1.12em; }
.math-error, .katex-error { color: #cf222e; font-family: monospace; font-size: 0.9em; }
"""


def math_head(store: MathStore) -> str:
    """<style> для формул — только если они есть в документе."""
    return f"<style>{_katex_css()}{MATH_CSS}</style>" if store else ""


def math_tail(store: MathStore) -> str:
    return f"<script>{_katex_js()}</script><script>{RENDER_JS}</script>" if store else ""
