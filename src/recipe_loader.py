"""Recipe catalogue models for the 「料理」 section.

``data/recipes.json`` is produced by :mod:`scripts.build_recipes` from the
hand-maintained workbook.  This module turns it into frozen dataclasses and
offers the cross-filter logic used by the dual-entry navigation:

* dish category (``全部料理`` / 7 recipe categories)
* dish type (``全部类型`` / 9 types)
* free text search over name, ingredients, category, quality and utensil
* quality (``普通`` / ``稀有`` / ``珍贵``)
* utensil (``煮锅`` / ``烤箱`` / ``榨汁机`` / ``通用``)

Every filter combines freely with every other one.  Counts shown on the
navigation buttons are computed against the *other* active filters, so the
numbers always describe what a click would actually reveal.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from app_paths import data_path
from text_utils import to_simplified

ALL = "all"

#: Display order and Simplified labels for the 料理 entry.
DISH_CATEGORY_FILTERS: tuple[tuple[str, str, str], ...] = (
    (ALL, "全部料理", "全部"),
    ("simple", "简单菜谱", "简单"),
    ("signature", "招牌菜谱", "招牌"),
    ("banquet", "宴客菜谱", "宴客"),
    ("secret", "秘制菜谱", "秘制"),
    ("birthday", "生日菜谱", "生日"),
    ("feast", "奇迹盛宴", "奇迹盛宴"),
    ("mystery", "神秘菜谱", "神秘"),
)

DISH_TYPE_FILTERS: tuple[tuple[str, str], ...] = (
    (ALL, "全部类型"),
    ("staple", "主食"),
    ("soup", "汤羹"),
    ("stew", "炖菜"),
    ("stirfry", "炒菜"),
    ("grill", "烧烤"),
    ("fried", "炸物"),
    ("dessert", "甜点"),
    ("drink", "饮品"),
    ("mystery_dish", "神秘菜肴"),
)

DISH_QUALITY_FILTERS: tuple[tuple[str, str], ...] = (
    (ALL, "全部品质"),
    ("normal", "普通"),
    ("rare", "稀有"),
    ("legendary", "珍贵"),
)

UTENSIL_FILTERS: tuple[tuple[str, str], ...] = (
    (ALL, "全部厨具"),
    ("pot", "煮锅"),
    ("oven", "烤箱"),
    ("juicer", "榨汁机"),
    ("universal", "通用"),
)

_ICON_BY_TYPE = {
    "staple": "dishes/staple.svg",
    "soup": "dishes/soup.svg",
    "stew": "dishes/stew.svg",
    "stirfry": "dishes/stirfry.svg",
    "grill": "dishes/grill.svg",
    "fried": "dishes/fried.svg",
    "dessert": "dishes/dessert.svg",
    "drink": "dishes/drink.svg",
    "mystery_dish": "dishes/mystery.svg",
}

_ICON_BY_UTENSIL = {
    "pot": "utensils/pot.svg",
    "oven": "utensils/oven.svg",
    "juicer": "utensils/juicer.svg",
    "universal": "utensils/universal.svg",
}


@dataclass(frozen=True)
class FilterOption:
    """One selectable filter value with a live-able count."""

    key: str
    label: str
    count: int = 0
    short: str = ""
    icon: str = ""

    @property
    def is_all(self) -> bool:
        return self.key == ALL


@dataclass(frozen=True)
class RecipeIngredient:
    """One ``原料N`` slot, including its quality / colour requirement."""

    index: int
    label: str
    name: str
    kind: str = "ingredient"
    note: str = ""
    quality_key: str | None = None
    quality_label: str = ""
    color_key: str | None = None
    color_label: str = ""
    icon: str = ""
    placeholder: str = ""
    matched_name: str = ""

    @property
    def is_special(self) -> bool:
        return self.kind != "ingredient"

    @property
    def art_path(self) -> str:
        return self.icon or self.placeholder

    @property
    def requirement_chips(self) -> tuple[str, ...]:
        chips: list[str] = []
        if self.quality_label:
            chips.append(self.quality_label)
        if self.color_label:
            chips.append(self.color_label)
        return tuple(chips)

    @property
    def quality_requirement(self) -> str:
        return self.quality_label

    @property
    def color_requirement(self) -> str:
        return self.color_label


@dataclass(frozen=True)
class Recipe:
    id: str
    source_row: int
    name: str
    category: str
    category_key: str
    category_short: str
    quality: str
    quality_key: str
    dish_type: str
    type_key: str
    type_icon: str
    utensil: str
    utensil_key: str
    utensil_icon: str
    energy: int | None
    energy_label: str
    icon: str
    special: bool
    notes: tuple[str, ...]
    slots: tuple[RecipeIngredient, ...]
    search_text: str

    @property
    def search_blob(self) -> str:
        return self.search_text.casefold()

    @property
    def icon_source(self) -> str:
        return self.icon or self.type_icon

    @property
    def energy_text(self) -> str:
        return f"{self.energy_label} 力气" if self.energy is not None else "力气未标注"

    @property
    def slot_count(self) -> int:
        return len(self.slots)

    @property
    def ingredient_summary(self) -> str:
        if not self.slots:
            return "原料未标注"
        return " · ".join(slot.name for slot in self.slots)

    @property
    def subtitle(self) -> str:
        return f"{self.category_short} · {self.dish_type}"

    def has_requirement(self) -> bool:
        return any(slot.requirement_chips for slot in self.slots)


@dataclass(frozen=True)
class RecipeBook:
    schema_version: int
    recipes: tuple[Recipe, ...]
    categories: tuple[FilterOption, ...]
    types: tuple[FilterOption, ...]
    qualities: tuple[FilterOption, ...]
    utensils: tuple[FilterOption, ...]
    source: dict
    warnings: tuple[str, ...]

    # -- loading ---------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path | None = None) -> "RecipeBook":
        target = Path(path) if path is not None else data_path("recipes.json")
        payload = json.loads(target.read_text(encoding="utf-8"))
        return cls.from_dict(payload)

    @classmethod
    def from_dict(cls, payload: dict) -> "RecipeBook":
        recipes = tuple(_recipe_from_dict(item) for item in payload.get("recipes", []))
        categories = _options(
            payload.get("categories"),
            DISH_CATEGORY_FILTERS,
            fields=("short",),
            icons=None,
        )
        types = _options(
            payload.get("types"), DISH_TYPE_FILTERS, fields=(), icons=_ICON_BY_TYPE
        )
        qualities = _options(
            payload.get("qualities"),
            DISH_QUALITY_FILTERS,
            fields=(),
            icons=None,
        )
        utensils = _options(
            payload.get("utensils"),
            UTENSIL_FILTERS,
            fields=(),
            icons=_ICON_BY_UTENSIL,
        )
        return cls(
            schema_version=int(payload.get("schema_version", 1)),
            recipes=recipes,
            categories=_with_all(categories, "全部料理", "全部", len(recipes)),
            types=_with_all(types, "全部类型", "全部", len(recipes)),
            qualities=_with_all(qualities, "全部品质", "全部"),
            utensils=_with_all(utensils, "全部厨具", "全部"),
            source=payload.get("source") or {},
            warnings=tuple(payload.get("warnings") or ()),
        )

    # -- lookup ----------------------------------------------------------
    def by_id(self, recipe_id: str) -> Recipe | None:
        for recipe in self.recipes:
            if recipe.id == recipe_id:
                return recipe
        return None

    @property
    def stats(self) -> dict:
        by_category: dict[str, int] = {}
        by_type: dict[str, int] = {}
        by_quality: dict[str, int] = {}
        by_utensil: dict[str, int] = {}
        for recipe in self.recipes:
            by_category[recipe.category_key] = (
                by_category.get(recipe.category_key, 0) + 1
            )
            by_type[recipe.type_key] = by_type.get(recipe.type_key, 0) + 1
            by_quality[recipe.quality_key] = by_quality.get(recipe.quality_key, 0) + 1
            by_utensil[recipe.utensil_key] = by_utensil.get(recipe.utensil_key, 0) + 1
        return {
            "recipes": len(self.recipes),
            "categories": by_category,
            "types": by_type,
            "qualities": by_quality,
            "utensils": by_utensil,
            "special": sum(1 for recipe in self.recipes if recipe.special),
            "slots": sum(len(recipe.slots) for recipe in self.recipes),
        }

    # -- filtering -------------------------------------------------------
    def filter_recipes(
        self,
        category: str = ALL,
        dish_type: str = ALL,
        query: str = "",
        quality: str | None = None,
        utensil: str | None = None,
    ) -> list[Recipe]:
        tokens = _query_tokens(query)
        category = category or ALL
        dish_type = dish_type or ALL
        quality = quality or ALL
        utensil = utensil or ALL
        results: list[Recipe] = []
        for recipe in self.recipes:
            if category != ALL and recipe.category_key != category:
                continue
            if dish_type != ALL and recipe.type_key != dish_type:
                continue
            if quality != ALL and recipe.quality_key != quality:
                continue
            if utensil != ALL and recipe.utensil_key != utensil:
                continue
            if tokens:
                blob = recipe.search_blob
                if not all(token in blob for token in tokens):
                    continue
            results.append(recipe)
        return results

    def count(
        self,
        category: str = ALL,
        dish_type: str = ALL,
        query: str = "",
        quality: str | None = None,
        utensil: str | None = None,
    ) -> int:
        return len(
            self.filter_recipes(
                category=category,
                dish_type=dish_type,
                query=query,
                quality=quality,
                utensil=utensil,
            )
        )

    def category_counts(
        self,
        dish_type: str = ALL,
        query: str = "",
        quality: str | None = None,
        utensil: str | None = None,
    ) -> dict[str, int]:
        """Counts per dish category with every *other* filter applied."""
        counts = {
            key: self.count(
                category=key,
                dish_type=dish_type,
                query=query,
                quality=quality,
                utensil=utensil,
            )
            for key, _, _ in DISH_CATEGORY_FILTERS
        }
        counts[ALL] = self.count(
            dish_type=dish_type,
            query=query,
            quality=quality,
            utensil=utensil,
        )
        return counts

    def type_counts(
        self,
        category: str = ALL,
        query: str = "",
        quality: str | None = None,
        utensil: str | None = None,
    ) -> dict[str, int]:
        """Counts per dish type with every *other* filter applied."""
        counts = {
            key: self.count(
                category=category,
                dish_type=key,
                query=query,
                quality=quality,
                utensil=utensil,
            )
            for key, _ in DISH_TYPE_FILTERS
        }
        counts[ALL] = self.count(
            category=category,
            query=query,
            quality=quality,
            utensil=utensil,
        )
        return counts

    def quality_counts(self, **filters) -> dict[str, int]:
        return {
            key: self.count(quality=key, **filters) for key, _ in DISH_QUALITY_FILTERS
        }

    def utensil_counts(self, **filters) -> dict[str, int]:
        return {
            key: self.count(utensil=key, **filters) for key, _ in UTENSIL_FILTERS
        }

    # -- validation ------------------------------------------------------
    def validate(self) -> list[str]:
        problems: list[str] = []
        if not self.recipes:
            problems.append("recipes.json contains no recipes")
        ids = [recipe.id for recipe in self.recipes]
        if len(set(ids)) != len(ids):
            problems.append("duplicate recipe ids")
        category_keys = {option.key for option in self.categories}
        type_keys = {option.key for option in self.types}
        quality_keys = {option.key for option in self.qualities}
        utensil_keys = {option.key for option in self.utensils}
        for recipe in self.recipes:
            if not recipe.name:
                problems.append(f"{recipe.id}: empty name")
            if recipe.category_key not in category_keys:
                problems.append(f"{recipe.id}: unknown category {recipe.category_key!r}")
            if recipe.type_key not in type_keys:
                problems.append(f"{recipe.id}: unknown type {recipe.type_key!r}")
            if recipe.quality_key not in quality_keys:
                problems.append(f"{recipe.id}: unknown quality {recipe.quality_key!r}")
            if recipe.utensil_key not in utensil_keys:
                problems.append(f"{recipe.id}: unknown utensil {recipe.utensil_key!r}")
            if not recipe.slots:
                problems.append(f"{recipe.id}: no ingredient slots")
            if not recipe.icon_source:
                problems.append(f"{recipe.id}: no artwork")
            for slot in recipe.slots:
                if not slot.art_path:
                    problems.append(f"{recipe.id} {slot.label}: no artwork")
                if slot.is_special and not slot.note:
                    problems.append(f"{recipe.id} {slot.label}: special without note")
        if len(self.recipes) != 156:
            problems.append(f"expected 156 recipes, got {len(self.recipes)}")
        return problems


def _query_tokens(query: str) -> list[str]:
    text = to_simplified((query or "").strip()).casefold()
    if not text:
        return []
    return [token for token in text.replace("　", " ").split() if token]


def _recipe_from_dict(item: dict) -> Recipe:
    slots = tuple(_slot_from_dict(slot) for slot in item.get("slots") or [])
    return Recipe(
        id=str(item["id"]),
        source_row=int(item.get("source_row", 0)),
        name=to_simplified(str(item.get("name", ""))),
        category=str(item.get("category", "")),
        category_key=str(item.get("category_key", "")),
        category_short=str(item.get("category_short", "")),
        quality=str(item.get("quality", "")),
        quality_key=str(item.get("quality_key", "")),
        dish_type=str(item.get("dish_type", "")),
        type_key=str(item.get("type_key", "")),
        type_icon=str(item.get("type_icon", "")),
        utensil=str(item.get("utensil", "")),
        utensil_key=str(item.get("utensil_key", "")),
        utensil_icon=str(item.get("utensil_icon", "")),
        energy=item.get("energy"),
        energy_label=str(item.get("energy_label", "未标注")),
        icon=str(item.get("icon", "")),
        special=bool(item.get("special", False)),
        notes=tuple(str(note) for note in item.get("notes") or ()),
        slots=slots,
        search_text=str(item.get("search_text", "")),
    )


def _slot_from_dict(item: dict) -> RecipeIngredient:
    return RecipeIngredient(
        index=int(item.get("index", 0)),
        label=str(item.get("label", "")),
        name=to_simplified(str(item.get("name", ""))),
        kind=str(item.get("kind", "ingredient")),
        note=str(item.get("note", "")),
        quality_key=item.get("quality_key"),
        quality_label=str(item.get("quality_label", "")),
        color_key=item.get("color_key"),
        color_label=str(item.get("color_label", "")),
        icon=str(item.get("icon", "")),
        placeholder=str(item.get("placeholder", "")),
        matched_name=str(item.get("matched_name", "")),
    )


def _options(
    raw: Iterable[dict] | None,
    fallback: Sequence[tuple],
    *,
    fields: Sequence[str],
    icons: dict[str, str] | None,
) -> tuple[FilterOption, ...]:
    entries: list[FilterOption] = []
    if raw:
        for item in raw:
            key = str(item.get("key", ALL))
            entries.append(
                FilterOption(
                    key=key,
                    label=str(item.get("label", key)),
                    count=int(item.get("count", 0)),
                    short=str(item.get("short", item.get("label", key))),
                    icon=str(item.get("icon", (icons or {}).get(key, ""))),
                )
            )
    if not entries:
        for row in fallback:
            key, label = row[0], row[1]
            entries.append(
                FilterOption(
                    key=key,
                    label=label,
                    count=0,
                    short=row[2] if "short" in fields and len(row) > 2 else label,
                    icon=(icons or {}).get(key, ""),
                )
            )
    return tuple(entries)


def _with_all(
    options: Sequence[FilterOption], label: str, short: str, count: int = 0
) -> tuple[FilterOption, ...]:
    if any(option.key == ALL for option in options):
        return tuple(options)
    return (FilterOption(key=ALL, label=label, count=count, short=short),) + tuple(options)
