"""Pure layout geometry tests (no screenshots)."""

from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QWidget

from ui.flow_layout import AnimatedFlowLayout


def _fixed_widget(width: int, height: int = 40) -> QWidget:
    widget = QWidget()
    widget.setFixedSize(width, height)
    return widget


def test_flow_wraps_without_overlap(qapp) -> None:
    host = QWidget()
    host.resize(250, 300)
    layout = AnimatedFlowLayout(host, margin=0, horizontal_spacing=10, vertical_spacing=10)
    layout.set_animation_enabled(False)
    cards = [_fixed_widget(100) for _ in range(4)]
    for card in cards:
        layout.addWidget(card)
        card.show()
    host.show()
    layout.relayout(animate=False)
    qapp.processEvents()

    rects = [card.geometry() for card in cards]
    assert rects[0].x() == 0 and rects[1].x() == 110
    assert rects[2].x() == 0 and rects[2].y() > rects[0].y()
    assert all(not first.intersects(second) for i, first in enumerate(rects) for second in rects[i + 1 :])
    assert layout.heightForWidth(250) == 90


def test_wide_item_pushes_following_cards_to_next_row(qapp) -> None:
    host = QWidget()
    host.resize(500, 300)
    layout = AnimatedFlowLayout(host, margin=0, horizontal_spacing=10, vertical_spacing=10)
    layout.set_animation_enabled(False)
    small_a = _fixed_widget(100)
    expanded = _fixed_widget(300, 90)
    small_b = _fixed_widget(100)
    for card in (small_a, expanded, small_b):
        layout.addWidget(card)
        card.show()
    host.show()
    layout.relayout(animate=False)
    qapp.processEvents()
    assert small_a.geometry().top() == expanded.geometry().top()
    assert small_b.geometry().top() > small_a.geometry().top()
    assert not expanded.geometry().intersects(small_b.geometry())


def test_hidden_cards_are_skipped(qapp) -> None:
    host = QWidget()
    host.resize(300, 300)
    layout = AnimatedFlowLayout(host, margin=0, horizontal_spacing=0, vertical_spacing=0)
    layout.set_animation_enabled(False)
    cards = [_fixed_widget(100) for _ in range(3)]
    for card in cards:
        layout.addWidget(card)
        card.show()
    host.show()
    layout.relayout(animate=False)
    cards[1].hide()
    layout.relayout(animate=False)
    qapp.processEvents()
    assert cards[2].geometry().x() == 100
    assert layout.visible_widgets() == [cards[0], cards[2]]
    assert layout.heightForWidth(300) == 40


def test_layout_targets_are_reported(qapp) -> None:
    host = QWidget()
    host.resize(500, 300)
    layout = AnimatedFlowLayout(host, margin=4, horizontal_spacing=10, vertical_spacing=10)
    layout.set_animation_enabled(False)
    card = _fixed_widget(100)
    layout.addWidget(card)
    card.show()
    host.show()
    layout.relayout(animate=False)
    target = layout.target_geometry(card)
    assert target is not None
    assert target == QRect(4, 4, 100, 40)
