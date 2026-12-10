#!/usr/bin/env python3
"""Independent validation of the generated catalog and bundled assets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from app_paths import asset_path  # noqa: E402
from data_loader import Catalog  # noqa: E402
from recipe_loader import RecipeBook  # noqa: E402


def _check_recipe_assets(
    book: RecipeBook, errors: list[str]
) -> tuple[int, int, int]:
    icons: set[str] = set()
    placeholders: set[str] = set()
    missing: set[str] = set()
    for recipe in book.recipes:
        for source in (recipe.icon_source, recipe.type_icon):
            if source:
                icons.add(source)
                path = asset_path(source)
                if path is None or not path.is_file():
                    missing.add(source)
        path = asset_path(recipe.utensil_icon)
        if recipe.utensil_icon:
            icons.add(recipe.utensil_icon)
            if path is None or not path.is_file():
                missing.add(recipe.utensil_icon)
        for slot in recipe.slots:
            if slot.icon:
                icons.add(slot.icon)
                path = asset_path(slot.icon)
                if path is None or not path.is_file():
                    missing.add(slot.icon)
            if slot.placeholder:
                placeholders.add(slot.placeholder)
                path = asset_path(slot.placeholder)
                if path is None or not path.is_file():
                    missing.add(slot.placeholder)
    if missing:
        errors.append(f"缺少料理图标: {sorted(missing)[:10]}")
    return len(icons), len(placeholders), len(missing)


def _check_recipe_assets_dir(errors: list[str]) -> tuple[int, int]:
    dishes = asset_path("dishes")
    utensils = asset_path("utensils")
    dish_files = sorted(dishes.glob("*.svg")) if dishes else []
    utensil_files = sorted(utensils.glob("*.svg")) if utensils else []
    if len(dish_files) != 9:
        errors.append(f"assets/dishes 应有 9 个图标，实际 {len(dish_files)}")
    if len(utensil_files) != 4:
        errors.append(f"assets/utensils 应有 4 个图标，实际 {len(utensil_files)}")
    return len(dish_files), len(utensil_files)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate data/materials.json and icons")
    parser.add_argument("--catalog", type=Path, default=ROOT / "data" / "materials.json")
    args = parser.parse_args()

    catalog = Catalog.load(args.catalog)
    errors = catalog.validate()
    if any(category.id.replace(" ", "") == "水果/鲜花" for category in catalog.categories):
        errors.append("组合菜谱条件不能出现在种类导航中")
    for material in catalog.materials:
        if any(kind.replace(" ", "") == "水果/鲜花" for kind in material.kinds):
            errors.append(f"材料种类仍含组合条件: {material.name}")
    missing_icons: list[str] = []
    missing_placeholders: list[str] = []
    icon_count = 0
    placeholder_count = 0

    for material in catalog.materials:
        if material.icon:
            path = asset_path(material.icon)
            icon_count += 1
            if path is None or not path.is_file():
                missing_icons.append(material.icon)
        if material.placeholder:
            path = asset_path(material.placeholder)
            placeholder_count += 1
            if path is None or not path.is_file():
                missing_placeholders.append(material.placeholder)
        for variant in material.variants:
            if variant.icon:
                path = asset_path(variant.icon)
                icon_count += 1
                if path is None or not path.is_file():
                    missing_icons.append(variant.icon)

    if missing_icons:
        errors.append(f"缺少图标: {sorted(set(missing_icons))[:10]}")
    if missing_placeholders:
        errors.append(f"缺少占位图: {sorted(set(missing_placeholders))[:10]}")

    report_path = ROOT / "data" / "build_report.json"
    if report_path.is_file():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        validation = report.get("validation", {})
        if not validation.get("ok", False):
            errors.append(f"build_report 校验失败: {validation.get('errors')}")

    book = RecipeBook.load()
    recipe_errors = book.validate()
    errors.extend(f"料理数据: {error}" for error in recipe_errors)
    recipe_icons, recipe_placeholders, missing_recipe_icons = _check_recipe_assets(
        book, errors
    )
    dish_icons, utensil_icons = _check_recipe_assets_dir(errors)
    recipe_stats = book.stats
    if recipe_stats["recipes"] != 156:
        errors.append(f"料理数量应为 156，实际 {recipe_stats['recipes']}")
    if recipe_stats["slots"] != 411:
        errors.append(f"原料槽位应为 411，实际 {recipe_stats['slots']}")
    if recipe_stats["special"] != 20:
        errors.append(f"特殊配方应为 20，实际 {recipe_stats['special']}")
    real_icons = [r.icon for r in book.recipes if r.icon and r.icon.lower().endswith(".png")]
    if len(real_icons) != len(book.recipes):
        errors.append(f"料理真图匹配不足: {len(real_icons)}/{len(book.recipes)}")
    report_path = ROOT / "data" / "recipes_report.json"
    if report_path.is_file():
        recipe_report = json.loads(report_path.read_text(encoding="utf-8"))
        image_report = recipe_report.get("dish_images") or {}
        if image_report.get("matched") != len(book.recipes) or image_report.get("unmatched"):
            errors.append(f"料理真图报告不完整: {image_report.get('matched')}/{len(book.recipes)}")
        cross_check = recipe_report.get("cross_check") or {}
        if cross_check.get("mismatches"):
            errors.append(f"recipes_report 交叉校验失败: {cross_check['mismatches']}")
        filtered = cross_check.get("filtered") or {}
        if filtered.get("included_slots") != 382:
            errors.append(
                "recipes_report 收录槽位应为 382，实际 "
                f"{filtered.get('included_slots')}"
            )
        if filtered.get("excluded") != 20:
            errors.append(
                f"recipes_report 排除料理应为 20，实际 {filtered.get('excluded')}"
            )
    else:
        errors.append("缺少 data/recipes_report.json")

    print("=== 图鉴数据检查 ===")
    print(f"基础材料: {catalog.stats.get('materials')}")
    print(f"子变种:   {catalog.stats.get('variants')}")
    print(f"图标引用: {icon_count}（唯一文件 {len({m.icon for m in catalog.materials if m.icon})} 个母卡图标）")
    print(f"占位图引用: {placeholder_count}")
    print(f"分类:     {len(catalog.categories)}")
    print("=== 料理数据检查 ===")
    print(f"料理:     {recipe_stats['recipes']}（特殊配方 {recipe_stats['special']}）")
    print(f"原料槽位: {recipe_stats['slots']}")
    print(f"分类/类型: {len(recipe_stats['categories'])} / {len(recipe_stats['types'])}")
    print(f"品质:     {recipe_stats['qualities']}")
    print(f"厨具:     {recipe_stats['utensils']}")
    print(f"料理图标: {recipe_icons} 个引用 / 占位图 {recipe_placeholders} 个")
    print(f"料理真图: {len(real_icons)}/{len(book.recipes)}")
    print(f"图标目录: dishes {dish_icons} / utensils {utensil_icons}")
    if book.warnings:
        print(f"料理数据提示: {len(book.warnings)} 条")
        for warning in book.warnings[:5]:
            print(f" · {warning}")
    if errors:
        print("\nFAIL")
        for error in errors:
            print(f" - {error}")
        return 1
    print("\nPASS · 数据与资源完整")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
