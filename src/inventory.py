"""Persistent per-variant quantity storage.

The user types how many of a material variant they own in the detail bar.  Those
numbers must survive closing the window (also without pressing ``×``) and must be
shared between the source checkout and the packaged ``.exe``.

Storage location (never the install directory, never ``sys._MEIPASS``):

* ``STARBOUND_CODEX_INVENTORY`` environment variable, when set (used by tests),
* otherwise ``%LOCALAPPDATA%\\StarboundCodex\\inventory.json``,
* otherwise the Qt application data directory.

The on-disk shape is::

    {"schema_version": 1,
     "updated_at": "2026-12-10T07:00:00Z",
     "counts": {"crop:p458": {"crop:p458::小番茄": 12}}}

Writes are atomic (temp file + ``os.replace``) and a corrupt file is quarantined
instead of crashing the app.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

MAX_COUNT = 999_999
MIN_COUNT = 0
SCHEMA_VERSION = 1
INVENTORY_ENV = "STARBOUND_CODEX_INVENTORY"
APP_DIR_NAME = "StarboundCodex"
FILE_NAME = "inventory.json"


def default_inventory_path() -> Path:
    """Return the active inventory file path (honouring the test override)."""
    override = os.environ.get(INVENTORY_ENV, "").strip()
    if override:
        return Path(override).expanduser()

    local = os.environ.get("LOCALAPPDATA", "").strip()
    if local:
        return Path(local) / APP_DIR_NAME / FILE_NAME

    try:  # pragma: no cover - only on non-Windows hosts
        from PySide6.QtCore import QStandardPaths

        base = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        )
        if base:
            return Path(base) / FILE_NAME
    except Exception:
        pass
    return Path.home() / ".starbound-codex" / FILE_NAME


def clamp(value: object) -> int:
    """Coerce arbitrary input to an integer inside ``0..999999``."""
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return MIN_COUNT
    return max(MIN_COUNT, min(MAX_COUNT, number))


class Inventory:
    """Mutable quantity map with explicit, atomic persistence."""

    def __init__(self, path: str | Path | None = None, *, autoload: bool = True) -> None:
        self._path = Path(path) if path is not None else default_inventory_path()
        self._counts: dict[str, dict[str, int]] = {}
        self._mastered: set[str] = set()
        self._dirty = False
        self.last_error: str | None = None
        self.last_quarantine: Path | None = None
        if autoload:
            self.load()

    # -- properties ------------------------------------------------------
    @property
    def path(self) -> Path:
        return self._path

    @property
    def dirty(self) -> bool:
        return self._dirty

    @property
    def counts(self) -> dict[str, dict[str, int]]:
        return self._counts

    def exists(self) -> bool:
        return self._path.is_file()

    # -- read ------------------------------------------------------------
    def count(self, material_id: str, variant_id: str = "") -> int:
        return self._counts.get(str(material_id), {}).get(str(variant_id), 0)

    def variant_counts(self, material_id: str) -> dict[str, int]:
        return dict(self._counts.get(str(material_id), {}))

    def material_total(self, material_id: str) -> int:
        return sum(self._counts.get(str(material_id), {}).values())

    def total_items(self) -> int:
        return sum(sum(variants.values()) for variants in self._counts.values())

    def annotated_materials(self) -> int:
        return sum(1 for variants in self._counts.values() if any(variants.values()))

    def is_empty(self) -> bool:
        return not any(any(v.values()) for v in self._counts.values())

    def is_mastered(self, recipe_id: str) -> bool:
        return recipe_id in self._mastered

    def set_mastered(self, recipe_id: str, mastered: bool) -> bool:
        if mastered:
            self._mastered.add(recipe_id)
        else:
            self._mastered.discard(recipe_id)
        self._dirty = True
        return self.save()

    # -- write -----------------------------------------------------------
    def set_count(
        self,
        material_id: str,
        variant_id: str,
        value: object,
        *,
        save: bool = True,
    ) -> int:
        material_key = str(material_id)
        variant_key = str(variant_id)
        number = clamp(value)
        bucket = self._counts.setdefault(material_key, {})
        previous = bucket.get(variant_key, 0)
        if number == previous:
            return number
        if number == 0:
            bucket.pop(variant_key, None)
            if not bucket:
                self._counts.pop(material_key, None)
        else:
            bucket[variant_key] = number
        self._dirty = True
        if save:
            self.save()
        return number

    def set_variant_map(
        self, material_id: str, values: dict[str, int], *, save: bool = True
    ) -> None:
        material_key = str(material_id)
        bucket: dict[str, int] = {}
        for variant_key, value in values.items():
            number = clamp(value)
            if number:
                bucket[str(variant_key)] = number
        if bucket:
            self._counts[material_key] = bucket
        else:
            self._counts.pop(material_key, None)
        self._dirty = True
        if save:
            self.save()

    def clear(self, *, save: bool = True) -> None:
        if not self._counts:
            return
        self._counts.clear()
        self._dirty = True
        if save:
            self.save()

    def load(self) -> None:
        """Load the JSON file; tolerate absence and corruption."""
        self._counts = {}
        self._mastered = set()
        self._dirty = False
        self.last_error = None
        if not self._path.is_file():
            return
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            self.last_error = f"无法读取库存文件：{exc}"
            self._quarantine()
            return
        counts = payload.get("counts") if isinstance(payload, dict) else None
        mastered = payload.get("mastered_recipes", []) if isinstance(payload, dict) else []
        if isinstance(mastered, list):
            self._mastered = {item for item in mastered if isinstance(item, str)}
        if not isinstance(counts, dict):
            self.last_error = "库存文件格式不正确，已重置"
            self._quarantine()
            return
        for material_key, variants in counts.items():
            if not isinstance(variants, dict):
                continue
            bucket: dict[str, int] = {}
            for variant_key, value in variants.items():
                number = clamp(value)
                if number:
                    bucket[str(variant_key)] = number
            if bucket:
                self._counts[str(material_key)] = bucket

    def save(self) -> bool:
        """Write the current map atomically; returns success."""
        payload = {
            "schema_version": SCHEMA_VERSION,
            "mastered_recipes": sorted(self._mastered),
            "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "counts": {
                material_id: {
                    variant_id: number
                    for variant_id, number in variants.items()
                    if number
                }
                for material_id, variants in self._counts.items()
                if variants
            },
        }
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            handle = tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=str(self._path.parent),
                prefix=f".{self._path.stem}-",
                suffix=".tmp",
                delete=False,
            )
            try:
                with handle:
                    json.dump(payload, handle, ensure_ascii=False, indent=1)
                    handle.write("\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(handle.name, self._path)
            except BaseException:
                try:
                    os.unlink(handle.name)
                except OSError:
                    pass
                raise
        except OSError as exc:
            self.last_error = f"无法保存库存：{exc}"
            return False
        self._dirty = False
        return True

    def _quarantine(self) -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = self._path.with_name(f"{self._path.stem}.corrupt-{stamp}.json")
        try:
            os.replace(self._path, target)
            self.last_quarantine = target
        except OSError:
            try:
                self._path.unlink()
            except OSError:
                pass
