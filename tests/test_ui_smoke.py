"""Offscreen UI smoke tests for expansion, selection and filtering."""

from __future__ import annotations

from pathlib import Path
import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QPushButton

from data_loader import Catalog
from ui.main_window import MainWindow

ROOT = Path(__file__).resolve().parents[1]
TRADITIONAL_CHARS = re.compile(
    r"[鮮魚蝦龍貝膽穀蘋鳳蓮藍綠黃紅蘿蔔麥筍麗牽異豐碩夢價質種類級獲來這個開關圖鑑覽詳總數張閉啟動畫無資轉換尋篩選復錯誤載讀寫檔應該顯隱擴陰圓標籤別屬於範圍風後裡麼與為]"
)
TAIWAN_WORDING = ("支援", "搜寻", "滑鼠", "资料", "视窗", "载入", "建立", "程式", "介面")


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.load(ROOT / "data" / "materials.json")


def test_main_window_build_and_filters(qapp, catalog: Catalog) -> None:
    window = MainWindow(catalog)
    window.resize(1360, 900)
    window.show()
    qapp.processEvents()
    assert len(window._cards) == 266
    assert len(window._current_results) == 266
    assert not hasattr(window, "acquisition_combo")
    assert len(window.findChildren(QComboBox)) == 4
    assert "获取" not in window.hint_label.text()
    meat = next(m for m in catalog.materials if m.name == "肉")
    window.detail_bar.show_variant(meat, meat.variants[0])
    assert "商店购买" not in window.detail_bar.meta.text()

    window.search.setText("凤梨")
    window._apply_filters()
    qapp.processEvents()
    assert {material.name for material in window._current_results} == {"菠萝", "海菠萝"}

    window._reset_all()
    qapp.processEvents()
    assert len(window._current_results) == 266

    window.quality_combo.setCurrentIndex(2)  # 紫色稀有
    window._apply_filters()
    assert window._current_results
    assert all("purple" in material.qualities for material in window._current_results)
    window.close()


def test_expand_collapse_and_variant_selection(qapp, catalog: Catalog) -> None:
    window = MainWindow(catalog)
    window.resize(1360, 900)
    window.show()
    qapp.processEvents()
    card = window._cards["crop:p458"]
    assert not card.expanded
    QTest.mouseClick(card.header, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert card.expanded
    assert card.panel.isVisible()
    assert len(card._variant_tiles) == 9
    assert card.size().width() == 630

    tile = card._variant_tiles[2]
    QTest.mouseClick(tile, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert card.expanded, "clicking a variant must not collapse the base card"
    assert window.detail_bar.isVisible()
    assert "奇异番茄" in window.status_label.text()

    QTest.mouseClick(card.header, Qt.MouseButton.LeftButton)
    qapp.processEvents()
    assert not card.expanded
    assert not card.panel.isVisible()

    # Theme switching must not destroy cards or selection state.
    was_dark = window._theme.is_dark
    window._toggle_theme()
    qapp.processEvents()
    assert window._theme.is_dark is not was_dark
    assert len(window._cards) == 266
    window._toggle_theme()
    qapp.processEvents()
    assert window._theme.is_dark is was_dark
    window.close()


def test_visible_ui_strings_are_simplified(qapp, catalog: Catalog) -> None:
    window = MainWindow(catalog)
    window.resize(1360, 900)
    window.show()
    qapp.processEvents()
    texts: list[str] = []
    for widget in window.findChildren(QLabel) + window.findChildren(QPushButton):
        texts.append(widget.text())
    for widget in window.findChildren(QLineEdit):
        texts.append(widget.placeholderText())
    for widget in window.findChildren(QComboBox):
        for index in range(widget.count()):
            texts.append(widget.itemText(index))
    for button in list(window.nav._buttons.values()) + list(
        window.nav._recipe_buttons.values()
    ) + list(window.nav._type_buttons.values()):
        texts.append(button.label)
        if button._note:
            texts.append(button._note)
    for button in window.nav.entry_buttons.values():
        texts.append(button.text())
    joined = "\n".join(texts)
    assert "水果/鲜花" not in joined.replace(" ", "")
    assert "获取方式" not in joined
    assert not TRADITIONAL_CHARS.findall(joined), TRADITIONAL_CHARS.findall(joined)
    assert not [word for word in TAIWAN_WORDING if word in joined], joined
    window.close()
