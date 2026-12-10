"""The main window opens and accepts files (offscreen, no display needed)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    try:
        return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    except Exception as e:  # noqa: BLE001 — missing system Qt libraries on a minimal Linux
        pytest.skip(f"Qt cannot start here: {e}")


def test_main_window(app, tmp_path: Path):
    from multiconverter import AUTHOR
    from multiconverter.gui.main_window import MainWindow
    (tmp_path / "a.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("# B\n", encoding="utf-8")
    w = MainWindow()
    w.show()
    ids = w.add_paths([tmp_path / "a.py", tmp_path / "b.md"])
    assert len(ids) == 2 and w.table.rowCount() == 2
    labels = [lbl.text() for lbl in w.statusBar().findChildren(QtWidgets.QLabel)]
    assert f"Made by {AUTHOR}" in labels
    w.close()
