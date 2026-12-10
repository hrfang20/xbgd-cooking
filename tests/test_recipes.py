"""Recipe data integrity and filtering."""

from __future__ import annotations

from pathlib import Path
import json

from recipe_loader import ALL, RecipeBook

ROOT = Path(__file__).resolve().parents[1]


def _book() -> RecipeBook:
    return RecipeBook.load(ROOT / "data" / "recipes.json")


def test_recipe_book_shape_and_stats() -> None:
    book = _book()
    assert not book.validate(), book.validate()
    assert len(book.recipes) == 156
    assert book.stats["slots"] == 411
    assert book.stats["special"] == 20
    assert book.stats["categories"] == {
        "simple": 53,
        "signature": 43,
        "banquet": 31,
        "secret": 15,
        "birthday": 3,
        "feast": 8,
        "mystery": 3,
    }
    assert book.stats["types"] == {
        "staple": 37,
        "soup": 14,
        "stew": 15,
        "stirfry": 10,
        "grill": 15,
        "fried": 7,
        "dessert": 27,
        "drink": 28,
        "mystery_dish": 3,
    }
    assert sum(book.stats["qualities"].values()) == 156
    assert sum(book.stats["utensils"].values()) == 156


def test_real_dish_images_cover_workbook() -> None:
    book = _book()
    report = json.loads((ROOT / "data" / "recipes_report.json").read_text(encoding="utf-8"))
    assert report["dish_images"]["matched"] == len(book.recipes) == 156
    assert report["dish_images"]["unmatched"] == []
    assert all(recipe.icon.endswith(".png") for recipe in book.recipes)
    assert all((ROOT / "assets" / recipe.icon).is_file() for recipe in book.recipes)


def test_recipe_special_rows_are_retained() -> None:
    book = _book()
    special = [recipe for recipe in book.recipes if recipe.special]
    assert len(special) == 20
    feasts = [recipe for recipe in special if recipe.category == "奇迹盛宴"]
    assert len(feasts) == 8
    assert all(recipe.slots[0].kind == "any_type" for recipe in feasts)
    assert all(recipe.notes for recipe in special)
    mystery = [recipe for recipe in special if recipe.category == "神秘菜谱"]
    assert len(mystery) == 3
    assert all(recipe.slots[0].kind == "unknown" for recipe in mystery)
    assert all(recipe.slots[0].note for recipe in mystery)


def test_recipe_cross_filters_are_independent() -> None:
    book = _book()
    assert len(book.filter_recipes()) == 156
    simple_dessert = book.filter_recipes(category="simple", dish_type="dessert")
    assert len(simple_dessert) == 2
    assert all(recipe.category_key == "simple" for recipe in simple_dessert)
    assert all(recipe.type_key == "dessert" for recipe in simple_dessert)
    assert book.count(category="simple", dish_type="dessert") == 2

    assert len(book.filter_recipes(category="feast")) == 8
    assert len(book.filter_recipes(dish_type="mystery_dish")) == 3
    assert len(book.filter_recipes(quality="legendary")) == 37
    assert len(book.filter_recipes(utensil="oven")) == 45
    assert len(book.filter_recipes(utensil="oven", quality="rare")) > 0

    # Counts honour the opposite axis, so nav badges update with the filter.
    categories = book.category_counts(dish_type="dessert")
    assert categories["all"] == 27
    assert categories["simple"] == 2
    types = book.type_counts(category="simple")
    assert types["all"] == 53
    assert types["dessert"] == 2


def test_recipe_search_matches_ingredients_and_simplified_names() -> None:
    book = _book()
    tomato = book.filter_recipes(query="番茄")
    assert len(tomato) == 11
    assert all(
        any("番茄" in slot.matched_name or "番茄" in slot.name for slot in recipe.slots)
        or "番茄" in recipe.name
        for recipe in tomato
    )
    assert book.filter_recipes(query="fanqie") == []
    assert book.filter_recipes(query="番茄", category="simple")


def test_recipe_quality_colours_and_requirements() -> None:
    book = _book()
    ingredients = [slot for recipe in book.recipes for slot in recipe.slots]
    assert sum(1 for slot in ingredients if slot.quality_key == "purple") == 65
    assert sum(1 for slot in ingredients if slot.quality_key == "gold") == 28
    assert sum(1 for slot in ingredients if slot.color_key == "red") == 7
    assert sum(1 for slot in ingredients if slot.requirement_chips) == 113
    assert all(slot.art_path for slot in ingredients)


def test_recipe_all_constant_bypasses_keys() -> None:
    book = _book()
    assert len(book.filter_recipes(category=ALL, dish_type=ALL, quality=None, utensil=None)) == 156
