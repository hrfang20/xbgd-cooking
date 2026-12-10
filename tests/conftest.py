"""Shared pytest configuration for the desktop app test-suite."""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import sys

# Must be set before any PySide6 module is imported by a test.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for path in (str(SRC), str(ROOT / "scripts")):
    if path not in sys.path:
        sys.path.insert(0, path)

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_inventory(request, monkeypatch):
    """Keep every test's saved counts out of the real user profile."""

    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", request.node.name)[:80]
    folder = ROOT / "build" / "test-inventory" / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "inventory.json"
    monkeypatch.setenv("STARBOUND_CODEX_INVENTORY", str(path))
    yield path
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app
    app.processEvents()
