"""Bottom detail strip for the variant selected by a click."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFocusEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from data_loader import Material, Variant
from inventory import MAX_COUNT, Inventory
from text_utils import color_label
from theme import Theme
from ui.icon_loader import IconLoader
from ui.icon_view import IconView


class _QuantitySpinBox(QSpinBox):
    """Integer quantity with select-all on focus and keyboard friendly steps."""

    def focusInEvent(self, event: QFocusEvent) -> None:  # noqa: N802
        super().focusInEvent(event)
        self.selectAll()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        super().mousePressEvent(event)
        if self.lineEdit() is not None:
            self.lineEdit().setFocus()
            QTimer.singleShot(0, self.selectAll)

    def wheelEvent(self, event) -> None:  # noqa: N802
        event.ignore()


class DetailBar(QFrame):
    closed = Signal()
    quantity_changed = Signal(str, str, int)

    def __init__(
        self,
        loader: IconLoader,
        theme: Theme,
        parent: QWidget | None = None,
        *,
        inventory: Inventory | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme = theme
        self._loader = loader
        self._inventory = inventory
        self._material: Material | None = None
        self._variant: Variant | None = None
        self._loading = False
        self.setObjectName("DetailBar")
        self.setFixedHeight(88)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 12, 8)
        layout.setSpacing(12)
        self.icon = IconView(loader, theme, 54, 13, self)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.title = QLabel("")
        self.badge = QLabel("")
        title_row.addWidget(self.title, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addStretch(1)
        text_box.addLayout(title_row)
        self.meta = QLabel("")
        self.meta.setWordWrap(True)
        text_box.addWidget(self.meta)
        self.slots = QLabel("")
        self.slots.setWordWrap(True)
        text_box.addWidget(self.slots)
        layout.addLayout(text_box, 1)

        quantity_box = QVBoxLayout()
        quantity_box.setContentsMargins(0, 0, 0, 0)
        quantity_box.setSpacing(3)
        self.quantity_label = QLabel("持有数量")
        self.quantity_label.setObjectName("QuantityHint")
        self.quantity_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.quantity = _QuantitySpinBox(self)
        self.quantity.setObjectName("QuantityInput")
        self.quantity.setRange(0, MAX_COUNT)
        self.quantity.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.quantity.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.quantity.setSingleStep(1)
        self.quantity.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.quantity.setFixedWidth(80)
        self.quantity.setToolTip("0 ~ 999999，修改后自动保存")
        self.quantity.setKeyboardTracking(True)
        self.quantity.valueChanged.connect(self._on_quantity_changed)
        self.decrease_button = QPushButton("−")
        self.increase_button = QPushButton("+")
        for button in (self.decrease_button, self.increase_button):
            button.setObjectName("QuantityStep")
            button.setFixedSize(30, 34)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.decrease_button.clicked.connect(lambda: self.quantity.setValue(self.quantity.value() - 1))
        self.increase_button.clicked.connect(lambda: self.quantity.setValue(self.quantity.value() + 1))
        counter_row = QHBoxLayout()
        counter_row.setContentsMargins(0, 0, 0, 0)
        counter_row.setSpacing(4)
        counter_row.addWidget(self.decrease_button)
        counter_row.addWidget(self.quantity)
        counter_row.addWidget(self.increase_button)
        quantity_box.addWidget(self.quantity_label)
        quantity_box.addLayout(counter_row)
        self._sync_step_buttons()
        layout.addLayout(quantity_box, 0)

        self.close_button = QPushButton("×")
        self.close_button.setObjectName("DetailClose")
        self.close_button.setFixedSize(28, 28)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self._close)
        layout.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        self.hide()

    # -- inventory -------------------------------------------------------
    def set_inventory(self, inventory: Inventory | None) -> None:
        self._inventory = inventory
        if self._variant is not None:
            count = (
                inventory.count(self._material.id, self._variant.id)
                if inventory is not None and self._material is not None
                else 0
            )
            self._set_quantity_silently(count)

    @property
    def current_count(self) -> int:
        return self.quantity.value()

    @property
    def current_variant(self) -> Variant | None:
        return self._variant

    @property
    def current_material(self) -> Material | None:
        return self._material

    def _set_quantity_silently(self, count: int) -> None:
        self._loading = True
        try:
            self.quantity.setValue(count)
        finally:
            self._loading = False
        self._sync_step_buttons()

    def _sync_step_buttons(self) -> None:
        self.decrease_button.setEnabled(self.quantity.value() > 0)
        self.increase_button.setEnabled(self.quantity.value() < MAX_COUNT)

    def _on_quantity_changed(self, value: int) -> None:
        self._sync_step_buttons()
        if self._loading or self._variant is None or self._material is None:
            return
        if self._inventory is not None:
            self._inventory.set_count(self._material.id, self._variant.id, value)
        self.quantity_changed.emit(self._material.id, self._variant.id, value)

    def commit(self) -> None:
        """Persist whatever is currently on screen (idempotent)."""
        if self._variant is None or self._material is None:
            return
        if self._inventory is None:
            return
        value = self.quantity.value()
        if self._inventory.count(self._material.id, self._variant.id) != value:
            self._inventory.set_count(self._material.id, self._variant.id, value)

    # -- visibility ------------------------------------------------------
    def _close(self) -> None:
        self.commit()
        self.hide()
        self.closed.emit()

    def show_variant(self, base: Material, variant: Variant) -> None:
        # Save the previous variant before the bar starts showing a new one.
        self.commit()
        self._material = base
        self._variant = variant
        self.icon.set_source(
            variant.icon, variant.placeholder, variant.name[:1]
        )
        self.title.setText(variant.name)
        self.badge.setText(variant.quality_label)
        colors = " / ".join(color_label(color) for color in variant.colors)
        meta = f"{base.name} · {variant.quality_label}"
        if colors:
            meta += f" · {colors}"
        self.meta.setText(meta)
        conditions = list(
            dict.fromkeys(
                slot.condition for slot in variant.recipe_slots if slot.condition
            )
        )
        self.slots.setText(
            "可匹配：" + "、".join(conditions[:8]) if conditions else "可匹配：—"
        )
        count = (
            self._inventory.count(base.id, variant.id)
            if self._inventory is not None
            else 0
        )
        self._set_quantity_silently(count)
        self.apply_theme(self._theme)
        self.show()

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.setStyleSheet(
            "QFrame#DetailBar {"
            f"background: {theme.panel}; border: 1px solid {theme.border};"
            "border-radius: 16px;"
            "}"
        )
        self.title.setStyleSheet(
            f"color: {theme.text}; font-size: 15px; font-weight: 700;"
        )
        self.badge.setStyleSheet(
            "QLabel {"
            f"background: {theme.accent_soft}; color: {theme.accent_text};"
            "border-radius: 7px; padding: 2px 7px; font-size: 10px; font-weight: 700;"
            "}"
        )
        self.meta.setStyleSheet(f"color: {theme.muted}; font-size: 11px;")
        self.slots.setStyleSheet(f"color: {theme.text_soft}; font-size: 10px;")
        self.quantity_label.setStyleSheet(
            f"color: {theme.faint}; font-size: 10px; font-weight: 600;"
        )
        self.close_button.setStyleSheet(
            "QPushButton {"
            f"background: {theme.panel_alt}; color: {theme.muted};"
            "border: none; border-radius: 14px; font-size: 17px;"
            "}"
            f"QPushButton:hover {{ background: {theme.border}; color: {theme.text}; }}"
        )
        self.icon.set_theme(theme)
