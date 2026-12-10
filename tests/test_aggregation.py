"""Aggregation, official-name and catalog invariants."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pytest

from app_paths import asset_path
from data_loader import Catalog

ROOT = Path(__file__).resolve().parents[1]
TRADITIONAL_CHARS = re.compile(
    r"[鮮魚蝦龍貝膽穀蘋鳳蓮藍綠黃紅蘿蔔麥筍麗牽異豐碩夢價質種類級獲來這個開關圖鑑覽詳總數張閉啟動畫無資轉換尋篩選復錯誤載讀寫檔應該顯隱擴陰圓標籤別屬於範圍風後裡麼與為]"
)


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.load(ROOT / "data" / "materials.json")


def test_expected_counts(catalog: Catalog) -> None:
    assert catalog.stats["raw_ingredients"] == 482
    assert catalog.stats["materials"] == 266
    assert catalog.stats["variants"] == 482
    assert catalog.stats["multi_variant_materials"] == 32
    assert catalog.stats["official_unmatched"] == 25
    assert catalog.validate() == []


def test_every_variant_assigned_exactly_once(catalog: Catalog) -> None:
    names = [variant.name for material in catalog.materials for variant in material.variants]
    assert len(names) == 482
    assert len(set(names)) == 482


def test_tomato_is_one_base_material_with_nine_variants(catalog: Catalog) -> None:
    tomato = next(material for material in catalog.materials if material.name == "番茄")
    assert tomato.id == "crop:p458"
    assert tomato.variant_count == 9
    assert [variant.name for variant in tomato.variants] == [
        "瘦小番茄",
        "番茄",
        "奇异番茄",
        "丰硕番茄",
        "梦幻果王番茄",
        "梦粉果王番茄",
        "瑰黄果王番茄",
        "春翠果王番茄",
        "紫霓果王番茄",
    ]
    assert tomato.source_url.endswith("/planting/crops/p458/")
    assert tomato.icon == "ingredients/p458.png"


def test_official_different_terms(catalog: Catalog) -> None:
    expected = {
        "番茄": "番茄",
        "土豆": "土豆",
        "胡萝卜": "胡萝卜",
        "黄瓜": "黄瓜",
        "卷心菜": "卷心菜",
        "菠萝": "菠萝",
        "水稻": "水稻",
        "牛油果": "牛油果",
        "大花马齿苋": "大花马齿苋",
        "朱顶红": "朱顶红",
        "平菇": "平菇",
        "竹笋": "竹笋",
    }
    names = {material.name for material in catalog.materials}
    assert set(expected) <= names
    assert "高丽菜" not in names
    assert "马铃薯" not in names
    assert "凤梨" not in names
    assert "小黄瓜" not in names
    assert "酪梨" not in names
    assert "松叶牡丹" not in names
    assert "孤挺花" not in names
    assert "秀珍菇" not in names


def test_original_names_are_preserved_as_aliases(catalog: Catalog) -> None:
    expectations = {
        "土豆": {"馬鈴薯"},
        "卷心菜": {"高麗菜"},
        "菠萝": {"鳳梨"},
        "黄瓜": {"小黃瓜"},
        "牛油果": {"酪梨"},
        "大花马齿苋": {"松葉牡丹"},
        "朱顶红": {"孤挺花"},
        "平菇": {"秀珍菇"},
        "水稻": {"稻米"},
    }
    for name, old_names in expectations.items():
        material = next(item for item in catalog.materials if item.name == name)
        assert old_names <= set(material.aliases), name
        assert old_names <= set(material.source_names), name


def test_flower_families_group_by_flower_page(catalog: Catalog) -> None:
    lily = next(material for material in catalog.materials if material.name == "百合")
    assert lily.id == "flower:f5855"
    assert lily.variant_count == 6
    names = [variant.name for variant in lily.variants]
    assert "白百合" in names and "黑绒百合" in names
    zinnia = next(material for material in catalog.materials if material.name == "百日草")
    assert zinnia.variant_count == 2
    assert zinnia.icon is None
    assert zinnia.placeholder == "placeholders/flower.svg"
    assert [variant.name for variant in zinnia.variants] == ["橙百日草", "白百日草"]


def test_base_kind_distribution(catalog: Catalog) -> None:
    counts: dict[str, int] = {}
    for material in catalog.materials:
        counts[material.base_kind] = counts.get(material.base_kind, 0) + 1
    assert counts == {
        "crop": 18,
        "wild": 5,
        "flower": 15,
        "mushroom": 4,
        "fish": 141,
        "seafood": 79,
        "special": 4,
    }


def test_category_counts_and_hierarchy(catalog: Catalog) -> None:
    counts = {category.id: category.count for category in catalog.categories}
    assert counts["全部"] == 266
    assert counts["水果"] == 11
    assert "水果/鲜花" not in counts
    assert len(counts) == 16
    assert counts["鲜花"] == 15
    assert counts["蔬菜"] == 9
    assert counts["谷物"] == 3
    assert counts["菇类"] == 4
    assert counts["鱼"] == 141
    assert counts["淡水鱼"] == 66
    assert counts["海鱼"] == 59
    assert counts["海鲜"] == 79
    assert counts["虾"] == 16
    assert counts["蟹"] == 24
    assert counts["龙虾"] == 14
    assert counts["贝类"] == 12
    assert counts["海胆"] == 5
    assert counts["其他"] == 4

    fish = next(category for category in catalog.categories if category.id == "鱼")
    assert fish.kind == "primary"
    fresh = next(category for category in catalog.categories if category.id == "淡水鱼")
    assert fresh.parent == "鱼"


def test_fish_parent_contains_children_and_unlabelled_fish(catalog: Catalog) -> None:
    fish = [m for m in catalog.materials if m.primary_category == "鱼"]
    freshwater = [m for m in fish if "淡水鱼" in m.kinds]
    seawater = [m for m in fish if "海鱼" in m.kinds]
    unlabelled = [m for m in fish if "淡水鱼" not in m.kinds and "海鱼" not in m.kinds]
    assert len(fish) == 141
    assert len(freshwater) == 66
    assert len(seawater) == 59
    assert len(unlabelled) == 16
    assert "五色锦鲤" in {material.name for material in unlabelled}


def test_combined_condition_is_not_a_material_kind(catalog: Catalog) -> None:
    assert all("水果/鲜花" not in material.kinds for material in catalog.materials)
    apple = next(m for m in catalog.materials if m.name == "苹果")
    assert apple.kinds == ("水果",)
    assert "水果/鲜花" in apple.recipe_slots


def test_variant_attributes_and_slots(catalog: Catalog) -> None:
    tomato = next(material for material in catalog.materials if material.name == "番茄")
    strange = next(variant for variant in tomato.variants if variant.name == "奇异番茄")
    assert strange.quality == "purple"
    assert strange.quality_label == "紫色稀有品质"
    assert strange.colors == ("红色",)
    conditions = {slot.condition for slot in strange.recipe_slots}
    assert {"番茄", "紫色番茄", "蔬菜", "紫色蔬菜"} <= conditions

    special = next(material for material in catalog.materials if material.name == "肉")
    assert special.acquisition_values == ("商店购买",)
    assert special.placeholder == "placeholders/meat.svg"

    doctor = next(material for material in catalog.materials if material.name == "医生虾")
    assert doctor.primary_category == "海鲜"
    assert "虾" in doctor.kinds


def test_no_traditional_chinese_in_display_fields(catalog: Catalog) -> None:
    for material in catalog.materials:
        values = [
            material.name,
            material.primary_category or "",
            *material.kinds,
            material.quality_range_label,
            *material.colors,
            *material.recipe_slots,
            *material.recipe_conditions,
            *material.acquisition_values,
        ]
        values.extend(variant.name for variant in material.variants)
        for variant in material.variants:
            values.extend(
                [
                    variant.quality_label,
                    variant.quality_raw or "",
                    *variant.colors,
                    *variant.tags,
                    variant.acquisition or "",
                ]
            )
            for slot in variant.recipe_slots:
                values.extend(
                    [
                        slot.slot_name,
                        slot.condition,
                        slot.quality_requirement or "",
                        slot.color_requirement or "",
                    ]
                )
        joined = "\n".join(values)
        found = TRADITIONAL_CHARS.findall(joined)
        assert not found, f"{material.name}: {found} in {joined}"


def test_unmatched_is_reported_not_hidden() -> None:
    mapping = json.loads(
        (ROOT / "data" / "official_names.json").read_text(encoding="utf-8")
    )
    assert mapping["counts"]["unmatched"] == 25
    sources = {item["source"] for item in mapping["unmatched"]}
    assert {"橙百日草", "白百日草", "杏鮑菇", "奇力魚", "藍蟹", "磯沙蠶"} <= sources


def test_icon_boundaries_and_placeholder_assets(catalog: Catalog) -> None:
    iconless_variants = [
        variant
        for material in catalog.materials
        for variant in material.variants
        if not variant.icon
    ]
    assert len(iconless_variants) == 22
    assert {"橙百日草", "白百日草", "五色锦鲤", "肉", "蛋", "奶", "蕈菜"} <= {
        variant.name for variant in iconless_variants
    }
    for material in catalog.materials:
        if material.icon:
            path = asset_path(material.icon)
            assert path is not None and path.is_file(), material.icon
        placeholder = asset_path(material.placeholder)
        assert placeholder is not None and placeholder.is_file(), material.placeholder
        for variant in material.variants:
            if variant.icon:
                path = asset_path(variant.icon)
                assert path is not None and path.is_file(), variant.icon
            assert asset_path(variant.placeholder).is_file()


def test_build_report_passes() -> None:
    report = json.loads((ROOT / "data" / "build_report.json").read_text(encoding="utf-8"))
    assert report["validation"]["ok"] is True
    assert report["validation"]["assigned_variants"] == 482
    assert report["validation"]["missing_icon_files"] == []
    assert report["official_names"]["counts"]["variant_names"] == 482
