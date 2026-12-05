"""Задача конвертации и выбор пути для результата."""
from __future__ import annotations

import itertools
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from .formats import FOLDER, out_ext, out_suffix
from .registry import ConversionError, Progress, registry


def unique_path(path: Path) -> Path:
    """Не перезаписывать существующие файлы: report.pdf → report (1).pdf."""
    if not path.exists():
        return path
    for i in itertools.count(1):
        cand = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not cand.exists():
            return cand
    raise RuntimeError("unreachable")


def output_path(src: Path, dst_fmt: str, out_dir: Path | None, overwrite: bool = False) -> Path:
    base = src.name if src.is_dir() else src.stem
    folder = out_dir or src.parent
    ext = out_ext(dst_fmt)
    path = folder / f"{base}{out_suffix(dst_fmt)}.{ext}"
    if path.resolve() == src.resolve():
        path = folder / f"{base}_converted.{ext}"
    return path if overwrite else unique_path(path)


@dataclass
class Job:
    src: Path
    src_fmt: str
    dst_fmt: str = ""
    status: str = "В очереди"
    status_kind: str = ""     # "", "ok" или "err" — цвет строки в таблице
    result: Path | None = None
    error: str = ""
    log: list[str] = field(default_factory=list)

    @property
    def is_folder(self) -> bool:
        return self.src_fmt == FOLDER

    def run(self, options: dict, out_dir: Path | None, progress: Progress) -> Path:
        out = output_path(self.src, self.dst_fmt, out_dir, options.get("overwrite", False))
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.result = registry.run(self.src, self.src_fmt, self.dst_fmt, out, options, progress)
            return self.result
        except ConversionError as e:
            self.error = str(e)
            raise
        except Exception as e:  # noqa: BLE001 — показываем пользователю всё
            self.error = f"{type(e).__name__}: {e}"
            self.log.append(traceback.format_exc())
            raise
