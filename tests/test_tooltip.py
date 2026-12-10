"""Tooltip content switching and opacity smoke test."""

from __future__ import annotations

from pathlib import Path
import os
import pytest

from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QWidget, QVBoxLayout, QHBoxLayout

from data_loader import Catalog
from theme import LIGHT
from ui.tooltip_popup import TooltipPopup
from ui.icon_loader import IconLoader
from ui.material_card import MaterialCard

ROOT = Path(__file__).resolve().parents[1]


def _visible_texts(popup: TooltipPopup) -> list[str]:
    return [
        label.text()
        for label in popup.findChildren(QLabel)
        if not label.isHidden() and label.text()
    ]


def test_tooltip_switches_content_without_stale_labels(qapp) -> None:
    catalog = Catalog.load(ROOT / "data" / "materials.json")
    tomato = next(material for material in catalog.materials if material.name == "番茄")
    variant = next(item for item in tomato.variants if item.name == "奇异番茄")
    anchor = QWidget()
    anchor.resize(194, 150)
    anchor.show()
    popup = TooltipPopup()
    popup.apply_theme(LIGHT)
    popup.show_material(tomato, anchor)
    qapp.processEvents()
    assert popup.isVisible()
    assert "番茄" in _visible_texts(popup)
    assert any("基础材料" in text for text in _visible_texts(popup))

    popup.show_variant(variant, tomato, anchor)
    qapp.processEvents()
    texts = _visible_texts(popup)
    assert "奇异番茄" in texts
    assert not any("基础材料 ·" in text for text in texts)
    assert any("子变种" in text for text in texts)
    popup.hide()
    anchor.close()


def _assert_current(popup, anchor, name, object_id):
    assert popup.isVisible()
    assert popup._current_anchor is anchor
    assert popup._current_object == object_id
    assert [label.text() for label in popup.findChildren(QLabel, "TooltipTitle")] == [name]
    assert popup.graphicsEffect() is None
    assert not {"获取", "商店购买", "来源未标注"}.intersection(_visible_texts(popup))
    assert not popup.grab().isNull()  # Exercise actual rasterization, not just data binding.
    if directory := os.environ.get("TOOLTIP_SCREENSHOT_DIR"):
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        assert popup.grab().save(str(path / f"{name}.png"))


@pytest.mark.parametrize("names", [("肉", "蛋", "奶", "蕈菜"), ("苹果", "草莓", "番茄")])
def test_real_consecutive_card_hover(qapp, names):
    catalog = Catalog.load(ROOT / "data" / "materials.json")
    host = QWidget()
    host.move(20, 20)
    layout = QHBoxLayout(host)
    loader = IconLoader(host)
    popup = TooltipPopup(host)
    popup.apply_theme(LIGHT)
    cards = [MaterialCard(next(m for m in catalog.materials if m.name == n), loader, popup, LIGHT, host) for n in names]
    for card in cards:
        layout.addWidget(card)
    host.show()
    QTest.qWait(80)
    try:
        previous = None
        for card in cards + cards[::-1]:
            # Move over the icon child; it must resolve to its owning card.
            QTest.mouseMove(card.header.icon, card.header.icon.rect().center())
            QTest.qWait(340)
            _assert_current(popup, card, card.material.name, ("material", card.material.id))
            if previous is not None and previous is not card:
                popup.hide_for(previous)  # delayed old leave must not hide the new content
                previous._show_tooltip()  # simulate an already queued old timeout
                _assert_current(popup, card, card.material.name, ("material", card.material.id))
            previous = card
        # Leave one card before its timer expires and settle over the next.
        QTest.mouseMove(cards[0].header, QPoint(15, 15))
        QTest.qWait(25)
        QTest.mouseMove(cards[1].header, QPoint(15, 15))
        QTest.qWait(340)
        assert not cards[0]._hover_timer.isActive()
        _assert_current(popup, cards[1], cards[1].material.name, ("material", cards[1].material.id))
    finally:
        popup.hide_for()
        host.close()
        loader._pool.waitForDone()


def test_real_expanded_variant_hover_and_return_to_header(qapp):
    catalog = Catalog.load(ROOT / "data" / "materials.json")
    host = QWidget()
    host.move(20, 20)
    layout = QVBoxLayout(host)
    loader = IconLoader(host)
    popup = TooltipPopup(host)
    popup.apply_theme(LIGHT)
    cards = [MaterialCard(next(m for m in catalog.materials if m.name == name), loader, popup, LIGHT, host) for name in ("番茄", "肉")]
    for card in cards:
        layout.addWidget(card)
        card.set_expanded(True)
    host.show()
    QTest.qWait(100)
    try:
        tiles = cards[0]._variant_tiles[:3] + cards[1]._variant_tiles + cards[0]._variant_tiles[3:5]
        for tile in tiles:
            QTest.mouseMove(tile.icon, tile.icon.rect().center())
            QTest.qWait(320)
            _assert_current(popup, tile, tile.variant.name, ("variant", tile.variant.id))
            popup.hide_for(cards[0])
            assert popup.isVisible()
        QTest.mouseMove(cards[0].header.icon, QPoint(20, 20))
        QTest.qWait(340)
        _assert_current(popup, cards[0], "番茄", ("material", cards[0].material.id))
        host.hide()
        QTest.qWait(350)
        assert not popup.isVisible()
    finally:
        popup.hide_for()
        host.close()
        loader._pool.waitForDone()


def test_synchronous_content_replacement_without_event_processing(qapp):
    catalog = Catalog.load(ROOT / "data" / "materials.json")
    anchor = QWidget()
    popup = TooltipPopup()
    popup.apply_theme(LIGHT)
    for name in ("肉", "蛋", "奶", "蕈菜"):
        material = next(m for m in catalog.materials if m.name == name)
        popup.show_material(material, anchor)
        _assert_current(popup, anchor, name, ("material", material.id))
    popup.hide_for()
    popup.close()
