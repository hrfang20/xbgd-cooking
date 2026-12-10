"""Resource path resolution for source runs and PyInstaller bundles."""

from __future__ import annotations

import os
from pathlib import Path
import sys

APP_NAME = "星布谷地食材图鉴"
APP_SLUG = "starbound-codex"
APP_VERSION = "1.0.0"


def bundle_root() -> Path:
    """Return the directory that contains bundled assets and data.

    PyInstaller one-file stores resources under ``sys._MEIPASS``.  A one-dir
    build keeps them next to the executable, while a source checkout keeps them
    at the repository root.
    """

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parents[1]


def asset_path(relative: str | None) -> Path | None:
    if not relative:
        return None
    path = Path(relative)
    if path.is_absolute():
        return path
    return bundle_root() / "assets" / path


def data_path(filename: str = "materials.json") -> Path:
    return bundle_root() / "data" / filename


def app_icon_path() -> Path:
    return bundle_root() / "assets" / "app_icon.svg"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def resource_summary() -> dict[str, str]:
    root = bundle_root()
    return {
        "bundle_root": str(root),
        "assets": str(root / "assets"),
        "data": str(root / "data"),
        "frozen": str(is_frozen()),
        "cwd": os.getcwd(),
    }
