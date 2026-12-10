"""Pure aggregation rules for the ingredient compendium.

The unit shown in the UI is a *base material* (e.g. 番茄), not a raw colour or
quality variant.  This module is deliberately free of Qt and filesystem access
so the rules can be unit-tested and reused by the data build script.

Grouping rules
--------------
1. Crops sharing ``/planting/crops/pNNN/`` are one base material.
2. Flowers sharing ``/planting/flowers/fNNN/`` are one base material.
3. The two image-less 百日草 records are grouped by their shared name suffix.
4. Fish, seafood, wild fruit, mushrooms and the four user-confirmed materials
   each form a single-material card.  Their source page has no variant family.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
import re
from typing import Any, Iterable, Mapping

from text_utils import (
    color_key,
    normalize_query,
    quality_key,
    quality_label,
    search_blob,
    sort_colors,
    sort_qualities,
    to_simplified,
)

SCHEMA_VERSION = 1

# Fourteen material kinds (excluding the combined recipe condition), plus a group
# for the four manually confirmed materials.
CATEGORY_DEFS: list[dict[str, Any]] = [
    {"id": "全部", "label": "全部材料", "kind": "all", "parent": None},
    {
        "id": "水果",
        "label": "水果",
        "kind": "primary",
        "parent": None,
    },
    {"id": "鲜花", "label": "鲜花", "kind": "primary", "parent": None},
    {"id": "蔬菜", "label": "蔬菜", "kind": "primary", "parent": None},
    {"id": "谷物", "label": "谷物", "kind": "primary", "parent": None},
    {"id": "菇类", "label": "菇类", "kind": "primary", "parent": None},
    {"id": "鱼", "label": "鱼", "kind": "primary", "parent": None},
    {
        "id": "淡水鱼",
        "label": "淡水鱼",
        "kind": "child",
        "parent": "鱼",
    },
    {"id": "海鱼", "label": "海鱼", "kind": "child", "parent": "鱼"},
    {"id": "海鲜", "label": "海鲜", "kind": "primary", "parent": None},
    {"id": "虾", "label": "虾", "kind": "child", "parent": "海鲜"},
    {"id": "蟹", "label": "蟹", "kind": "child", "parent": "海鲜"},
    {"id": "龙虾", "label": "龙虾", "kind": "child", "parent": "海鲜"},
    {"id": "贝类", "label": "贝类", "kind": "child", "parent": "海鲜"},
    {"id": "海胆", "label": "海胆", "kind": "child", "parent": "海鲜"},
    {
        "id": "其他",
        "label": "商店 / 特殊",
        "kind": "other",
        "parent": None,
        "note": "肉、蛋、奶与无图材料蕈菜",
    },
]

CATEGORY_BY_ID = {category["id"]: category for category in CATEGORY_DEFS}
KIND_IDS = [
    "水果",
    "鲜花",
    "蔬菜",
    "谷物",
    "菇类",
    "鱼",
    "淡水鱼",
    "海鱼",
    "海鲜",
    "虾",
    "蟹",
    "龙虾",
    "贝类",
    "海胆",
]
PRIMARY_KINDS = {"水果", "鲜花", "蔬菜", "谷物", "菇类", "鱼", "海鲜"}

# Page code -> display name.  The code is the stable grouping key; the display
# name is curated so the card reads naturally (e.g. p454 is shown as 水稻).
CROP_BASE_BY_CODE: dict[str, str] = {
    "p424": "小麦",
    "p451": "卷心菜",
    "p452": "土豆",
    "p453": "大蒜",
    "p454": "水稻",
    "p455": "火龙果",
    "p456": "玉米",
    "p457": "甜瓜",
    "p458": "番茄",
    "p459": "百香果",
    "p460": "胡萝卜",
    "p461": "茄子",
    "p462": "草莓",
    "p463": "菠萝",
    "p464": "蓝莓",
    "p465": "辣椒",
    "p466": "黄瓜",
}

FLOWER_BASE_BY_CODE: dict[str, str] = {
    "f5847": "大花马齿苋",
    "f5848": "紫罗兰",
    "f5849": "百子莲",
    "f5850": "冰凌花",
    "f5851": "风铃草",
    "f5852": "美人蕉",
    "f5853": "小丽花",
    "f5854": "矮牵牛",
    "f5855": "百合",
    "f5856": "雏菊",
    "f5857": "帝王花",
    "f5858": "朱顶红",
    "f5859": "向日葵",
    "f5860": "月季",
    "百日草": "百日草",
}

# Curated ordering: crops first so the compendium opens on familiar kitchen
# staples, then gathered fruit, flowers, mushrooms, fish, seafood, specials.
BASE_KIND_ORDER = {
    "crop": 0,
    "wild": 1,
    "flower": 2,
    "mushroom": 3,
    "fish": 4,
    "seafood": 5,
    "special": 6,
}

CROP_DISPLAY_ORDER = [
    "番茄",
    "土豆",
    "胡萝卜",
    "茄子",
    "辣椒",
    "黄瓜",
    "卷心菜",
    "大蒜",
    "竹笋",
    "甜瓜",
    "草莓",
    "蓝莓",
    "菠萝",
    "百香果",
    "火龙果",
    "小麦",
    "水稻",
    "玉米",
]
FLOWER_DISPLAY_ORDER = [
    "百日草",
    "百合",
    "雏菊",
    "月季",
    "小丽花",
    "紫罗兰",
    "风铃草",
    "向日葵",
    "帝王花",
    "朱顶红",
    "美人蕉",
    "大花马齿苋",
    "百子莲",
    "冰凌花",
    "矮牵牛",
]
WILD_DISPLAY_ORDER = ["苹果", "李子", "牛油果", "芒果", "仙人掌果"]
MUSHROOM_DISPLAY_ORDER = ["香菇", "金针菇", "平菇", "杏鲍菇"]
SPECIAL_DISPLAY_ORDER = ["肉", "蛋", "奶", "蕈菜"]

MATERIAL_ALIASES = {
    "水稻": ["水稻", "稻米", "大米"],
    "黄瓜": ["黄瓜", "小黄瓜", "青瓜"],
    "卷心菜": ["卷心菜", "高丽菜", "包菜", "圆白菜"],
    "土豆": ["土豆", "马铃薯", "洋芋"],
    "菠萝": ["菠萝", "凤梨"],
    "番茄": ["番茄", "西红柿"],
    "牛油果": ["牛油果", "酪梨"],
    "仙人掌果": ["仙人掌果"],
    "竹笋": ["竹笋"],
    "大花马齿苋": ["大花马齿苋", "松叶牡丹"],
    "朱顶红": ["朱顶红", "孤挺花"],
    "小丽花": ["小丽花", "小理花"],
    "平菇": ["平菇", "秀珍菇"],
    "杏鲍菇": ["杏鲍菇"],
    "蕈菜": ["蕈菜", "菌菇"],
    "鲜花": ["鲜花"],
    "水果/鲜花": ["水果/鲜花"],
}

PLACEHOLDER_BY_KIND = {
    "fish": "placeholders/fish.svg",
    "seafood": "placeholders/seafood.svg",
    "flower": "placeholders/flower.svg",
    "mushroom": "placeholders/mushroom.svg",
    "crop": "placeholders/missing.svg",
    "wild": "placeholders/missing.svg",
    "special": "placeholders/missing.svg",
}
SPECIAL_PLACEHOLDERS = {
    "肉": "placeholders/meat.svg",
    "蛋": "placeholders/egg.svg",
    "奶": "placeholders/milk.svg",
    "蕈菜": "placeholders/mushroom.svg",
}

_PAGE_RE = re.compile(r"/(crops|flowers)/([pf]\d+)/")
_CREATURE_RE = re.compile(r"/creatures/(c\d+)/")
_MATERIAL_RE = re.compile(r"/islands/materials/#([^/?#]+)")


@dataclass
class SourceRecord:
    """Information parsed from the saved HTML page for one ingredient."""

    name: str
    href: str | None = None
    icon_file: str | None = None
    kind_cards: list[str] = field(default_factory=list)
    source_order: int = 10**9


@dataclass
class BaseIdentity:
    key: str
    name: str
    kind: str
    href: str | None = None
    crop_code: str | None = None
    flower_code: str | None = None


@dataclass
class _VariantAccumulator:
    name: str
    ingredient: Mapping[str, Any]
    source: SourceRecord
    quality_key: str
    quality_raw: str | None
    colors: list[str]
    acquisition: str | None
    tags: list[str]
    recipe_slots: list[dict[str, Any]]
    icon_file: str | None
    href: str | None


def _normalise_href(href: str | None) -> str | None:
    if not href:
        return None
    href = href.strip()
    if href.startswith("./"):
        href = href[2:]
    return href


def resolve_base_identity(
    ingredient: Mapping[str, Any], source: SourceRecord
) -> BaseIdentity:
    """Resolve the base-material identity for one source ingredient."""

    name = str(ingredient["ingredient"])
    primary = ingredient.get("primary_category")
    tags = ingredient.get("tags") or []
    href = _normalise_href(source.href)

    if name in SPECIAL_DISPLAY_ORDER:
        return BaseIdentity(key=f"special:{name}", name=name, kind="special")

    if href:
        page_match = _PAGE_RE.search(href)
        if page_match:
            page_kind, code = page_match.groups()
            if page_kind == "crops":
                if code not in CROP_BASE_BY_CODE:
                    raise ValueError(f"未登记的作物页面 {code}: {name}")
                base_name = CROP_BASE_BY_CODE[code]
                return BaseIdentity(
                    key=f"crop:{code}",
                    name=base_name,
                    kind="crop",
                    href=href,
                    crop_code=code,
                )
            if page_kind == "flowers":
                if code not in FLOWER_BASE_BY_CODE:
                    raise ValueError(f"未登记的鲜花页面 {code}: {name}")
                base_name = FLOWER_BASE_BY_CODE[code]
                return BaseIdentity(
                    key=f"flower:{code}",
                    name=base_name,
                    kind="flower",
                    href=href,
                    flower_code=code,
                )

    if not href and name.endswith("百日草"):
        return BaseIdentity(
            key="flower:百日草",
            name="百日草",
            kind="flower",
            flower_code="百日草",
        )

    if primary == "鱼":
        return BaseIdentity(key=f"fish:{name}", name=name, kind="fish", href=href)
    if primary == "海鲜":
        return BaseIdentity(
            key=f"seafood:{name}", name=name, kind="seafood", href=href
        )
    if primary == "菇类":
        return BaseIdentity(
            key=f"mushroom:{name}", name=name, kind="mushroom", href=href
        )
    if primary == "水果":
        return BaseIdentity(key=f"wild:{name}", name=name, kind="wild", href=href)
    if primary in {"蔬菜", "谷物"}:
        # A small number of singleton vegetables (e.g. 竹笋) have no crop page.
        return BaseIdentity(key=f"crop-single:{name}", name=name, kind="crop", href=href)

    return BaseIdentity(key=f"special:{name}", name=name, kind="special", href=href)


def _collect_tags(ingredient: Mapping[str, Any]) -> list[str]:
    tags = [str(tag) for tag in ingredient.get("tags") or [] if tag]
    # Keep order stable while removing duplicates.
    return list(OrderedDict.fromkeys(tags))


def _collect_colors(
    source_attributes: Mapping[str, Any], tags: Iterable[str]
) -> list[str]:
    colors: list[str] = []
    for raw in source_attributes.get("color") or []:
        key = color_key(str(raw))
        if key:
            colors.append(key)
    for tag in tags:
        simplified = to_simplified(tag)
        for color in ("红色", "黄色", "绿色", "蓝色"):
            if simplified.startswith(color):
                colors.append(color)
    return sort_colors(colors)


def _collect_slots(
    ingredient: Mapping[str, Any]
) -> list[dict[str, Any]]:
    slots: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str | None, str | None]] = set()
    for raw in ingredient.get("recipe_slot_matches") or []:
        slot = {
            "slot_name": raw.get("slot_name"),
            "condition": raw.get("condition"),
            "quality_requirement": raw.get("quality_requirement"),
            "color_requirement": raw.get("color_requirement"),
        }
        key = (
            str(slot["slot_name"]),
            str(slot["condition"]),
            str(slot["quality_requirement"]),
            str(slot["color_requirement"]),
        )
        if key in seen:
            continue
        seen.add(key)
        slots.append(slot)
    return slots


def _kind_membership(
    ingredient: Mapping[str, Any], source: SourceRecord
) -> list[str]:
    tags = {to_simplified(tag) for tag in ingredient.get("tags") or []}
    primary = ingredient.get("primary_category")
    memberships: list[str] = []
    if primary in PRIMARY_KINDS:
        memberships.append(str(primary))
    for kind in KIND_IDS:
        if to_simplified(kind) in tags and kind not in memberships:
            memberships.append(kind)
    return [kind for kind in KIND_IDS if kind in memberships]


def _quality_raw(ingredient: Mapping[str, Any]) -> str | None:
    return (ingredient.get("source_attributes") or {}).get("quality")


def _acquisition(ingredient: Mapping[str, Any]) -> str | None:
    raw = (ingredient.get("source_attributes") or {}).get("acquisition")
    return str(raw) if raw else None


def _display_name_for_variant(name: str) -> str:
    return name


def _choose_base_icon(variants: list[_VariantAccumulator], base_name: str) -> str | None:
    aliases = {base_name, *MATERIAL_ALIASES.get(base_name, [])}
    for variant in variants:
        if variant.icon_file and variant.name in aliases:
            return variant.icon_file
    for variant in variants:
        if variant.icon_file:
            return variant.icon_file
    return None


def _choose_base_href(identity: BaseIdentity, variants: list[_VariantAccumulator]) -> str | None:
    if identity.href:
        return identity.href
    for variant in variants:
        if variant.href:
            return variant.href
    return None


def _quality_range_label(keys: list[str]) -> str:
    if not keys:
        return quality_label("unknown")
    if len(keys) == 1:
        return quality_label(keys[0])
    if set(keys) == {"normal", "purple", "gold"}:
        return "普通 → 紫色稀有 → 金色特等"
    return " / ".join(quality_label(key, short=True) for key in keys)


def _sort_variants(variants: list[_VariantAccumulator]) -> list[_VariantAccumulator]:
    # Preserve the source page order.  This makes the expanded card read like
    # the web reference (瘦小, base, 奇异, 丰硕, 果王 variants).
    return sorted(variants, key=lambda variant: variant.source.source_order)


def _base_sort_key(material: dict[str, Any]) -> tuple[Any, ...]:
    kind = material["base_kind"]
    kind_rank = BASE_KIND_ORDER.get(kind, 99)
    if kind == "crop":
        order = CROP_DISPLAY_ORDER
    elif kind == "flower":
        order = FLOWER_DISPLAY_ORDER
    elif kind == "wild":
        order = WILD_DISPLAY_ORDER
    elif kind == "mushroom":
        order = MUSHROOM_DISPLAY_ORDER
    elif kind == "special":
        order = SPECIAL_DISPLAY_ORDER
    else:
        order = []
    try:
        name_rank = order.index(material["name"])
    except ValueError:
        name_rank = 10**6
    return (kind_rank, name_rank, material["first_source_order"], material["name"])


def _build_placeholder(identity: BaseIdentity) -> str:
    if identity.kind == "special":
        return SPECIAL_PLACEHOLDERS.get(
            identity.name, PLACEHOLDER_BY_KIND["special"]
        )
    return PLACEHOLDER_BY_KIND.get(identity.kind, "placeholders/missing.svg")


def aggregate_materials(
    ingredients: Iterable[Mapping[str, Any]],
    sources: Mapping[str, SourceRecord],
    rules: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Group ingredients into base-material cards.

    Returns ``(materials, report)``.  The report is used by the build script and
    by the first-20 review output.
    """

    rules = rules or {}
    groups: OrderedDict[str, dict[str, Any]] = OrderedDict()
    variant_names: set[str] = set()
    unresolved: list[str] = []

    for index, ingredient in enumerate(ingredients):
        name = str(ingredient.get("ingredient") or "")
        if not name:
            continue
        variant_names.add(name)
        source = sources.get(name)
        if source is None:
            source = SourceRecord(name=name, source_order=index)
            unresolved.append(name)
        if source.source_order == 10**9:
            source.source_order = index
        identity = resolve_base_identity(ingredient, source)
        tags = _collect_tags(ingredient)
        attrs = ingredient.get("source_attributes") or {}
        raw_quality = _quality_raw(ingredient)
        variant = _VariantAccumulator(
            name=name,
            ingredient=ingredient,
            source=source,
            quality_key=quality_key(raw_quality),
            quality_raw=raw_quality,
            colors=_collect_colors(attrs, tags),
            acquisition=_acquisition(ingredient),
            tags=tags,
            recipe_slots=_collect_slots(ingredient),
            icon_file=source.icon_file,
            href=_normalise_href(source.href),
        )
        group = groups.get(identity.key)
        if group is None:
            group = {
                "id": identity.key,
                "name": identity.name,
                "base_kind": identity.kind,
                "primary_category": ingredient.get("primary_category"),
                "kinds": _kind_membership(ingredient, source),
                "href": identity.href,
                "variants": [],
                "first_source_order": source.source_order,
                "entity_type": ingredient.get("entity_type", "ingredient"),
            }
            groups[identity.key] = group
        else:
            # A base material must not span multiple primary categories.  Every
            # crop family is homogeneous, so a mismatch is a data bug.
            if group["primary_category"] != ingredient.get("primary_category"):
                if group["primary_category"] and ingredient.get("primary_category"):
                    raise ValueError(
                        "基础材料跨主分类: "
                        f"{identity.name}: {group['primary_category']} vs "
                        f"{ingredient.get('primary_category')}"
                    )
            for kind in _kind_membership(ingredient, source):
                if kind not in group["kinds"]:
                    group["kinds"].append(kind)
        group["variants"].append(variant)

    materials: list[dict[str, Any]] = []
    for group in groups.values():
        variants = _sort_variants(group["variants"])
        qualities = sort_qualities({variant.quality_key for variant in variants})
        colors = sort_colors(
            [color for variant in variants for color in variant.colors]
        )
        acquisitions = list(
            OrderedDict.fromkeys(
                variant.acquisition
                for variant in variants
                if variant.acquisition
            )
        )
        slot_labels: list[str] = []
        slot_conditions: list[str] = []
        for variant in variants:
            for slot in variant.recipe_slots:
                slot_name = slot.get("slot_name")
                condition = slot.get("condition")
                if slot_name and slot_name not in slot_labels:
                    slot_labels.append(str(slot_name))
                if condition and condition not in slot_conditions:
                    slot_conditions.append(str(condition))

        base_icon = _choose_base_icon(variants, group["name"])
        base_href = _choose_base_href(
            BaseIdentity(
                key=group["id"],
                name=group["name"],
                kind=group["base_kind"],
                href=group.get("href"),
            ),
            variants,
        )
        placeholder = _build_placeholder(
            BaseIdentity(key=group["id"], name=group["name"], kind=group["base_kind"])
        )
        aliases = list(
            OrderedDict.fromkeys(
                [group["name"], *MATERIAL_ALIASES.get(group["name"], [])]
            )
        )
        material = {
            "id": group["id"],
            "name": group["name"],
            "aliases": aliases,
            "base_kind": group["base_kind"],
            "primary_category": group["primary_category"],
            "kinds": [kind for kind in KIND_IDS if kind in group["kinds"]],
            "source_url": base_href,
            "icon": f"ingredients/{base_icon}" if base_icon else None,
            "placeholder": placeholder,
            "variant_count": len(variants),
            "colors": colors,
            "qualities": qualities,
            "quality_range_label": _quality_range_label(qualities),
            "acquisition_values": acquisitions,
            "recipe_slots": slot_labels,
            "recipe_conditions": slot_conditions,
            "first_source_order": group["first_source_order"],
            "search_text": search_blob(
                [
                    group["name"],
                    *aliases,
                    *[variant.name for variant in variants],
                    *colors,
                    *[quality_label(key) for key in qualities],
                    *slot_labels,
                    *slot_conditions,
                ]
            ),
            "variants": [
                {
                    "id": f"{group['id']}::{variant.name}",
                    "name": variant.name,
                    "quality": variant.quality_key,
                    "quality_raw": variant.quality_raw,
                    "quality_label": quality_label(variant.quality_key),
                    "colors": variant.colors,
                    "color_labels": [
                        {"key": color, "label": _color_display(color)}
                        for color in variant.colors
                    ],
                    "acquisition": variant.acquisition,
                    "tags": variant.tags,
                    "recipe_slots": variant.recipe_slots,
                    "source_url": variant.href,
                    "icon": (
                        f"ingredients/{variant.icon_file}"
                        if variant.icon_file
                        else None
                    ),
                    "placeholder": placeholder,
                    "search_text": search_blob(
                        [
                            variant.name,
                            group["name"],
                            *variant.tags,
                            *variant.colors,
                            quality_label(variant.quality_key),
                            *[
                                str(slot.get("slot_name") or "")
                                for slot in variant.recipe_slots
                            ],
                        ]
                    ),
                }
                for variant in variants
            ],
        }
        materials.append(material)

    materials.sort(key=_base_sort_key)
    for index, material in enumerate(materials):
        material["order"] = index
        # Search text includes category labels after sorting-independent build.
        material["search_text"] = search_blob(
            [
                material["search_text"],
                *material["kinds"],
                material["primary_category"] or "",
            ]
        )

    category_counts = {
        category["id"]: sum(
            1 for material in materials if material_in_category(material, category["id"])
        )
        for category in CATEGORY_DEFS
    }
    categories = []
    for category in CATEGORY_DEFS:
        item = dict(category)
        item["count"] = category_counts[item["id"]]
        categories.append(item)

    duplicate_names = _duplicates([material["name"] for material in materials])
    report = {
        "input_ingredients": len(variant_names),
        "base_materials": len(materials),
        "unresolved_source_names": unresolved,
        "duplicate_base_names": duplicate_names,
        "base_kind_counts": _count_by(materials, "base_kind"),
        "primary_category_counts": _count_by(materials, "primary_category"),
        "category_counts": category_counts,
        "variant_count_distribution": _count_by(
            [{"count": material["variant_count"]} for material in materials],
            "count",
        ),
        "materials_without_icon": [
            material["name"] for material in materials if not material["icon"]
        ],
        "materials_without_source_url": [
            material["name"] for material in materials if not material["source_url"]
        ],
        "single_variant_materials": sum(
            1 for material in materials if material["variant_count"] == 1
        ),
        "rules_file": (rules or {}).get("rules_file"),
        "first_twenty": [
            {
                "name": material["name"],
                "kind": material["base_kind"],
                "primary_category": material["primary_category"],
                "count": material["variant_count"],
                "qualities": material["qualities"],
                "colors": material["colors"],
                "icon": material["icon"],
                "variants": [variant["name"] for variant in material["variants"]],
            }
            for material in materials[:20]
        ],
    }
    return materials, report


def material_in_category(material: Mapping[str, Any], category_id: str) -> bool:
    if category_id == "全部":
        return True
    if category_id == "其他":
        return not material.get("primary_category")
    primary = material.get("primary_category")
    if category_id == primary:
        return True
    return category_id in (material.get("kinds") or [])


def build_catalog(
    ingredients: Iterable[Mapping[str, Any]],
    sources: Mapping[str, SourceRecord],
    rules: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    materials, report = aggregate_materials(ingredients, sources, rules)
    category_counts = {
        category["id"]: sum(
            1 for material in materials if material_in_category(material, category["id"])
        )
        for category in CATEGORY_DEFS
    }
    categories = []
    for category in CATEGORY_DEFS:
        item = dict(category)
        item["count"] = category_counts[item["id"]]
        categories.append(item)
    return {
        "schema_version": SCHEMA_VERSION,
        "categories": categories,
        "materials": materials,
        "stats": {
            "ingredients": len({variant["name"] for material in materials for variant in material["variants"]}),
            "materials": len(materials),
            "variants": sum(material["variant_count"] for material in materials),
            **category_counts,
        },
        "report": report,
    }


def _color_display(color: str) -> str:
    return {
        "红色": "红色",
        "黄色": "黄色",
        "绿色": "绿色",
        "蓝色": "蓝色",
        "紫色": "紫色",
    }.get(color, color)


def _count_by(items: Iterable[Mapping[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = item.get(key)
        label = str(value) if value is not None else "null"
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])))


def _duplicates(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)
    return duplicates


def make_search_index(materials: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Return serialisable search rows for the UI layer."""

    rows = []
    for material in materials:
        rows.append(
            {
                "id": material["id"],
                "name": material["name"],
                "blob": normalize_query(material["search_text"]),
            }
        )
    return rows
