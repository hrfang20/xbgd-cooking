#!/usr/bin/env python3
"""Build ``data/recipes.json`` from the hand-maintained recipe workbook.

The workbook ``星布谷地菜谱整理.xlsx`` is the human source of truth: one row per
dish, with up to four ingredient slots whose *font colour* encodes a quality or
colour requirement (purple = rare, gold = special, red / yellow / green / blue =
colour).  This script:

* parses all 156 rows (no recipe is dropped - special rows are modelled),
* resolves each ingredient slot against ``data/materials.json`` so the UI can
  reuse the real ingredient artwork,
* keeps the quality / colour requirement of every slot, and
* cross-checks the result against the earlier ``recipes_filtered.json`` and
  ``recipe_extraction.json`` artefacts before writing the final catalogue.

Usage::

    python scripts/build_recipes.py
    python scripts/build_recipes.py --check   # validate without rewriting
"""

from __future__ import annotations

import argparse
import json
import re
import html
import shutil
import sys
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data_loader import Catalog  # noqa: E402
from text_utils import to_simplified  # noqa: E402

WORKBOOK = ROOT / "星布谷地菜谱整理.xlsx"
OUTPUT = ROOT / "data" / "recipes.json"
REPORT = ROOT / "data" / "recipes_report.json"
FILTERED = ROOT / "recipes_filtered.json"
EXTRACTION = ROOT / "recipe_extraction.json"
ASSETS = ROOT / "assets"
DISH_PAGE = ROOT / "料理｜木木｜星布谷地攻略.html"
DISH_FILES = ROOT / "料理｜木木｜星布谷地攻略_files"
NAME_ALIASES = {
    "三色果米糕":"三色果米制糕点", "乡野粥":"乡村风味粥", "卡拉红汁炖肉":"卡拉红酱炖肉",
    "四时蔬果汤":"四季蔬果汤", "塔法果一杯":"塔法果昔", "多果流彩拌饭":"多果流彩捞饭",
    "奇迹盛宴大烤串":"奇迹盛宴大串烧", "奇迹盛宴炸串碗":"奇迹盛宴串炸碗",
    "家常什锦饮":"家常什锦饮品", "恰卡贝羹":"恰卡拉卡贝羹",
    "梦幻什锦饮":"梦幻什锦饮品", "梦幻冲击土豆派":"梦幻冲击马铃薯派",
    "梦幻流心菠萝挞":"梦幻流心凤梨塔", "梦幻番茄汤汁面":"梦幻番茄汤面",
    "梦幻茄盒丸子宴":"梦幻茄鲞丸子宴", "梦幻草莓奶蛋糕":"梦幻草莓奶油蛋糕",
    "海岸风情烤串":"海岸风情串烧", "海鲜大铺面":"综合海鲜面",
    "炽汁多果烤串":"炽汁多果串烧", "烈火菠萝":"烈火萝萝",
    "珍稀什锦饮":"珍稀什锦饮品", "珍蟹腌笋鲜":"珍蟹腌笃鲜",
    "甘蔬米酿":"甘蔬米酪", "田园蔬蓉披萨":"田园蔬荟披萨",
    "番笋红茉汤":"番笋红宋汤", "茄茄擂辣饭":"茄茄擂椒饭",
    "草莓奶蛋糕":"草莓奶油蛋糕", "菠萝烩饭":"凤梨烩饭",
    "蒜香流心奶面包":"蒜香流心奶油面包", "蔬山土豆泥":"蔬山马铃薯泥",
    "蔬风烤鱼":"蔬食风烤鱼", "蘑菇果蔬烤串":"蕈菇果蔬串烧",
    "露营方便烤鱼":"露营简易烤鱼", "香米糕":"香米制糕点", "鲜笋鱼汤":"鲜笃鱼汤",
}

def _page_icons() -> dict[str, str]:
    if not DISH_PAGE.is_file():
        raise FileNotFoundError(DISH_PAGE)
    source = DISH_PAGE.read_text(encoding="utf-8")
    entries = re.findall(
        r'<img src="\./料理｜木木｜星布谷地攻略_files/(d\d+\.png)"[^>]*>.*?'
        r'<span class="band"[^>]*><b[^>]*>([^<]+)</b>', source, re.S,
    )
    result: dict[str, str] = {}
    for filename, raw_name in entries:
        name = _simplify(html.unescape(raw_name))
        if name in result and result[name] != filename:
            raise ValueError(f"ambiguous dish art: {name}")
        if not (DISH_FILES / filename).is_file():
            raise FileNotFoundError(DISH_FILES / filename)
        result[name] = filename
    if not result:
        raise ValueError("dish page contains no named dish images")
    return result

CATEGORY_ORDER = [
    ("简单菜谱", "simple", "简单"),
    ("招牌菜谱", "signature", "招牌"),
    ("宴客菜谱", "banquet", "宴客"),
    ("秘制菜谱", "secret", "秘制"),
    ("生日菜谱", "birthday", "生日"),
    ("奇迹盛宴", "feast", "奇迹盛宴"),
    ("神秘菜谱", "mystery", "神秘"),
]

TYPE_ORDER = [
    ("主食", "staple"),
    ("汤羹", "soup"),
    ("炖菜", "stew"),
    ("炒菜", "stirfry"),
    ("烧烤", "grill"),
    ("炸物", "fried"),
    ("甜点", "dessert"),
    ("饮品", "drink"),
    ("神秘菜肴", "mystery_dish"),
]

TYPE_KEYS = {label: key for label, key in TYPE_ORDER}
TYPE_ICONS = {
    "主食": "dishes/staple.svg",
    "汤羹": "dishes/soup.svg",
    "炖菜": "dishes/stew.svg",
    "炒菜": "dishes/stirfry.svg",
    "烧烤": "dishes/grill.svg",
    "炸物": "dishes/fried.svg",
    "甜点": "dishes/dessert.svg",
    "饮品": "dishes/drink.svg",
    "神秘菜肴": "dishes/mystery.svg",
}

QUALITY_ORDER = [("普通", "normal"), ("稀有", "rare"), ("珍贵", "legendary")]

UTENSIL_ORDER = [
    ("煮锅", "pot"),
    ("烤箱", "oven"),
    ("榨汁机", "juicer"),
    ("通用", "universal"),
]
UTENSIL_ICONS = {
    "煮锅": "utensils/pot.svg",
    "烤箱": "utensils/oven.svg",
    "榨汁机": "utensils/juicer.svg",
    "通用": "utensils/universal.svg",
}

#: workbook font colour -> requirement.  Verified against all 382 filled slots.
STYLE_REQUIREMENTS = {
    "FF554B3E": None,
    "FF8240BA": ("quality", "purple", "紫色稀有"),
    "FFA76100": ("quality", "gold", "金色特等"),
    "FFC83F31": ("color", "red", "红色"),
    "FFB69000": ("color", "yellow", "黄色"),
    "FF228452": ("color", "green", "绿色"),
    "FF3077B8": ("color", "blue", "蓝色"),
}

#: Generic food classes that have no single raster ingredient in the catalogue.
GENERIC_CLASSES = {
    "蔬菜": ("placeholders/vegetable.svg", "蔬菜"),
    "水果": ("placeholders/fruit.svg", "水果"),
    "鲜花": ("placeholders/flower.svg", "鲜花"),
    "谷物": ("placeholders/grain.svg", "谷物"),
    "鱼类": ("placeholders/fish.svg", "鱼类"),
    "鱼": ("placeholders/fish.svg", "鱼"),
    "海鱼": ("placeholders/fish.svg", "海鱼"),
    "淡水鱼": ("placeholders/fish.svg", "淡水鱼"),
    "海鲜": ("placeholders/seafood.svg", "海鲜"),
    "贝类": ("placeholders/seafood.svg", "贝类"),
    "虾类": ("placeholders/seafood.svg", "虾类"),
    "蟹类": ("placeholders/seafood.svg", "蟹类"),
    "蘑菇": ("placeholders/mushroom.svg", "蘑菇"),
    "肉": ("placeholders/meat.svg", "肉"),
    "蛋": ("placeholders/egg.svg", "蛋"),
    "奶": ("placeholders/milk.svg", "奶"),
}

ANY_TYPE_RE = re.compile(r"^任意(?P<kind>.+?)类$")


def _simplify(value: object) -> str:
    return to_simplified(str(value).strip()) if value is not None else ""


def _read_workbook(path: Path) -> list[dict]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=True)
    sheet = workbook["Sheet1"]
    rows: list[dict] = []
    for row_index in range(3, sheet.max_row + 1):
        category = sheet.cell(row=row_index, column=1).value
        if not category:
            continue
        slots = []
        for column in range(5, 9):
            cell = sheet.cell(row=row_index, column=column)
            text = _simplify(cell.value)
            if not text:
                continue
            rgb = None
            try:
                rgb = cell.font.color.rgb if cell.font.color else None
            except AttributeError:  # pragma: no cover - defensive
                rgb = None
            slots.append(
                {
                    "index": column - 4,
                    "label": f"原料{column - 4}",
                    "text": text,
                    "font_rgb": rgb,
                }
            )
        rows.append(
            {
                "source_row": row_index,
                "category": _simplify(category),
                "quality": _simplify(sheet.cell(row=row_index, column=2).value),
                "name": _simplify(sheet.cell(row=row_index, column=3).value),
                "dish_type": _simplify(sheet.cell(row=row_index, column=4).value),
                "utensil": _simplify(sheet.cell(row=row_index, column=9).value),
                "energy_raw": sheet.cell(row=row_index, column=10).value,
                "slots": slots,
            }
        )
    return rows


class IngredientIndex:
    """Resolve workbook slot text to catalogue artwork."""

    def __init__(self, catalog: Catalog) -> None:
        self._exact: dict[str, tuple[str, str, str]] = {}
        self._loose: dict[str, tuple[str, str, str]] = {}
        self._names: list[tuple[str, tuple[str, str, str]]] = []
        for material in catalog.materials:
            target = (
                material.icon or material.placeholder or "",
                material.placeholder or "placeholders/missing.svg",
                material.name,
            )
            self._register(material.name, target)
            for alias in material.source_names or []:
                self._register(alias, target)
            for alias in material.aliases or []:
                self._register(alias, target)
            for variant in material.variants:
                vtarget = (
                    variant.icon or material.icon or "",
                    variant.placeholder
                    or material.placeholder
                    or "placeholders/missing.svg",
                    variant.name,
                )
                self._register(variant.name, vtarget)
                for alias in variant.source_names or []:
                    self._register(alias, vtarget)
        for text, target in self._exact.items():
            if 1 < len(text) <= 6:
                self._names.append((text, target))
        self._names.sort(key=lambda item: len(item[0]), reverse=True)

    def _register(self, name: object, target: tuple[str, str, str]) -> None:
        text = _simplify(name)
        if not text:
            return
        self._exact.setdefault(text, target)
        self._loose.setdefault(text.replace(" ", ""), target)

    def resolve(self, text: str) -> dict | None:
        raw = _simplify(text)
        key = raw.replace(" ", "")
        hit = self._exact.get(raw) or self._loose.get(key)
        if hit is None:
            # Longest containment match: 龙虾 -> 螯龙虾, 海鱼 -> 蓝鳍海鱼 ...
            for name, target in self._names:
                if name in raw or raw in name:
                    hit = target
                    break
        if hit is None:
            generic = GENERIC_CLASSES.get(raw)
            if generic is not None:
                icon, placeholder = generic
                return {
                    "icon": "",
                    "placeholder": icon,
                    "matched_name": "",
                    "match_type": "generic",
                }
            return None
        icon, placeholder, matched = hit
        return {
            "icon": icon,
            "placeholder": placeholder or "placeholders/missing.svg",
            "matched_name": matched,
            "match_type": "catalog",
        }


def _slot_kind(text: str) -> tuple[str, str, str, str]:
    """Return ``(kind, note, icon, placeholder)`` for a slot cell."""
    if text == "配方不明":
        return "unknown", "配方不明：具体原料未公开", "dishes/mystery.svg", ""
    if text == "素食/荤菜":
        return "either", "素食或荤菜均可满足", "", "placeholders/either.svg"
    if text == "水果/鲜花":
        return (
            "either_category",
            "水果或鲜花均可满足",
            "",
            "placeholders/fruit_flower.svg",
        )
    match = ANY_TYPE_RE.match(text)
    if match:
        kind = match.group("kind")
        icon = TYPE_ICONS.get(kind, "dishes/mystery.svg")
        return "any_type", f"任意{kind}：可自由搭配", icon, ""
    return "ingredient", "", "", ""


def _custom_icon(name: str, row: int) -> str:
    for stem in (name, f"recipe_{row}", f"row_{row}"):
        for suffix in (".webp", ".png", ".jpg", ".jpeg", ".svg"):
            candidate = ASSETS / "dishes" / f"{stem}{suffix}"
            if candidate.is_file():
                return f"dishes/{candidate.name}"
    return ""


def _quality_requirement(font_rgb: str | None) -> dict:
    style = (font_rgb or "").upper()
    requirement = STYLE_REQUIREMENTS.get(style)
    result = {
        "style_font_rgb": style,
        "quality_key": None,
        "quality_label": "",
        "color_key": None,
        "color_label": "",
    }
    if requirement is None:
        return result
    family, key, label = requirement
    if family == "quality":
        result["quality_key"] = key
        result["quality_label"] = label
    else:
        result["color_key"] = key
        result["color_label"] = label
    return result


def _energy(value: object) -> tuple[int | None, str]:
    if value is None:
        return None, "未标注"
    if isinstance(value, (int, float)):
        return int(value), str(int(value))
    text = _simplify(value)
    if not text:
        return None, "未标注"
    try:
        number = int(float(text))
    except ValueError:
        return None, text
    return number, str(number)


def build(*, copy_icons: bool = False) -> dict:
    catalog = Catalog.load()
    index = IngredientIndex(catalog)
    rows = _read_workbook(WORKBOOK)
    page_icons = _page_icons()
    image_matches: list[dict] = []
    image_missing: list[str] = []
    warnings: list[str] = []
    recipes: list[dict] = []

    for row in rows:
        name = row["name"]
        category = row["category"]
        dish_type = row["dish_type"]
        quality = row["quality"]
        utensil = row["utensil"]
        if category not in dict((label, key) for label, key, _ in CATEGORY_ORDER):
            warnings.append(f"row {row['source_row']}: unknown category {category!r}")
        if dish_type not in TYPE_KEYS:
            warnings.append(f"row {row['source_row']}: unknown dish type {dish_type!r}")
        if quality not in dict(QUALITY_ORDER):
            warnings.append(f"row {row['source_row']}: unknown quality {quality!r}")
        if utensil not in dict(UTENSIL_ORDER):
            warnings.append(f"row {row['source_row']}: unknown utensil {utensil!r}")

        category_key = next(
            (key for label, key, _ in CATEGORY_ORDER if label == category), "simple"
        )
        category_short = next(
            (short for label, _, short in CATEGORY_ORDER if label == category), category
        )
        quality_key = next(
            (key for label, key in QUALITY_ORDER if label == quality), "normal"
        )
        type_key = TYPE_KEYS.get(dish_type, "staple")
        utensil_key = next(
            (key for label, key in UTENSIL_ORDER if label == utensil), "universal"
        )
        energy, energy_label = _energy(row["energy_raw"])

        slots: list[dict] = []
        for raw_slot in row["slots"]:
            text = raw_slot["text"]
            kind, note, special_icon, special_placeholder = _slot_kind(text)
            requirement = _quality_requirement(raw_slot["font_rgb"])
            if kind == "ingredient":
                resolved = index.resolve(text)
                if resolved is None:
                    warnings.append(
                        f"row {row['source_row']}: unresolved ingredient {text!r}"
                    )
                    resolved = {
                        "icon": "",
                        "placeholder": "placeholders/missing.svg",
                        "matched_name": "",
                        "match_type": "missing",
                    }
                icon = resolved["icon"]
                placeholder = resolved["placeholder"]
                if resolved["match_type"] == "generic":
                    icon = ""
                matched_name = resolved["matched_name"]
                match_type = resolved["match_type"]
            else:
                icon = special_icon
                placeholder = special_placeholder
                matched_name = ""
                match_type = "special"
            slots.append(
                {
                    "index": raw_slot["index"],
                    "label": raw_slot["label"],
                    "name": text,
                    "kind": kind,
                    "note": note,
                    **requirement,
                    "icon": icon,
                    "placeholder": placeholder,
                    "matched_name": matched_name,
                    "match_type": match_type,
                }
            )
        if not slots:
            warnings.append(f"row {row['source_row']}: recipe without ingredients")

        special = any(
            slot["kind"] in {"unknown", "any_type", "either"} for slot in slots
        )
        notes: list[str] = []
        for slot in slots:
            if slot["kind"] != "ingredient" and slot["note"]:
                notes.append(f"{slot['label']} · {slot['note']}")
        if category == "奇迹盛宴" and not notes:
            notes.append("奇迹盛宴：可用任意类料理自由搭配")
        if category == "神秘菜谱" and not notes:
            notes.append("神秘菜谱：配方不明，效果待探索")

        search_bits = [
            name,
            category,
            category_short,
            quality,
            dish_type,
            utensil,
            energy_label,
        ]
        search_bits.extend(slot["name"] for slot in slots)
        search_bits.extend(slot["matched_name"] for slot in slots)
        search_text = " ".join(dict.fromkeys(bit for bit in search_bits if bit))

        page_name = NAME_ALIASES.get(name, name)
        image_file = page_icons.get(page_name)
        if image_file:
            icon_path = f"dishes/{image_file}"
            image_matches.append({"recipe": name, "page_name": page_name, "icon": icon_path})
            if copy_icons:
                destination = ASSETS / icon_path
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(DISH_FILES / image_file, destination)
        else:
            icon_path = _custom_icon(name, row["source_row"])
            image_missing.append(name)

        recipes.append(
            {
                "id": f"recipe:{row['source_row']:03d}",
                "source_row": row["source_row"],
                "name": name,
                "category": category,
                "category_key": category_key,
                "category_short": category_short,
                "quality": quality,
                "quality_key": quality_key,
                "quality_label": quality,
                "dish_type": dish_type,
                "type_key": type_key,
                "type_icon": TYPE_ICONS.get(dish_type, "dishes/staple.svg"),
                "utensil": utensil,
                "utensil_key": utensil_key,
                "utensil_icon": UTENSIL_ICONS.get(utensil, "utensils/universal.svg"),
                "energy": energy,
                "energy_label": energy_label,
                "icon": icon_path,
                "special": special,
                "notes": notes,
                "slots": slots,
                "search_text": search_text,
            }
        )

    counts_category = Counter(recipe["category"] for recipe in recipes)
    counts_type = Counter(recipe["dish_type"] for recipe in recipes)
    counts_quality = Counter(recipe["quality"] for recipe in recipes)
    counts_utensil = Counter(recipe["utensil"] for recipe in recipes)
    slot_count = sum(len(recipe["slots"]) for recipe in recipes)

    payload = {
        "schema_version": 1,
        "dish_images": {
            "page_entries": len(page_icons),
            "matched": len(image_matches),
            "unmatched": image_missing,
            "matches": image_matches,
        },
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {
            "workbook": WORKBOOK.name,
            "sheet": "Sheet1",
            "data_rows": len(rows),
            "ingredient_style_rules": {
                "FF8240BA": "紫色稀有品质",
                "FFA76100": "金色特等品质",
                "FFC83F31": "红色",
                "FFB69000": "黄色",
                "FF228452": "绿色",
                "FF3077B8": "蓝色",
            },
        },
        "categories": [
            {
                "key": key,
                "label": label,
                "short": short,
                "count": counts_category.get(label, 0),
            }
            for label, key, short in CATEGORY_ORDER
        ],
        "types": [
            {
                "key": key,
                "label": label,
                "icon": TYPE_ICONS[label],
                "count": counts_type.get(label, 0),
            }
            for label, key in TYPE_ORDER
        ],
        "qualities": [
            {"key": key, "label": label, "count": counts_quality.get(label, 0)}
            for label, key in QUALITY_ORDER
        ],
        "utensils": [
            {
                "key": key,
                "label": label,
                "icon": UTENSIL_ICONS[label],
                "count": counts_utensil.get(label, 0),
            }
            for label, key in UTENSIL_ORDER
        ],
        "counts": {
            "recipes": len(recipes),
            "special": sum(1 for recipe in recipes if recipe["special"]),
            "slots": slot_count,
            "categories": dict(counts_category),
            "types": dict(counts_type),
            "qualities": dict(counts_quality),
            "utensils": dict(counts_utensil),
        },
        "warnings": warnings,
        "recipes": recipes,
    }
    return payload


def _cross_check(payload: dict) -> dict:
    recipes = {recipe["name"]: recipe for recipe in payload["recipes"]}
    report: dict = {"filtered": None, "extraction": None, "mismatches": []}

    if FILTERED.is_file():
        data = json.loads(FILTERED.read_text(encoding="utf-8"))
        included = data.get("recipes", [])
        missing = [item["name"] for item in included if item["name"] not in recipes]
        excluded = data.get("excluded_recipes", [])
        special_missing = [
            item["name"]
            for item in excluded
            if item["name"] not in recipes or not recipes[item["name"]]["special"]
        ]
        slot_mismatch = 0
        included_slots = 0
        for item in included:
            mine = recipes.get(item["name"])
            if mine is None:
                continue
            included_slots += len(mine["slots"])
            if len(mine["slots"]) != len(item.get("slots") or []):
                slot_mismatch += 1
        report["filtered"] = {
            "source_recipes": data.get("counts", {}).get("source_recipes"),
            "included": len(included),
            "excluded": len(excluded),
            "included_slots": included_slots,
            "missing_in_new": missing,
            "excluded_not_special": special_missing,
            "slot_count_mismatch": slot_mismatch,
        }
        if missing:
            report["mismatches"].append(f"missing recipes: {missing}")
        if special_missing:
            report["mismatches"].append(f"excluded not marked special: {special_missing}")
        if slot_mismatch:
            report["mismatches"].append(f"{slot_mismatch} slot count mismatches")
        if included_slots != 382:
            report["mismatches"].append(
                f"included slot total {included_slots} != 382"
            )

    if EXTRACTION.is_file():
        raw = json.loads(EXTRACTION.read_text(encoding="utf-8"))
        names = {
            _simplify(entry.get("菜名"))
            for entry in raw
            if isinstance(entry, dict) and entry.get("菜名")
        }
        report["extraction"] = {
            "rows": len(raw),
            "named": len(names),
            "covered": len(names & set(recipes)),
        }
        uncovered = sorted(names - set(recipes))
        if uncovered:
            report["mismatches"].append(f"extraction names uncovered: {uncovered}")

    return report


def _validate(payload: dict) -> None:
    problems: list[str] = []
    recipes = payload["recipes"]
    if len(recipes) != 156:
        problems.append(f"expected 156 recipes, got {len(recipes)}")
    names = [recipe["name"] for recipe in recipes]
    if len(set(names)) != len(names):
        problems.append("duplicate recipe names")
    seen_rows = set()
    for recipe in recipes:
        if recipe["source_row"] in seen_rows:
            problems.append(f"duplicate row {recipe['source_row']}")
        seen_rows.add(recipe["source_row"])
        if not recipe["name"]:
            problems.append(f"row {recipe['source_row']}: empty name")
        if not recipe["slots"]:
            problems.append(f"row {recipe['source_row']}: no slots")
        if recipe["energy"] is None and recipe["energy_label"] != "未标注":
            problems.append(f"row {recipe['source_row']}: odd energy label")
        for slot in recipe["slots"]:
            if not slot["icon"] and not slot["placeholder"]:
                problems.append(
                    f"row {recipe['source_row']} slot {slot['index']}: no artwork"
                )
            if slot["kind"] != "ingredient" and not slot["note"]:
                problems.append(
                    f"row {recipe['source_row']} slot {slot['index']}: special without note"
                )
    total_slots = payload["counts"]["slots"]
    # 382 slots belong to the 136 plain recipes; the 20 special rows add the
    # 素食/荤菜, 任意*类 and 配方不明 placeholders (29 more).
    if total_slots != 411:
        problems.append(f"expected 411 slots, got {total_slots}")
    if problems:
        raise SystemExit("recipe validation failed:\n  " + "\n  ".join(problems))


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate only")
    args = parser.parse_args(list(argv) if argv is not None else None)

    payload = build(copy_icons=not args.check)
    _validate(payload)
    report = _cross_check(payload)
    payload["cross_check"] = report

    if args.check:
        print(
            "CHECK ok · %d recipes · %d slots · %d special"
            % (
                payload["counts"]["recipes"],
                payload["counts"]["slots"],
                payload["counts"]["special"],
            )
        )
        return 0

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    REPORT.write_text(
        json.dumps(
            {
                "generated_at": payload["generated_at"],
                "counts": payload["counts"],
                "dish_images": payload["dish_images"],
                "cross_check": report,
                "warnings": payload["warnings"],
                "special_recipes": [
                    {
                        "name": recipe["name"],
                        "category": recipe["category"],
                        "notes": recipe["notes"],
                    }
                    for recipe in payload["recipes"]
                    if recipe["special"]
                ],
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        "recipes=%d slots=%d special=%d -> %s"
        % (
            payload["counts"]["recipes"],
            payload["counts"]["slots"],
            payload["counts"]["special"],
            OUTPUT.relative_to(ROOT),
        )
    )
    for label, key, _ in CATEGORY_ORDER:
        print(f"  {label}: {payload['counts']['categories'].get(label, 0)}")
    for label, key in TYPE_ORDER:
        print(f"  {label}: {payload['counts']['types'].get(label, 0)}")
    for label, key in QUALITY_ORDER:
        print(f"  {label}: {payload['counts']['qualities'].get(label, 0)}")
    for label, key in UTENSIL_ORDER:
        print(f"  {label}: {payload['counts']['utensils'].get(label, 0)}")
    if payload["warnings"]:
        print(f"warnings: {len(payload['warnings'])}")
        for warning in payload["warnings"]:
            print(f"  - {warning}")
    if report["mismatches"]:
        print("cross-check mismatches:")
        for mismatch in report["mismatches"]:
            print(f"  - {mismatch}")
    else:
        print("cross-check: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
