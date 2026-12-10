"""Detail-bar quantity persistence through real UI actions."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from data_loader import Catalog
from inventory import Inventory
from ui.category_nav import ENTRY_MATERIALS, ENTRY_RECIPES
from ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.load(ROOT / "data" / "materials.json")


def _open_tomato_window(qapp, catalog: Catalog) -> MainWindow:
    window = MainWindow(catalog)
    window.resize(1360, 900)
    window.show()
    card = window._cards["crop:p458"]
    if not card.expanded:
        QTest.mouseClick(card.header, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    return window


def test_quantity_saves_on_variant_switch_and_badge_updates(
    qapp, catalog: Catalog, isolated_inventory: Path
) -> None:
    window = _open_tomato_window(qapp, catalog)
    card = window._cards["crop:p458"]
    first, second = card._variant_tiles[0], card._variant_tiles[1]
    QTest.mouseClick(first, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    window.detail_bar.quantity.setValue(7)
    qapp.processEvents()
    assert window.inventory.count("crop:p458", first.variant.id) == 7
    assert Inventory(isolated_inventory).count("crop:p458", first.variant.id) == 7
    assert card.owned_badge.text() == "持有 7"
    card.set_expanded(False)
    qapp.processEvents()
    assert card.owned_badge.isVisible()
    card.set_expanded(True)
    qapp.processEvents()

    # Opening another variant commits the old number, then loads the new one.
    QTest.mouseClick(second, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    saved = Inventory(isolated_inventory)
    assert saved.count("crop:p458", first.variant.id) == 7
    assert window.detail_bar.quantity.value() == 0
    window.detail_bar.quantity.setValue(3)
    qapp.processEvents()
    assert Inventory(isolated_inventory).count("crop:p458", second.variant.id) == 3
    window.close()
    assert Inventory(isolated_inventory).material_total("crop:p458") == 10


def test_quantity_saves_when_filter_hides_detail_bar(
    qapp, catalog: Catalog, isolated_inventory: Path
) -> None:
    window = _open_tomato_window(qapp, catalog)
    tile = window._cards["crop:p458"]._variant_tiles[3]
    QTest.mouseClick(tile, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    window.detail_bar.quantity.setValue(9)
    assert window.detail_bar.isVisible()

    window.search.setText("凤梨")
    window._apply_filters()
    qapp.processEvents()
    assert not window.detail_bar.isVisible()
    assert Inventory(isolated_inventory).count("crop:p458", tile.variant.id) == 9

    # Closing without pressing × must still flush a pending edit.
    window._reset_all()
    qapp.processEvents()
    card = window._cards["crop:p458"]
    window.detail_bar.show_variant(card.material, card.material.variants[0])
    qapp.processEvents()
    window.detail_bar.quantity.setValue(4)
    qapp.processEvents()
    window.close()
    assert Inventory(isolated_inventory).count("crop:p458", card.material.variants[0].id) == 4


def test_quantity_saves_when_switching_entries(
    qapp, catalog: Catalog, isolated_inventory: Path
) -> None:
    window = _open_tomato_window(qapp, catalog)
    card = window._cards["crop:p458"]
    tile = card._variant_tiles[4]
    QTest.mouseClick(tile, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    window.detail_bar.quantity.setValue(6)
    qapp.processEvents()

    # Entering 料理 collapses the material detail bar without losing the edit.
    window.nav.set_entry(ENTRY_RECIPES, emit=True)
    qapp.processEvents()
    assert window.entry == ENTRY_RECIPES
    assert not window.detail_bar.isVisible()
    assert not window.tooltip.isVisible()
    assert Inventory(isolated_inventory).count("crop:p458", tile.variant.id) == 6

    window.nav.set_entry(ENTRY_MATERIALS, emit=True)
    qapp.processEvents()
    assert window.entry == ENTRY_MATERIALS
    window.detail_bar.show_variant(card.material, tile.variant)
    qapp.processEvents()
    assert window.detail_bar.quantity.value() == 6
    window.close()
    assert Inventory(isolated_inventory).count("crop:p458", tile.variant.id) == 6


def test_saved_quantity_is_restored_on_next_launch(
    qapp, catalog: Catalog, isolated_inventory: Path
) -> None:
    window = _open_tomato_window(qapp, catalog)
    card = window._cards["crop:p458"]
    variant = card.material.variants[2]
    QTest.mouseClick(card._variant_tiles[2], Qt.MouseButton.LeftButton)
    qapp.processEvents()
    window.detail_bar.quantity.setValue(21)
    window.close()

    restarted = MainWindow(catalog)
    restarted.resize(1360, 900)
    restarted.show()
    qapp.processEvents()
    card = restarted._cards["crop:p458"]
    QTest.mouseClick(card.header, Qt.MouseButton.LeftButton)
    QTest.mouseClick(card._variant_tiles[2], Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert restarted.detail_bar.quantity.value() == 21
    assert card._variant_tiles[2].owned_count == 21
    restarted.close()
