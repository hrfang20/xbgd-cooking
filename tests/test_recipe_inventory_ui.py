from pathlib import Path

from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from data_loader import Catalog
from inventory import Inventory
from recipe_inventory import check_recipe
from recipe_loader import RecipeBook
from theme import LIGHT
from ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[1]


def test_recipe_entry_real_click_and_filters(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("STARBOUND_CODEX_INVENTORY", str(tmp_path / "inventory.json"))
    window = MainWindow(Catalog.load(ROOT / "data/materials.json"))
    window.show()
    QTest.mouseClick(window.nav.entry_buttons["recipes"], Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert window.entry == "recipes"
    assert window.stack.currentWidget() is window.dish_scroll
    assert len(window._dish_cards) == len(window.recipe_book.recipes) == 156
    all_key = window.recipe_book.categories[0].key
    assert window.nav._recipe_buttons[all_key].count > 0
    assert window.nav._type_buttons[all_key].count > 0
    category = next(k for k in window.nav._recipe_buttons if k != all_key)
    dish_type = next(k for k in window.nav._type_buttons if k != all_key)
    window.nav._recipe_buttons[category].clicked.emit(category)
    window.nav._type_buttons[dish_type].clicked.emit(dish_type)
    qapp.processEvents()
    assert window._current_recipes == window.recipe_book.filter_recipes(category=category, dish_type=dish_type)
    window.close()


def test_mastery_click_persists_without_expansion(qapp, tmp_path, monkeypatch):
    path = tmp_path / "inventory.json"
    monkeypatch.setenv("STARBOUND_CODEX_INVENTORY", str(path))
    window = MainWindow(Catalog.load(ROOT / "data/materials.json"))
    window.show()
    QTest.mouseClick(window.nav.entry_buttons["recipes"], Qt.MouseButton.LeftButton)
    qapp.processEvents()
    card = next(iter(window._dish_cards.values()))
    assert not card.expanded
    QTest.mouseClick(card.mastery_button, Qt.MouseButton.LeftButton)
    assert not card.expanded
    assert Inventory(path).is_mastered(card.recipe.id)
    card.set_expanded(True)
    QTest.mouseClick(card.mastery_button, Qt.MouseButton.LeftButton)
    assert card.expanded
    assert not Inventory(path).is_mastered(card.recipe.id)
    window.close()


def test_joint_stock_tooltip_and_expanded_slots(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("STARBOUND_CODEX_INVENTORY", str(tmp_path / "inventory.json"))
    catalog = Catalog.load(ROOT / "data/materials.json")
    book = RecipeBook.load(ROOT / "data/recipes.json")
    recipe = next(r for r in book.recipes if r.name == "暖暖阳汤面")
    assert [s.name for s in recipe.slots] == ["小麦", "小麦"]
    window = MainWindow(catalog, book)
    window.show()
    QTest.mouseClick(window.nav.entry_buttons["recipes"], Qt.MouseButton.LeftButton)
    qapp.processEvents()
    card = window._dish_cards[recipe.id]
    wheat = next(m for m in catalog.materials if m.name == "小麦")
    variant = wheat.variants[0]
    for amount, enough in [(0, False), (1, False), (2, True)]:
        window.inventory.set_count(wheat.id, variant.id, amount)
        status = check_recipe(recipe, catalog, window.inventory)
        assert status.enough is enough
        window.tooltip.show_recipe(recipe, card, catalog, window.inventory)
        label = window.tooltip.findChild(QLabel, "RecipeInventoryStatus")
        assert label.text() == ("·当前库存足够" if enough else "·当前库存缺少")
        assert (LIGHT.color_red if enough else LIGHT.color_green) in label.styleSheet() if not window._theme.is_dark else True
        assert window.tooltip._layout.itemAt(0).widget() is label
        card.set_expanded(True)
        card.update_inventory()
        notes = [w.stock_status for w in card._panel.slot_widgets]
        assert sum("充足" in note for note in notes) == min(amount, 2)
    window.close()
