"""Typed catalog model and filtering helpers for the desktop UI."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from app_paths import data_path
from text_utils import (
    normalize_query,
    quality_label,
    sort_colors,
    sort_qualities,
    to_simplified,
)

QUALITY_FILTERS = [
    ("全部品质", None),
    ("普通", "normal"),
    ("紫色稀有", "purple"),
    ("金色特等", "gold"),
]
COLOR_FILTERS = [
    ("全部颜色", None),
    ("红色", "红色"),
    ("黄色", "黄色"),
    ("绿色", "绿色"),
    ("蓝色", "蓝色"),
]


@dataclass(frozen=True)
class RecipeSlot:
    slot_name: str
    condition: str
    quality_requirement: str | None = None
    color_requirement: str | None = None

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "RecipeSlot":
        return cls(
            slot_name=str(raw.get("slot_name") or ""),
            condition=str(raw.get("condition") or ""),
            quality_requirement=raw.get("quality_requirement"),
            color_requirement=raw.get("color_requirement"),
        )

    @property
    def chip_text(self) -> str:
        return self.slot_name or self.condition


@dataclass(frozen=True)
class Variant:
    id: str
    name: str
    quality: str
    quality_raw: str | None
    quality_label: str
    colors: tuple[str, ...]
    acquisition: str | None
    tags: tuple[str, ...]
    recipe_slots: tuple[RecipeSlot, ...]
    source_url: str | None
    icon: str | None
    placeholder: str
    search_text: str
    source_names: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "Variant":
        return cls(
            id=str(raw["id"]),
            name=str(raw["name"]),
            quality=str(raw.get("quality") or "normal"),
            quality_raw=raw.get("quality_raw"),
            quality_label=str(raw.get("quality_label") or quality_label(str(raw.get("quality") or "normal"))),
            colors=tuple(raw.get("colors") or ()),
            acquisition=raw.get("acquisition"),
            tags=tuple(raw.get("tags") or ()),
            recipe_slots=tuple(
                RecipeSlot.from_dict(slot) for slot in raw.get("recipe_slots") or ()
            ),
            source_url=raw.get("source_url"),
            icon=raw.get("icon"),
            placeholder=str(raw.get("placeholder") or "placeholders/missing.svg"),
            search_text=str(raw.get("search_text") or ""),
            source_names=tuple(raw.get("source_names") or ()),
        )


@dataclass(frozen=True)
class Material:
    id: str
    name: str
    aliases: tuple[str, ...]
    base_kind: str
    primary_category: str | None
    kinds: tuple[str, ...]
    source_url: str | None
    icon: str | None
    placeholder: str
    variant_count: int
    colors: tuple[str, ...]
    qualities: tuple[str, ...]
    quality_range_label: str
    acquisition_values: tuple[str, ...]
    recipe_slots: tuple[str, ...]
    recipe_conditions: tuple[str, ...]
    search_text: str
    order: int
    variants: tuple[Variant, ...]
    source_names: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "Material":
        return cls(
            id=str(raw["id"]),
            name=str(raw["name"]),
            aliases=tuple(raw.get("aliases") or ()),
            base_kind=str(raw.get("base_kind") or "special"),
            primary_category=raw.get("primary_category"),
            kinds=tuple(raw.get("kinds") or ()),
            source_url=raw.get("source_url"),
            icon=raw.get("icon"),
            placeholder=str(raw.get("placeholder") or "placeholders/missing.svg"),
            variant_count=int(raw.get("variant_count") or len(raw.get("variants") or ())),
            colors=tuple(raw.get("colors") or ()),
            qualities=tuple(raw.get("qualities") or ()),
            quality_range_label=str(raw.get("quality_range_label") or ""),
            acquisition_values=tuple(raw.get("acquisition_values") or ()),
            recipe_slots=tuple(raw.get("recipe_slots") or ()),
            recipe_conditions=tuple(raw.get("recipe_conditions") or ()),
            search_text=str(raw.get("search_text") or ""),
            order=int(raw.get("order") or 0),
            variants=tuple(
                Variant.from_dict(variant) for variant in raw.get("variants") or ()
            ),
            source_names=tuple(raw.get("source_names") or ()),
        )

    @property
    def category_label(self) -> str:
        return self.primary_category or {
            "special": "特殊材料",
            "mushroom": "菇类",
            "fish": "鱼",
            "seafood": "海鲜",
        }.get(self.base_kind, "其他")

    @property
    def acquisition_label(self) -> str:
        if not self.acquisition_values:
            return "来源未标注"
        return " / ".join(self.acquisition_values)

    @property
    def display_kinds(self) -> list[str]:
        return [self.primary_category] if self.primary_category else []

    def variant_matches(
        self,
        quality: str | None = None,
        color: str | None = None,
    ) -> list[Variant]:
        result = []
        for variant in self.variants:
            if quality and variant.quality != quality:
                continue
            if color and color not in variant.colors:
                continue
            result.append(variant)
        return result


@dataclass(frozen=True)
class Category:
    id: str
    label: str
    kind: str
    parent: str | None
    count: int
    note: str | None = None

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "Category":
        return cls(
            id=str(raw["id"]),
            label=str(raw.get("label") or raw["id"]),
            kind=str(raw.get("kind") or "primary"),
            parent=raw.get("parent"),
            count=int(raw.get("count") or 0),
            note=raw.get("note"),
        )


@dataclass
class Catalog:
    schema_version: int
    categories: tuple[Category, ...]
    materials: tuple[Material, ...]
    stats: dict[str, Any]
    raw: dict[str, Any] = field(repr=False, default_factory=dict)
    _by_id: dict[str, Material] = field(default_factory=dict, repr=False)

    @classmethod
    def load(cls, path: Path | str | None = None) -> "Catalog":
        catalog_path = Path(path) if path else data_path()
        if not catalog_path.is_file():
            raise FileNotFoundError(
                f"找不到图鉴数据: {catalog_path}\n请先运行 python scripts/build_data.py"
            )
        payload = json.loads(catalog_path.read_text(encoding="utf-8"))
        categories = tuple(
            Category.from_dict(item) for item in payload.get("categories") or ()
        )
        materials = tuple(
            Material.from_dict(item) for item in payload.get("materials") or ()
        )
        if not materials:
            raise ValueError("图鉴数据为空")
        catalog = cls(
            schema_version=int(payload.get("schema_version") or 1),
            categories=categories,
            materials=materials,
            stats=dict(payload.get("stats") or {}),
            raw=payload,
        )
        catalog._by_id = {material.id: material for material in materials}
        return catalog

    @property
    def by_id(self) -> Mapping[str, Material]:
        return self._by_id

    def material(self, material_id: str) -> Material | None:
        return self._by_id.get(material_id)

    def category(self, category_id: str) -> Category | None:
        return next(
            (category for category in self.categories if category.id == category_id),
            None,
        )

    def category_tree(self) -> list[tuple[Category, int]]:
        """Return categories in display order with indentation depth."""

        result: list[tuple[Category, int]] = []
        for category in self.categories:
            depth = 1 if category.parent else 0
            result.append((category, depth))
        return result

    def filter_materials(
        self,
        *,
        category_id: str = "全部",
        query: str = "",
        quality: str | None = None,
        color: str | None = None,
    ) -> list[Material]:
        query_norm = normalize_query(query)
        results: list[Material] = []
        for material in self.materials:
            if category_id == "其他":
                if material.primary_category:
                    continue
            elif category_id != "全部":
                if (
                    category_id != material.primary_category
                    and category_id not in (material.kinds or ())
                ):
                    continue
            if query_norm and query_norm not in material.search_text.lower():
                continue
            if quality and quality not in material.qualities:
                continue
            if color and color not in material.colors:
                continue
            results.append(material)
        return results

    def matching_variant_count(
        self,
        materials: Iterable[Material],
        quality: str | None = None,
        color: str | None = None,
    ) -> int:
        total = 0
        for material in materials:
            if quality or color:
                total += len(material.variant_matches(quality, color))
            else:
                total += material.variant_count
        return total

    def validate(self) -> list[str]:
        errors: list[str] = []
        ids = [material.id for material in self.materials]
        if len(ids) != len(set(ids)):
            errors.append("materials 存在重复 id")
        for material in self.materials:
            if material.variant_count != len(material.variants):
                errors.append(f"{material.name}: variant_count 与 variants 不一致")
            if not material.variants:
                errors.append(f"{material.name}: 没有子变种")
            for variant in material.variants:
                if not variant.icon and not variant.placeholder:
                    errors.append(f"{variant.name}: 没有图标也没有占位图")
        expected = sum(material.variant_count for material in self.materials)
        if self.stats.get("variants") not in (None, expected):
            errors.append(
                f"stats.variants={self.stats.get('variants')}，实际={expected}"
            )
        return errors


# Keep import-time helpers available to tests and other UI modules.
def human_quality(key: str) -> str:
    return quality_label(key)


def pretty_colors(colors: Iterable[str]) -> list[str]:
    return sort_colors(colors)


def pretty_qualities(qualities: Iterable[str]) -> list[str]:
    return sort_qualities(qualities)


def search_preview(text: str, limit: int = 48) -> str:
    clean = " ".join(to_simplified(text).split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"
