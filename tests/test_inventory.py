"""Inventory persistence for variant quantities."""

from __future__ import annotations

import json
from pathlib import Path

from inventory import MAX_COUNT, Inventory, default_inventory_path


def test_inventory_round_trip_variant_and_base(isolated_inventory: Path) -> None:
    path = isolated_inventory
    inventory = Inventory(path)
    assert inventory.is_empty()
    inventory.set_count("crop:p458", "crop:p458", 12)
    inventory.set_count("crop:p458", "", 3)
    inventory.set_count("crop:p458", "crop:p459", 0)
    assert inventory.dirty is False
    assert path.is_file()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == 1
    assert payload["counts"]["crop:p458"] == {"crop:p458": 12, "": 3}

    reloaded = Inventory(path)
    assert reloaded.count("crop:p458", "crop:p458") == 12
    assert reloaded.material_total("crop:p458") == 15
    assert reloaded.variant_counts("crop:p458") == {"crop:p458": 12, "": 3}
    assert reloaded.annotated_materials() == 1
    assert reloaded.total_items() == 15


def test_inventory_zero_prunes_and_clamps(isolated_inventory: Path) -> None:
    path = isolated_inventory
    inventory = Inventory(path)
    inventory.set_count("a", "a", -5)
    assert inventory.count("a", "a") == 0
    inventory.set_count("a", "a", MAX_COUNT + 100)
    assert inventory.count("a", "a") == MAX_COUNT
    inventory.set_count("a", "a", 0)
    assert inventory.count("a", "a") == 0
    assert inventory.is_empty()
    assert json.loads(path.read_text(encoding="utf-8"))["counts"] == {}


def test_inventory_tolerates_corrupt_file(isolated_inventory: Path) -> None:
    path = isolated_inventory
    path.write_text("{not json", encoding="utf-8")
    inventory = Inventory(path)
    assert inventory.is_empty()
    assert inventory.last_error
    assert not path.exists()  # quarantined, so a later save can start clean
    inventory.set_count("a", "", 1)
    assert Inventory(path).count("a", "") == 1


def test_inventory_path_is_app_local(monkeypatch, isolated_inventory: Path) -> None:
    assert default_inventory_path() == isolated_inventory
    inventory = Inventory()
    inventory.set_count("x", "x", 2)
    assert isolated_inventory.is_file()
    assert Inventory().count("x", "x") == 2
