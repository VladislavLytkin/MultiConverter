"""Граф форматов и поиск цепочки конвертеров.

Каждый конвертер объявляет, из каких форматов в какие он умеет (рёбра графа)
и сколько «стоит» один шаг. Чтобы превратить A в B, ищем самый дешёвый путь
алгоритмом Дейкстры: например md → html → pdf или pdf → docx → html.
"""
from __future__ import annotations

import heapq
import itertools
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .formats import out_ext

Progress = Callable[[str], None]
MAX_COST = 5   # например, xlsx → html → doc (Excel + Word) уже не предлагаем


class ConversionError(Exception):
    """Понятная пользователю ошибка конвертации."""


class Converter:
    """Базовый класс конвертера. Наследники переопределяют атрибуты и convert()."""

    name: str = "converter"
    inputs: frozenset[str] = frozenset()
    outputs: frozenset[str] = frozenset()
    cost: int = 1          # Office-приложения медленные → у них cost выше
    requires: str = ""     # Что нужно установить, если конвертер недоступен
    terminal: bool = False # результат нельзя передавать дальше по цепочке (например, папка)

    def available(self) -> bool:
        return True

    def can(self, src: str, dst: str) -> bool:
        return src in self.inputs and dst in self.outputs and src != dst

    def edges(self) -> Iterable[tuple[str, str]]:
        for s in self.inputs:
            for d in self.outputs:
                if self.can(s, d):
                    yield s, d

    def convert(self, src: Path, dst: Path, src_fmt: str, dst_fmt: str,
                options: dict, progress: Progress) -> Path:
        """Сконвертировать src в dst. Возвращает фактический путь результата."""
        raise NotImplementedError


@dataclass(order=True)
class _Node:
    cost: int
    seq: int
    fmt: str = field(compare=False)
    path: list = field(compare=False)


class Registry:
    def __init__(self) -> None:
        self._converters: list[Converter] = []

    def register(self, conv: Converter) -> None:
        self._converters.append(conv)

    @property
    def converters(self) -> list[Converter]:
        return list(self._converters)

    def active(self) -> list[Converter]:
        return [c for c in self._converters if c.available()]

    def _adjacency(self) -> dict[str, list[tuple[str, Converter]]]:
        adj: dict[str, list[tuple[str, Converter]]] = {}
        for conv in self.active():
            for s, d in conv.edges():
                adj.setdefault(s, []).append((d, conv))
        return adj

    def _search(self, src: str) -> dict[str, list[tuple[Converter, str, str]]]:
        """Дейкстра от src: самый дешёвый путь до каждого достижимого формата."""
        adj = self._adjacency()
        counter = itertools.count()
        best: dict[str, int] = {src: 0}
        paths: dict[str, list] = {src: []}
        heap = [_Node(0, next(counter), src, [])]
        while heap:
            node = heapq.heappop(heap)
            if node.cost > best.get(node.fmt, 1 << 30):
                continue
            if node.path and node.path[-1][0].terminal:
                continue
            for nxt, conv in adj.get(node.fmt, []):
                c = node.cost + conv.cost
                if len(node.path) >= 4 or c > MAX_COST:   # не строим странные длинные цепочки
                    continue
                if c < best.get(nxt, 1 << 30):
                    best[nxt] = c
                    paths[nxt] = node.path + [(conv, node.fmt, nxt)]
                    heapq.heappush(heap, _Node(c, next(counter), nxt, paths[nxt]))
        paths.pop(src, None)
        return paths

    def targets(self, src: str) -> list[str]:
        """Все форматы, в которые можно превратить src."""
        return sorted(self._search(src).keys())

    def plan(self, src: str, dst: str) -> list[tuple[Converter, str, str]]:
        path = self._search(src).get(dst)
        if not path:
            raise ConversionError(f"Не знаю, как преобразовать {src} → {dst}")
        return path

    def run(self, src: Path, src_fmt: str, dst_fmt: str, out: Path,
            options: dict, progress: Progress) -> Path:
        """Выполнить цепочку, складывая промежуточные файлы во временную папку."""
        steps = self.plan(src_fmt, dst_fmt)
        if len(steps) > 1:
            progress("Цепочка: " + " → ".join([src_fmt] + [s[2] for s in steps]))
        tmp = Path(tempfile.mkdtemp(prefix="mconv_"))
        try:
            current = src
            for i, (conv, s, d) in enumerate(steps):
                last = i == len(steps) - 1
                target = out if last else tmp / f"step{i}.{out_ext(d)}"
                progress(f"{conv.name}: {s} → {d}")
                current = conv.convert(current, target, s, d, options, progress)
            return current
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


registry = Registry()
