"""Dual-entry navigation, dish cross-filters and dish card interactions."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from data_loader import Catalog
from recipe_loader import RecipeBook
from ui.category_nav import ENTRY_MATERIALS, ENTRY_RECIPES
from ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.load(ROOT / "data" / "materials.json")


@pytest.fixture(scope="module")
def recipe_book() -> RecipeBook:
    return RecipeBook.load(ROOT / "data" / "recipes.json")


@pytest.fixture()
def window(qapp, catalog: Catalog, recipe_book: RecipeBook):
    window = MainWindow(catalog, recipe_book)
    window.resize(1360, 900)
    window.show()
    qapp.processEvents()
    yield window
    window.close()


def test_dual_entry_switch_shows_material_and_recipe_pages(
    qapp, window: MainWindow
) -> None:
    assert window.entry == ENTRY_MATERIALS
    assert window.stack.currentWidget() is window.scroll
    assert window.detail_bar.isHidden()

    window.nav.set_entry(ENTRY_RECIPES, emit=True)
    qapp.processEvents()
    assert window.entry == ENTRY_RECIPES
    assert window.stack.currentWidget() is window.dish_scroll
    assert len(window._dish_cards) == 156
    assert len(window._current_recipes) == 156
    assert "道料理" in window.result_label.text()
    assert window.detail_bar.isHidden()
    assert not window.tooltip.isVisible()

    window.nav.set_entry(ENTRY_MATERIALS, emit=True)
    qapp.processEvents()
    assert window.entry == ENTRY_MATERIALS
    assert window.stack.currentWidget() is window.scroll
    assert len(window._current_results) == 266


def test_recipe_category_and_type_cross_filter(qapp, window: MainWindow) -> None:
    window.nav.set_entry(ENTRY_RECIPES, emit=True)
    window.nav.set_recipe_category("simple")
    qapp.processEvents()
    assert len(window._current_recipes) == 53
    assert window.nav.active_recipe_category == "simple"

    window.nav.set_recipe_type("dessert")
    qapp.processEvents()
    assert len(window._current_recipes) == 2
    assert all(recipe.category_key == "simple" for recipe in window._current_recipes)
    assert all(recipe.type_key == "dessert" for recipe in window._current_recipes)
    assert "2 道料理" in window.result_label.text()

    window.nav.set_recipe_category("all")
    qapp.processEvents()
    assert len(window._current_recipes) == 27
    assert window.nav._recipe_buttons["simple"].count == 2

    window.nav.set_recipe_type("all")
    window.nav.set_recipe_category("all")
    qapp.processEvents()
    assert len(window._current_recipes) == 156


def test_recipe_quality_utensil_and_search_filters(qapp, window: MainWindow) -> None:
    window.nav.set_entry(ENTRY_RECIPES, emit=True)
    window.dish_quality_combo.setCurrentIndex(
        window.dish_quality_combo.findData("legendary")
    )
    window._apply_filters()
    assert len(window._current_recipes) == 37
    assert all(recipe.quality_key == "legendary" for recipe in window._current_recipes)

    window._reset_all()
    window.utensil_combo.setCurrentIndex(window.utensil_combo.findData("oven"))
    window._apply_filters()
    assert len(window._current_recipes) == 45
    assert all(recipe.utensil_key == "oven" for recipe in window._current_recipes)

    window._reset_all()
    window.search.setText("番茄")
    window._apply_filters()
    assert len(window._current_recipes) == 11
    assert all(
        "番茄" in recipe.search_text
        for recipe in window._current_recipes
    )


def test_dish_card_expand_collapse_and_tooltip(
    qapp, window: MainWindow, recipe_book: RecipeBook
) -> None:
    window.nav.set_entry(ENTRY_RECIPES, emit=True)
    qapp.processEvents()
    recipe = recipe_book.recipes[0]
    card = window._dish_cards[recipe.id]
    assert not card.expanded
    assert card.width() == 210
    assert card.height() == 158
    window.dish_scroll.ensureWidgetVisible(card)
    qapp.processEvents()

    card._begin_hover()
    QTest.mouseMove(card, card.rect().center())
    QTest.qWait(340)
    assert window.tooltip.isVisible()
    titles = [
        label.text()
        for label in window.tooltip.findChildren(QLabel, "TooltipTitle")
        if label.text()
    ]
    assert recipe.name in titles
    assert not card.expanded
    window.tooltip.hide_for(card)

    QTest.mouseClick(card.header, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert card.expanded
    assert card.width() == 640
    assert card.panel_host.isVisible()
    assert card._panel.grid.count() == len(recipe.slots)
    assert not window.tooltip.isVisible()

    QTest.mouseClick(card.header, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert not card.expanded
    assert card.width() == 210
    assert not card.panel_host.isVisible()


def test_dish_layout_does_not_overlap(qapp, window: MainWindow) -> None:
    window.nav.set_entry(ENTRY_RECIPES, emit=True)
    qapp.processEvents()
    first, second = list(window._dish_cards.values())[:2]
    first.set_expanded(True)
    window._do_relayout()
    qapp.processEvents()
    first_rect = first.geometry()
    second_rect = second.geometry()
    assert not first_rect.intersects(second_rect)
    assert first.width() == 640
