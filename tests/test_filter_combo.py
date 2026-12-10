"""Filter popup surface and quantity controls."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest

from data_loader import Catalog
from ui.main_window import MainWindow


def test_filter_popup_has_translucent_frameless_container(qapp) -> None:
    window = MainWindow(Catalog.load())
    window.show()
    qapp.processEvents()
    combo = window.quality_combo
    combo.showPopup()
    qapp.processEvents()
    popup = combo.view().window()
    assert popup.isVisible()
    assert popup.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert popup.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert popup.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
    assert not combo.view().viewport().autoFillBackground()
    combo.hidePopup()
    window.close()


def test_quantity_counter_buttons_and_wheel(qapp) -> None:
    window = MainWindow(Catalog.load())
    window.show()
    card = window._cards["crop:p458"]
    bar = window.detail_bar
    bar.show_variant(card.material, card.material.variants[0])
    qapp.processEvents()
    assert bar.quantity.buttonSymbols() == bar.quantity.ButtonSymbols.NoButtons
    assert bar.quantity.value() == 0
    QTest.mouseClick(bar.increase_button, Qt.MouseButton.LeftButton)
    assert bar.quantity.value() == 1
    wheel = QWheelEvent(bar.quantity.rect().center(), bar.quantity.mapToGlobal(bar.quantity.rect().center()),
                        bar.quantity.rect().topLeft(), bar.quantity.rect().topLeft(),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.ScrollUpdate, False)
    bar.quantity.wheelEvent(wheel)
    assert bar.quantity.value() == 1
    assert not wheel.isAccepted()
    QTest.mouseClick(bar.decrease_button, Qt.MouseButton.LeftButton)
    assert bar.quantity.value() == 0
    assert not bar.decrease_button.isEnabled()
    bar.quantity.setValue(999999)
    assert not bar.increase_button.isEnabled()
    window.close()
