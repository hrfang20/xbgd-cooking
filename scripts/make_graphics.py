#!/usr/bin/env python3
"""Generate the hand-drawn flat SVG art used by the recipe module.

The material grid uses photographic web icons; the recipe side needs a
consistent, warm, pen-and-wash illustration set instead.  This script owns the
SVG source of truth for:

* ``assets/dishes/``       - one icon per dish type (9)
* ``assets/utensils/``     - one icon per cooking utensil (4)
* ``assets/placeholders/`` - generic food-class icons that have no single
  raster ingredient picture (fruit / vegetable / grain)

Run it whenever the art needs a tweak::

    python scripts/make_graphics.py

Every generated file is validated with ``QSvgRenderer`` so a typo cannot ship a
blank icon into the pack.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

OUTLINE = "#4C574B"
CREAM = "#FFF6E6"
DOUGH = "#F0D9A8"
WOOD = "#C08A55"
WOOD_DARK = "#9C6A3C"
GREEN = "#7FA86E"
GREEN_LIGHT = "#A8C694"
GOLD = "#DFB35A"
RED = "#D4705F"
PINK = "#E8A9A0"
METAL = "#C3CDC1"
METAL_DARK = "#97A496"
WOK = "#7C8A79"
BLUE = "#8FB4CF"
SHADOW = "#E3D6BE"


def _svg(body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" '
        f'viewBox="0 0 96 96">\n{body}\n</svg>'
    )


def _group(body: str) -> str:
    return (
        '<g stroke="%s" stroke-width="3" stroke-linecap="round" '
        'stroke-linejoin="round">\n%s\n</g>' % (OUTLINE, body)
    )


# --------------------------------------------------------------------- dishes
STAPLE = _group(
    f"""
  <ellipse cx="48" cy="78" rx="27" ry="5" fill="{SHADOW}" stroke="none" opacity="0.55"/>
  <path d="M16 50h64c0 17-14 29-32 29S16 67 16 50z" fill="{CREAM}"/>
  <ellipse cx="48" cy="50" rx="32" ry="6.5" fill="#EFD6A6"/>
  <path d="M27 48c1-11 10-19 21-19s20 8 21 19" fill="#FFFDF6"/>
  <path d="M30 45c2-8 9-13 18-13s16 5 18 13" fill="none" stroke="#E2C68C" stroke-width="2.2"/>
  <path d="M62 10l10 22M69 8l10 22" stroke="{WOOD}" stroke-width="3.6"/>
"""
)

SOUP = _group(
    f"""
  <ellipse cx="48" cy="78" rx="27" ry="5" fill="{SHADOW}" stroke="none" opacity="0.55"/>
  <path d="M14 48h68c0 18-15 30-34 30S14 66 14 48z" fill="{CREAM}"/>
  <ellipse cx="48" cy="48" rx="34" ry="7.5" fill="#EFD7A9"/>
  <ellipse cx="48" cy="48" rx="25" ry="4.5" fill="#E0B877"/>
  <path d="M37 34c-3-5 3-8 0-13M48 31c-3-5 3-8 0-13M59 34c-3-5 3-8 0-13"
        fill="none" stroke="#9AA894" stroke-width="2.6" opacity="0.8"/>
"""
)

STEW = _group(
    f"""
  <ellipse cx="48" cy="80" rx="27" ry="5" fill="{SHADOW}" stroke="none" opacity="0.55"/>
  <path d="M12 52h72v6c0 13-15 21-36 21S12 71 12 58z" fill="{WOOD}"/>
  <path d="M12 52h72" stroke="{WOOD_DARK}" stroke-width="3"/>
  <path d="M5 50h7M84 50h7" stroke-width="4.5"/>
  <path d="M22 42c0-11 12-18 26-18s26 7 26 18z" fill="#D9A468"/>
  <path d="M41 16h14" stroke-width="4"/>
  <path d="M28 60h40" stroke="#F5DCB4" stroke-width="2" opacity="0.45"/>
"""
)

STIRFRY = _group(
    f"""
  <path d="M10 46h76c-5 21-20 34-38 34S15 67 10 46z" fill="{WOK}"/>
  <path d="M10 46h76" stroke-width="3"/>
  <path d="M86 46l8 5" stroke-width="5"/>
  <path d="M20 46c6-6 14-9 22-9" fill="none" stroke="#A8B5A5" stroke-width="2" opacity="0.5"/>
  <circle cx="34" cy="40" r="7" fill="{GREEN}"/>
  <circle cx="48" cy="37" r="6.5" fill="{RED}"/>
  <circle cx="61" cy="41" r="5.5" fill="#E0A65C"/>
  <path d="M26 33c3-6 9-8 14-6" fill="none" stroke="{GREEN_LIGHT}" stroke-width="3"/>
  <path d="M41 28c2-5 7-7 11-5" fill="none" stroke="{GREEN_LIGHT}" stroke-width="3"/>
"""
)

GRILL = _group(
    f"""
  <path d="M14 82L82 14" stroke="{WOOD}" stroke-width="3.4"/>
  <path d="M82 14l5-5" stroke-width="4"/>
  <ellipse cx="29" cy="67" rx="9" ry="7" transform="rotate(-45 29 67)" fill="{RED}"/>
  <ellipse cx="45" cy="51" rx="9" ry="7" transform="rotate(-45 45 51)" fill="#E0A65C"/>
  <ellipse cx="61" cy="35" rx="9" ry="7" transform="rotate(-45 61 35)" fill="{GREEN}"/>
  <circle cx="27" cy="66" r="2.2" fill="#F2B4A8" stroke="none"/>
  <circle cx="44" cy="49" r="2.2" fill="#F5DDB0" stroke="none"/>
"""
)

FRIED = _group(
    f"""
  <path d="M18 48h60l-6 25c-1 5-6 8-12 8H36c-6 0-11-3-12-8z" fill="#E8D3AE"/>
  <path d="M18 48h60" stroke-width="3"/>
  <path d="M18 48l3-6h54l3 6" fill="{METAL}"/>
  <rect x="30" y="22" width="7" height="22" rx="3.5" fill="#E7B95C" transform="rotate(-9 33 33)"/>
  <rect x="43" y="15" width="7" height="29" rx="3.5" fill="#F0C96B"/>
  <rect x="55" y="22" width="7" height="22" rx="3.5" fill="#E7B95C" transform="rotate(9 58 33)"/>
  <path d="M26 40c2-6 6-9 11-10" fill="none" stroke="#F7E3B8" stroke-width="2"/>
"""
)

DESSERT = _group(
    f"""
  <path d="M20 78h56" stroke-width="3"/>
  <path d="M24 74V56l24-18 24 18v18z" fill="#F7DFC0"/>
  <path d="M24 62h48" stroke="{RED}" stroke-width="4"/>
  <path d="M24 56l24-18 24 18z" fill="{CREAM}"/>
  <path d="M24 56c5 3 10 3 15 0s10-3 15 0 10 3 18 0" fill="none" stroke="{PINK}" stroke-width="3"/>
  <circle cx="48" cy="29" r="5" fill="{RED}"/>
  <path d="M48 24c1-4 4-6 7-5" fill="none" stroke="{GREEN}" stroke-width="2.4"/>
"""
)

DRINK = _group(
    f"""
  <path d="M31 34h34l-5 42c-.5 5-4 8-9 8H45c-5 0-9.5-3-10-8z" fill="{CREAM}"/>
  <ellipse cx="48" cy="34" rx="17" ry="4.2" fill="#EFD7A9"/>
  <path d="M35 47h26l-4 28c-.3 4-3 6-7 6H46c-4 0-6.7-2-7-6z" fill="{PINK}"/>
  <path d="M57 10l-6 24" stroke="{RED}" stroke-width="4"/>
  <circle cx="42" cy="56" r="3" fill="{CREAM}" stroke="none" opacity="0.75"/>
  <circle cx="52" cy="66" r="2.4" fill="{CREAM}" stroke="none" opacity="0.7"/>
  <circle cx="45" cy="74" r="2" fill="{CREAM}" stroke="none" opacity="0.6"/>
"""
)

MYSTERY = _group(
    f"""
  <ellipse cx="48" cy="78" rx="30" ry="5.5" fill="{SHADOW}" stroke="none" opacity="0.55"/>
  <path d="M16 70h64" stroke-width="3"/>
  <path d="M22 62c0-16 11-28 26-28s26 12 26 28z" fill="{METAL}"/>
  <path d="M41 20h14" stroke-width="4"/>
  <path d="M41 49c0-6 4-10 9-9 4 1 6 4 5 8-.8 3-3 4-4 7" fill="none" stroke-width="3"/>
  <circle cx="51" cy="62" r="1.9" fill="{OUTLINE}" stroke="none"/>
  <path d="M73 24l2.4 6 6 2.4-6 2.4-2.4 6-2.4-6-6-2.4 6-2.4z" fill="{GOLD}"/>
"""
)

# ------------------------------------------------------------------- utensils
POT = _group(
    f"""
  <ellipse cx="48" cy="79" rx="26" ry="5" fill="{SHADOW}" stroke="none" opacity="0.55"/>
  <path d="M20 44h56v16c0 11-11 18-28 18S20 71 20 60z" fill="{METAL}"/>
  <path d="M20 44h56" stroke-width="3"/>
  <path d="M13 48h7M76 48h7" stroke-width="5"/>
  <path d="M22 38c0-10 11-16 26-16s26 6 26 16z" fill="{METAL_DARK}"/>
  <path d="M41 17h14" stroke-width="4"/>
  <path d="M32 56h32" stroke="#E9EFE8" stroke-width="2" opacity="0.6"/>
"""
)

OVEN = _group(
    f"""
  <rect x="14" y="24" width="68" height="56" rx="8" fill="{METAL}"/>
  <rect x="22" y="36" width="42" height="26" rx="4" fill="{BLUE}"/>
  <path d="M22 49h42" stroke="#6F8FA8" stroke-width="2"/>
  <path d="M14 68h68" stroke-width="2.6"/>
  <path d="M22 36l10-6h32" fill="none" stroke="#EAF0EA" stroke-width="2" opacity="0.6"/>
  <circle cx="73" cy="42" r="2.6" fill="{OUTLINE}" stroke="none"/>
  <circle cx="73" cy="52" r="2.6" fill="{OUTLINE}" stroke="none"/>
  <path d="M42 73h16" stroke-width="3"/>
"""
)

JUICER = _group(
    f"""
  <rect x="24" y="16" width="34" height="30" rx="7" fill="{METAL}"/>
  <path d="M24 30h34" stroke-width="2.6"/>
  <circle cx="32" cy="23" r="3" fill="{GREEN}" stroke="none"/>
  <path d="M58 36c8 1 10 7 8 13" fill="none" stroke-width="3"/>
  <rect x="20" y="46" width="46" height="8" rx="4" fill="{METAL_DARK}"/>
  <rect x="24" y="54" width="40" height="6" rx="3" fill="{METAL_DARK}"/>
  <path d="M66 50h16l-2 22c-.3 4-2.7 6-6 6s-5.7-2-6-6z" fill="{CREAM}"/>
  <path d="M69 58h10l-1.4 14c-.2 3-1.8 4.5-3.6 4.5s-3.4-1.5-3.6-4.5z" fill="{PINK}"/>
"""
)

UNIVERSAL = _group(
    f"""
  <path d="M18 46h48v14c0 10-9 16-24 16S18 70 18 60z" fill="{METAL}"/>
  <path d="M18 46h48" stroke-width="3"/>
  <path d="M10 50h8M66 50h8" stroke-width="4"/>
  <path d="M20 40c0-8 9-13 22-13s22 5 22 13z" fill="{METAL_DARK}"/>
  <path d="M37 20h12" stroke-width="4"/>
  <path d="M76 16l3 7 7 3-7 3-3 7-3-7-7-3 7-3z" fill="{GOLD}"/>
"""
)

# ---------------------------------------------------------------- placeholders
FRUIT = _group(
    f"""
  <path d="M48 30c-14-6-26 4-26 20 0 16 10 28 26 28s26-12 26-28c0-16-12-26-26-20z" fill="{RED}"/>
  <path d="M48 30c0-8 4-14 11-17" fill="none" stroke="#6E8B6A" stroke-width="3.4"/>
  <path d="M48 28c4-8 12-10 19-7-3 9-11 12-19 7z" fill="{GREEN}"/>
  <path d="M33 42c2-5 6-8 11-9" fill="none" stroke="#F2B4A8" stroke-width="3"/>
"""
)

VEGETABLE = _group(
    f"""
  <circle cx="48" cy="54" r="24" fill="{GREEN_LIGHT}"/>
  <path d="M48 30c-8 4-12 12-10 21 8 0 14-6 16-14" fill="{GREEN}"/>
  <path d="M48 30c8 4 12 12 10 21-8 0-14-6-16-14" fill="#8FB37A"/>
  <path d="M28 54c2 12 10 20 20 22" fill="none" stroke="#6E8B6A" stroke-width="2.4"/>
  <path d="M48 30c0-6 3-10 8-12" fill="none" stroke="#6E8B6A" stroke-width="3"/>
  <path d="M34 44c2-5 5-8 9-9" fill="none" stroke="#CBE3B8" stroke-width="3"/>
"""
)

GRAIN = _group(
    f"""
  <path d="M48 84V22" stroke="#B08A5E" stroke-width="3.4"/>
  <path d="M48 22c-4-4-4-9 0-13 4 4 4 9 0 13z" fill="{GOLD}"/>
  <path d="M48 38c-7 0-12-4-14-10 7-1 12 3 14 8z" fill="#E0B85B"/>
  <path d="M48 38c7 0 12-4 14-10-7-1-12 3-14 8z" fill="#E0B85B"/>
  <path d="M48 52c-7 0-12-4-14-10 7-1 12 3 14 8z" fill="{GOLD}"/>
  <path d="M48 52c7 0 12-4 14-10-7-1-12 3-14 8z" fill="{GOLD}"/>
  <path d="M48 66c-7 0-12-4-14-10 7-1 12 3 14 8z" fill="#E0B85B"/>
  <path d="M48 66c7 0 12-4 14-10-7-1-12 3-14 8z" fill="#E0B85B"/>
"""
)

FRUIT_FLOWER = _group(
    f"""
  <g transform="translate(4 8) scale(0.78)">
    <path d="M48 30c-14-6-26 4-26 20 0 16 10 28 26 28s26-12 26-28c0-16-12-26-26-20z" fill="{RED}"/>
    <path d="M48 30c0-8 4-14 11-17" fill="none" stroke="#6E8B6A" stroke-width="3.4"/>
    <path d="M48 28c4-8 12-10 19-7-3 9-11 12-19 7z" fill="{GREEN}"/>
  </g>
  <g stroke="#C79A8F" stroke-width="2">
    <circle cx="73" cy="42" r="8" fill="#F2C7C0"/>
    <circle cx="83" cy="50" r="8" fill="#F2C7C0"/>
    <circle cx="79" cy="62" r="8" fill="#F2C7C0"/>
    <circle cx="66" cy="63" r="8" fill="#F2C7C0"/>
    <circle cx="62" cy="51" r="8" fill="#F2C7C0"/>
  </g>
  <circle cx="72" cy="52" r="6" fill="{GOLD}"/>
"""
)

EITHER = _group(
    f"""
  <circle cx="48" cy="52" r="27" fill="#F7EFE0"/>
  <path d="M41 66c-9-5-13-15-9-24 9-1 16 7 17 17z" fill="{GREEN}"/>
  <path d="M41 66c-2-9 0-16 5-22" fill="none" stroke="#5F7C58" stroke-width="2"/>
  <path d="M58 37c9-2 15 4 15 12s-6 14-13 14-11-5-11-11c0-6 4-13 9-15z" fill="{RED}"/>
  <path d="M52 45c2-3 5-5 9-6" fill="none" stroke="#F2B4A8" stroke-width="2.6"/>
"""
)

DISHES = {
    "staple": STAPLE,
    "soup": SOUP,
    "stew": STEW,
    "stirfry": STIRFRY,
    "grill": GRILL,
    "fried": FRIED,
    "dessert": DESSERT,
    "drink": DRINK,
    "mystery": MYSTERY,
}

UTENSILS = {
    "pot": POT,
    "oven": OVEN,
    "juicer": JUICER,
    "universal": UNIVERSAL,
}

PLACEHOLDERS = {
    "fruit": FRUIT,
    "vegetable": VEGETABLE,
    "grain": GRAIN,
    "fruit_flower": FRUIT_FLOWER,
    "either": EITHER,
}


def _write(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_svg(body) + "\n", encoding="utf-8")
    return path


def build_all() -> list[Path]:
    written: list[Path] = []
    for name, body in DISHES.items():
        written.append(_write(ASSETS / "dishes" / f"{name}.svg", body))
    for name, body in UTENSILS.items():
        written.append(_write(ASSETS / "utensils" / f"{name}.svg", body))
    for name, body in PLACEHOLDERS.items():
        written.append(_write(ASSETS / "placeholders" / f"{name}.svg", body))
    return written


def _validate(paths: list[Path]) -> None:
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    del app
    failed: list[str] = []
    for path in paths:
        renderer = QSvgRenderer(str(path))
        if not renderer.isValid():
            failed.append(f"{path.name}: renderer rejected the markup")
            continue
        size = renderer.defaultSize()
        if size.width() < 32 or size.height() < 32:
            failed.append(f"{path.name}: unusual canvas {size.width()}x{size.height()}")
            continue
        image = QImage(96, 96, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        renderer.render(painter, QRectF(0, 0, 96, 96))
        painter.end()
        if image.isNull():
            failed.append(f"{path.name}: produced a null image")
    if failed:
        raise SystemExit("SVG validation failed:\n  " + "\n  ".join(failed))


def main() -> int:
    paths = build_all()
    _validate(paths)
    for path in paths:
        print(f"wrote {path.relative_to(ROOT)}")
    print(f"OK · {len(paths)} SVG assets generated and validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
