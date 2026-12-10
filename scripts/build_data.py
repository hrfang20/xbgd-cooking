#!/usr/bin/env python3
"""Build the aggregated ingredient catalog and copy local icons.

Usage
-----
    python scripts/build_data.py

The script only reads the original files in the repository root.  It writes
``data/materials.json``, ``data/build_report.json`` and the local image copies
under ``assets/ingredients``.  It never modifies the saved web page or the raw
JSON extracts.
"""

from __future__ import annotations

import argparse
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import sys
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from material_aggregator import (  # noqa: E402
    CATEGORY_DEFS,
    KIND_IDS,
    SourceRecord,
    aggregate_materials,
    material_in_category,
)
from text_utils import search_blob, to_simplified  # noqa: E402

DEFAULT_HTML = ROOT / "料理食材分類｜木木｜星布谷地攻略.html"
DEFAULT_ICON_DIR = ROOT / "料理食材分類｜木木｜星布谷地攻略_files"
DEFAULT_MAPPING = ROOT / "ingredient_mapping.json"
DEFAULT_OFFICIAL_NAMES = ROOT / "data" / "official_names.json"
DEFAULT_RULES = ROOT / "recipe_rules.json"
DEFAULT_OUTPUT = ROOT / "data" / "materials.json"
DEFAULT_REPORT = ROOT / "data" / "build_report.json"
DEFAULT_ASSET_ICONS = ROOT / "assets" / "ingredients"

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


class Node:
    __slots__ = ("tag", "attrs", "children")

    def __init__(self, tag: str = "", attrs: Iterable[tuple[str, str | None]] = ()):
        self.tag = tag
        self.attrs = {key: (value if value is not None else "") for key, value in attrs}
        self.children: list[Node | str] = []

    @property
    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())

    def text(self) -> str:
        parts: list[str] = []
        for child in self.children:
            parts.append(child if isinstance(child, str) else child.text())
        return "".join(parts).strip()

    def walk(self) -> Iterable["Node"]:
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.walk()

    def find_all(
        self, tag: str | None = None, classes: str | None = None
    ) -> list["Node"]:
        result = []
        for node in self.walk():
            if tag is not None and node.tag != tag:
                continue
            if classes is not None and classes not in node.classes:
                continue
            result.append(node)
        return result

    def first(self, tag: str | None = None, classes: str | None = None) -> "Node | None":
        for node in self.walk():
            if tag is not None and node.tag != tag:
                continue
            if classes is not None and classes not in node.classes:
                continue
            return node
        return None


class SavedPageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document")
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.stack[-1].children.append(Node(tag, attrs))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if data:
            self.stack[-1].children.append(data)


CARD_COUNT_RE = re.compile(r"(\d+)\s*種")


def parse_saved_page(path: Path) -> tuple[dict[str, SourceRecord], dict[str, Any]]:
    parser = SavedPageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    root = parser.root

    sections = [
        node
        for node in root.find_all(tag="section", classes="ing-sec")
        if node.attrs.get("id")
    ]
    if not sections:
        raise ValueError("网页中未找到 section.ing-sec")

    records: dict[str, SourceRecord] = {}
    section_counts: dict[str, int] = {}
    card_checks: list[dict[str, Any]] = []
    kind_order = 0

    for section in sections:
        section_id = section.attrs["id"]
        h2 = section.first(tag="h2")
        section_name = h2.text() if h2 else section_id
        cards = [
            node
            for node in section.walk()
            if node.tag == "article" and "ig" in node.classes
        ]
        section_counts[section_id] = len(cards)
        for card in cards:
            card_id = card.attrs.get("id", "")
            card_name = ""
            h3 = card.first(tag="h3")
            if h3:
                card_name = h3.text()
            data_ig = [name for name in (card.attrs.get("data-ig") or "").split("|") if name]
            opts = card.first(tag="ul", classes="opts")
            items = []
            if opts is not None:
                items = [node for node in opts.children if isinstance(node, Node) and node.tag == "li"]

            header = card.first(tag="header")
            header_text = header.text() if header else ""
            count_match = CARD_COUNT_RE.search(header_text)
            declared_count = int(count_match.group(1)) if count_match else None
            li_names = [item.attrs.get("data-ig-item") or item.text() for item in items]
            ok = (
                len(items) == len(data_ig)
                and li_names == data_ig
                and (declared_count is None or declared_count == len(data_ig))
            )
            card_checks.append(
                {
                    "section": section_id,
                    "card_id": card_id,
                    "card_name": card_name,
                    "declared_count": declared_count,
                    "data_count": len(data_ig),
                    "li_count": len(items),
                    "ok": ok,
                }
            )
            if not ok:
                raise ValueError(f"卡片结构校验失败: {section_id}/{card_id}")

            for item_index, item in enumerate(items):
                name = item.attrs.get("data-ig-item") or item.text()
                anchor = item.first(tag="a")
                image = item.first(tag="img")
                href = anchor.attrs.get("href") if anchor is not None else None
                src = image.attrs.get("src") if image is not None else None
                icon_file = Path(src).name if src else None
                record = records.get(name)
                if record is None:
                    record = SourceRecord(name=name, source_order=10**9)
                    records[name] = record
                if href and not record.href:
                    record.href = href
                if icon_file and not record.icon_file:
                    record.icon_file = icon_file
                if section_id == "sec-kind":
                    if card_id and card_id not in record.kind_cards:
                        record.kind_cards.append(card_id)
                    if record.source_order == 10**9:
                        record.source_order = kind_order
                kind_order += 1 if section_id == "sec-kind" else 0

    duplicate_names = [name for name, count in Counter(r.name for r in records.values()).items() if count > 1]
    if duplicate_names:
        raise ValueError(f"网页解析出现重复材料名: {duplicate_names[:10]}")

    meta = {
        "section_counts": section_counts,
        "card_checks": card_checks,
        "parsed_unique_names": len(records),
        "kind_sections": [section.attrs.get("id") for section in sections],
        "duplicate_names": duplicate_names,
    }
    return records, meta


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


OFFICIAL_TERM_REPLACEMENTS = {
    "高丽菜": "卷心菜",
    "马铃薯": "土豆",
    "凤梨": "菠萝",
    "小黄瓜": "黄瓜",
    "酪梨": "牛油果",
    "松叶牡丹": "大花马齿苋",
    "孤挺花": "朱顶红",
    "小理花": "小丽花",
    "秀珍菇": "平菇",
    "稻米": "水稻",
}


def official_term(text: str) -> str:
    value = to_simplified(str(text))
    for old, new in OFFICIAL_TERM_REPLACEMENTS.items():
        value = value.replace(old, new)
    return value


def apply_official_names(
    ingredients: list[dict[str, Any]],
    records: dict[str, SourceRecord],
    official: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, SourceRecord]]:
    """Rewrite raw source names and tags to official Simplified Chinese.

    The raw JSON/HTML remain untouched on disk.  This transformation happens
    in memory before aggregation so the rest of the app only ever sees official
    Simplified display names, while the original names are retained as aliases.
    """

    variant_names = official["variant_names"]
    category_map = official.get("category_map", {})
    missing = sorted(
        str(item["ingredient"])
        for item in ingredients
        if str(item["ingredient"]) not in variant_names
    )
    if missing:
        raise ValueError(f"官方名称映射缺少 {len(missing)} 条: {missing[:10]}")

    transformed: list[dict[str, Any]] = []
    for raw in ingredients:
        item = json.loads(json.dumps(raw, ensure_ascii=False))
        source_name = str(item["ingredient"])
        item["source_name"] = source_name
        item["ingredient"] = variant_names[source_name]

        primary = item.get("primary_category")
        if primary:
            item["primary_category"] = category_map.get(primary, official_term(primary))
        item["tags"] = [
            official_term(tag) for tag in item.get("tags") or []
        ]
        attrs = item.get("source_attributes") or {}
        if attrs.get("quality"):
            attrs["quality"] = official_term(attrs["quality"])
        if attrs.get("acquisition"):
            attrs["acquisition"] = official_term(attrs["acquisition"])
        attrs["color"] = [official_term(color) for color in attrs.get("color") or []]
        item["source_attributes"] = attrs
        for slot in item.get("recipe_slot_matches") or []:
            if slot.get("condition"):
                slot["condition"] = official_term(slot["condition"])
        transformed.append(item)

    new_records: dict[str, SourceRecord] = {}
    for old_name, record in records.items():
        new_name = variant_names.get(old_name, old_name)
        if new_name in new_records:
            raise ValueError(f"官方名称发生冲突: {old_name} / {new_name}")
        record.name = new_name
        new_records[new_name] = record
    return transformed, new_records


def augment_official_aliases(
    materials: list[dict[str, Any]], official: dict[str, Any]
) -> None:
    """Add original Traditional names to aliases and search haystacks."""

    old_by_new: dict[str, list[str]] = {}
    for old, new in official["variant_names"].items():
        old_by_new.setdefault(new, []).append(old)
    old_base_by_new: dict[str, list[str]] = {}
    for old, new in official["base_names"].items():
        old_base_by_new.setdefault(new, []).append(old)

    for material in materials:
        old_bases = old_base_by_new.get(material["name"], [])
        old_variants = [
            old
            for variant in material["variants"]
            for old in old_by_new.get(variant["name"], [])
        ]
        source_names = list(dict.fromkeys(old_bases + old_variants))
        material["source_names"] = source_names
        aliases = list(
            dict.fromkeys(
                [
                    *material.get("aliases", []),
                    *source_names,
                ]
            )
        )
        material["aliases"] = aliases
        material["search_text"] = search_blob(
            [material.get("search_text", ""), *source_names]
        )
        for variant in material["variants"]:
            olds = old_by_new.get(variant["name"], [])
            variant["source_names"] = olds
            variant["search_text"] = search_blob(
                [variant.get("search_text", ""), *olds]
            )


def copy_icons(
    records: Iterable[SourceRecord],
    icon_source_dir: Path,
    icon_target_dir: Path,
) -> tuple[list[str], list[str]]:
    if not icon_source_dir.is_dir():
        raise FileNotFoundError(f"图标目录不存在: {icon_source_dir}")
    icon_target_dir.mkdir(parents=True, exist_ok=True)
    # Remove only image files previously generated into the asset directory.
    for old in icon_target_dir.iterdir():
        if old.is_file() and old.suffix.lower() in {".png", ".webp", ".jpg", ".jpeg"}:
            old.unlink()

    filenames = sorted(
        {
            record.icon_file
            for record in records
            if record.icon_file
        }
    )
    copied: list[str] = []
    missing: list[str] = []
    for filename in filenames:
        source = icon_source_dir / filename
        if not source.is_file():
            missing.append(filename)
            continue
        shutil.copy2(source, icon_target_dir / filename)
        copied.append(filename)
    return copied, missing


def validate_catalog(
    catalog: dict[str, Any],
    records: dict[str, SourceRecord],
    raw_ingredients: list[dict[str, Any]],
    copied_icons: set[str],
    missing_icon_files: list[str],
) -> dict[str, Any]:
    materials = catalog["materials"]
    raw_names = {str(item["ingredient"]) for item in raw_ingredients}
    all_variants: list[str] = []
    errors: list[str] = []
    for material in materials:
        if not material["variants"]:
            errors.append(f"{material['name']} 没有子变种")
        all_variants.extend(variant["name"] for variant in material["variants"])
        if material["icon"]:
            icon_file = Path(material["icon"]).name
            if icon_file not in copied_icons:
                errors.append(f"{material['name']} 图标未复制: {icon_file}")
        if material["primary_category"] and material["primary_category"] not in KIND_IDS:
            errors.append(f"未知主分类: {material['name']} -> {material['primary_category']}")
    if len(all_variants) != len(set(all_variants)):
        duplicates = [name for name, count in Counter(all_variants).items() if count > 1]
        errors.append(f"子变种重复归属: {duplicates[:10]}")
    missing_raw = sorted(raw_names - set(all_variants))
    extra_raw = sorted(set(all_variants) - raw_names)
    if missing_raw:
        errors.append(f"未归类的原始材料: {missing_raw[:10]}")
    if extra_raw:
        errors.append(f"聚合结果包含未知材料: {extra_raw[:10]}")

    category_total = sum(
        category["count"] for category in catalog["categories"] if category["id"] in {"水果", "鮮花", "蔬菜", "穀物", "菇類", "魚", "海鮮", "其他"}
    )
    return {
        "ok": not errors,
        "errors": errors,
        "raw_ingredients": len(raw_names),
        "assigned_variants": len(all_variants),
        "unique_assigned_variants": len(set(all_variants)),
        "base_materials": len(materials),
        "single_variant_materials": sum(1 for material in materials if material["variant_count"] == 1),
        "multi_variant_materials": sum(1 for material in materials if material["variant_count"] > 1),
        "largest_groups": [
            {"name": material["name"], "count": material["variant_count"]}
            for material in sorted(materials, key=lambda item: item["variant_count"], reverse=True)[:10]
        ],
        "missing_icon_files": missing_icon_files,
        "materials_without_icon": [
            material["name"] for material in materials if not material["icon"]
        ],
        "materials_without_source_url": [
            material["name"] for material in materials if not material["source_url"]
        ],
        "category_primary_total": category_total,
        "html_parsed_names": len(records),
        "raw_names_not_in_html": sorted(raw_names - set(records)),
    }


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the aggregated ingredient catalog")
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML)
    parser.add_argument("--icons", type=Path, default=DEFAULT_ICON_DIR)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--official-names", type=Path, default=DEFAULT_OFFICIAL_NAMES)
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--asset-icons", type=Path, default=DEFAULT_ASSET_ICONS)
    parser.add_argument("--no-copy", action="store_true", help="Do not copy local icons")
    args = parser.parse_args()

    if not args.html.is_file():
        raise FileNotFoundError(f"找不到网页: {args.html}")
    if not args.mapping.is_file():
        raise FileNotFoundError(f"找不到 ingredient_mapping.json: {args.mapping}")
    if not args.official_names.is_file():
        raise FileNotFoundError(
            f"找不到官方名称映射: {args.official_names}\n"
            "请先运行 python scripts/update_official_names.py"
        )

    mapping_payload = load_json(args.mapping)
    raw_ingredients = mapping_payload["ingredients"]
    raw_source_names = [str(item["ingredient"]) for item in raw_ingredients]
    official = load_json(args.official_names)
    rules = load_json(args.rules) if args.rules.is_file() else {}
    records, html_meta = parse_saved_page(args.html)

    missing_in_html = sorted(
        {
            str(item["ingredient"])
            for item in raw_ingredients
            if item.get("provenance") == "saved_webpage"
        }
        - set(records)
    )
    if missing_in_html:
        raise ValueError(f"网页未解析到这些网页来源材料: {missing_in_html}")
    for item in raw_ingredients:
        if item.get("provenance") == "user_confirmation" and item["ingredient"] not in records:
            records[item["ingredient"]] = SourceRecord(
                name=item["ingredient"], source_order=10**8
            )

    raw_ingredients, records = apply_official_names(raw_ingredients, records, official)

    copied_icons: list[str] = []
    missing_icon_files: list[str] = []
    if not args.no_copy:
        copied_icons, missing_icon_files = copy_icons(
            records.values(), args.icons, args.asset_icons
        )

    materials, report = aggregate_materials(raw_ingredients, records, rules)
    # Recipe unions remain in recipe_slots, never in displayed material kinds.
    for material in materials:
        material["kinds"] = [kind for kind in material["kinds"] if kind in KIND_IDS]
        assert all(kind.replace(" ", "") != "水果/鲜花" for kind in material["kinds"])
    augment_official_aliases(materials, official)
    categories = [
        {**category, "count": sum(1 for material in materials if material_in_category(material, category["id"]))}
        for category in CATEGORY_DEFS
    ]
    variant_total = sum(material["variant_count"] for material in materials)
    catalog = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generator": "scripts/build_data.py",
        "source_page": args.html.name,
        "source_mapping": args.mapping.name,
        "source_official_names": args.official_names.name,
        "source_rules": args.rules.name if args.rules.is_file() else None,
        "categories": categories,
        "stats": {
            "raw_ingredients": len(raw_ingredients),
            "web_ingredients": sum(1 for item in raw_ingredients if item.get("provenance") == "saved_webpage"),
            "user_confirmed": sum(1 for item in raw_ingredients if item.get("provenance") == "user_confirmation"),
            "materials": len(materials),
            "variants": variant_total,
            "multi_variant_materials": sum(1 for material in materials if material["variant_count"] > 1),
            "official_unmatched": len(official.get("unmatched", [])),
            "official_manual_terms": len(official.get("manual_term_mappings", {})),
            "official_derived_names": len(official.get("derived_names", [])),
        },
        "materials": materials,
    }
    validation = validate_catalog(
        catalog,
        records,
        raw_ingredients,
        set(copied_icons),
        missing_icon_files,
    )
    report["html"] = html_meta
    report["validation"] = validation
    report["official_names"] = {
        "source": args.official_names.name,
        "counts": official.get("counts", {}),
        "unmatched": official.get("unmatched", []),
        "manual_term_mappings": official.get("manual_term_mappings", {}),
        "derived_names_count": len(official.get("derived_names", [])),
    }
    report["icon_copy"] = {
        "copied": len(copied_icons),
        "missing": missing_icon_files,
        "target": str(args.asset_icons.relative_to(ROOT)),
    }
    report["first_twenty"] = [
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
    ]

    write_json(args.output, catalog)
    write_json(args.report, report)

    print("=== 数据构建完成 ===")
    print(f"原始材料: {len(raw_ingredients)}  基础材料: {len(materials)}  子变种: {variant_total}")
    print("种类计数:")
    for category in categories:
        if category["kind"] in {"all", "primary", "intersection", "child", "other"}:
            indent = "  " if category.get("parent") else ""
            print(f"{indent}{category['label']}: {category['count']}")
    print(f"图标复制: {len(copied_icons)}  缺失图标: {len(missing_icon_files)}")
    print(f"校验: {'PASS' if validation['ok'] else 'FAIL'}")
    for error in validation["errors"]:
        print(f"  ERROR: {error}")
    print("\n=== 前 20 个基础材料 ===")
    for index, item in enumerate(report["first_twenty"], 1):
        print(
            f"{index:02d}. {item['name']} ×{item['count']}  "
            f"[{item['primary_category'] or item['kind']}] "
            f"{item['icon'] or '占位图'}\n    子项: {'、'.join(item['variants'])}"
        )
    print(f"\n数据: {args.output}")
    print(f"报告: {args.report}")
    return 0 if validation["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
