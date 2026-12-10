"""Search, simplified/traditional normalisation and filter combinations."""

from __future__ import annotations

from pathlib import Path

import pytest

from data_loader import Catalog
from text_utils import normalize_query

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.load(ROOT / "data" / "materials.json")


def _names(materials) -> set[str]:
    return {material.name for material in materials}


def test_simplified_traditional_search(catalog: Catalog) -> None:
    assert _names(catalog.filter_materials(query="菠萝")) == {"菠萝", "海菠萝"}
    assert _names(catalog.filter_materials(query="凤梨")) == {"菠萝", "海菠萝"}
    assert _names(catalog.filter_materials(query="鳳梨")) == {"菠萝", "海菠萝"}
    assert "土豆" in _names(catalog.filter_materials(query="土豆"))
    assert "土豆" in _names(catalog.filter_materials(query="馬鈴薯"))
    assert "番茄" in _names(catalog.filter_materials(query="西红柿"))
    assert "番茄" in _names(catalog.filter_materials(query="奇異番茄"))
    assert "卷心菜" in _names(catalog.filter_materials(query="高麗菜"))
    assert "朱顶红" in _names(catalog.filter_materials(query="孤挺花"))
    assert "大花马齿苋" in _names(catalog.filter_materials(query="松葉牡丹"))
    assert "平菇" in _names(catalog.filter_materials(query="秀珍菇"))
    assert "水稻" in _names(catalog.filter_materials(query="稻米"))
    assert "牛油果" in _names(catalog.filter_materials(query="酪梨"))
    assert "玫瑰鿕" in _names(catalog.filter_materials(query="玫瑰斑馬魚"))


def test_alias_normalisation_is_simplified_on_both_sides() -> None:
    assert normalize_query("鳳梨") == normalize_query("菠萝")
    assert normalize_query("馬鈴薯") == normalize_query("土豆")
    assert normalize_query("高麗菜") == normalize_query("卷心菜")
    assert normalize_query("孤挺花") == normalize_query("朱顶红")
    assert normalize_query("松葉牡丹") == normalize_query("大花马齿苋")
    assert normalize_query("西红柿") == normalize_query("番茄")


def test_category_filters(catalog: Catalog) -> None:
    assert len(catalog.filter_materials(category_id="水果")) == 11
    assert len(catalog.filter_materials(category_id="鱼")) == 141
    assert len(catalog.filter_materials(category_id="淡水鱼")) == 66
    assert len(catalog.filter_materials(category_id="海鲜")) == 79
    assert len(catalog.filter_materials(category_id="其他")) == 4
    assert catalog.filter_materials(category_id="水果/鲜花") == []


def test_quality_filter_keeps_base_cards_with_matching_variant(catalog: Catalog) -> None:
    gold = catalog.filter_materials(quality="gold")
    assert "番茄" in _names(gold)
    assert "肉" not in _names(gold)
    purple = catalog.filter_materials(quality="purple")
    assert "奇异番茄" in {
        variant.name
        for material in purple
        if material.name == "番茄"
        for variant in material.variants
    }


def test_color_filter(catalog: Catalog) -> None:
    blue = catalog.filter_materials(color="蓝色")
    assert "蓝莓" in _names(blue)
    assert "番茄" not in _names(blue)
    red = catalog.filter_materials(color="红色")
    assert "番茄" in _names(red)
    assert "草莓" in _names(red)


def test_combined_filters(catalog: Catalog) -> None:
    results = catalog.filter_materials(
        category_id="蔬菜", query="番茄", quality="purple", color="红色"
    )
    assert _names(results) == {"番茄"}
    assert catalog.matching_variant_count(results, quality="purple", color="红色") == 2


def test_empty_result(catalog: Catalog) -> None:
    assert catalog.filter_materials(query="不存在的食材") == []
    assert catalog.filter_materials(category_id="水果", query="番茄") == []


def test_catalog_validation(catalog: Catalog) -> None:
    assert catalog.validate() == []
