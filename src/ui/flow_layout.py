"""A responsive flow layout with animated geometry transitions.

The standard Qt FlowLayout example lays children out immediately.  This version
computes the same flow positions but animates each card from its current
geometry to the new target, which makes expanding a material card push the
following cards smoothly onto the next row.

Final geometry is always collision-free: only the transition is animated.
"""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
)
from PySide6.QtWidgets import QLayout, QLayoutItem, QWidget


class AnimatedFlowLayout(QLayout):
    def __init__(
        self,
        parent: QWidget | None = None,
        margin: int = 0,
        horizontal_spacing: int = 14,
        vertical_spacing: int = 14,
        duration: int = 230,
    ) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._horizontal_spacing = horizontal_spacing
        self._vertical_spacing = vertical_spacing
        self._duration = duration
        self._animation_enabled = True
        self._first_layout = True
        self._targets: dict[int, QRect] = {}
        self._animations: dict[int, QPropertyAnimation] = {}
        self._last_width = -1
        self._last_height = -1
        self.setContentsMargins(margin, margin, margin, margin)

    # ------------------------------------------------------------------ QLayout
    def addItem(self, item: QLayoutItem) -> None:  # noqa: N802 - Qt API
        self._items.append(item)
        self.invalidate()

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:  # noqa: N802
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:  # noqa: N802
        if 0 <= index < len(self._items):
            item = self._items.pop(index)
            self.invalidate()
            return item
        return None

    def expandingDirections(self) -> Qt.Orientation:  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._calculate_positions(width)[0]

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._apply(rect.width(), animate=not self._first_layout)
        self._first_layout = False

    def sizeHint(self) -> QSize:  # noqa: N802
        parent = self.parentWidget()
        width = parent.width() if parent and parent.width() > 0 else 900
        return QSize(width, self.heightForWidth(width))

    def minimumSize(self) -> QSize:  # noqa: N802
        return QSize(0, 0)

    # ------------------------------------------------------------------ API
    @property
    def horizontal_spacing(self) -> int:
        return self._horizontal_spacing

    @property
    def vertical_spacing(self) -> int:
        return self._vertical_spacing

    def set_animation_enabled(self, enabled: bool) -> None:
        self._animation_enabled = enabled
        if not enabled:
            self._stop_animations()

    def relayout(self, animate: bool = True) -> None:
        """Force a recalculation, usually after a card expands or filters change."""

        if self.parentWidget() is None:
            return
        width = self.geometry().width()
        if width <= 0:
            width = self.parentWidget().width()
        self._apply(width, animate=animate and self._animation_enabled)

    def visible_widgets(self) -> list[QWidget]:
        widgets: list[QWidget] = []
        for item in self._items:
            widget = item.widget()
            if widget is not None and not widget.isHidden():
                widgets.append(widget)
        return widgets

    def target_geometry(self, widget: QWidget) -> QRect | None:
        return self._targets.get(id(widget))

    # ------------------------------------------------------------------ layout
    def _calculate_positions(self, width: int) -> tuple[int, int, list[tuple[QLayoutItem, QRect]]]:
        margins = self.contentsMargins()
        left = margins.left()
        top = margins.top()
        right = margins.right()
        bottom = margins.bottom()
        available = max(0, width - left - right)
        x = 0
        y = 0
        line_height = 0
        row: list[tuple[QLayoutItem, QRect]] = []
        positions: list[tuple[QLayoutItem, QRect]] = []

        for item in self._items:
            widget = item.widget()
            if widget is not None and widget.isHidden():
                continue
            hint = item.sizeHint()
            item_width = max(0, min(hint.width(), available))
            item_height = max(0, hint.height())
            if x > 0 and x + item_width > available:
                # Flush the current row.
                for row_item, row_rect in row:
                    positions.append((row_item, row_rect))
                row.clear()
                y += line_height + self._vertical_spacing
                x = 0
                line_height = 0
            rect = QRect(left + x, top + y, item_width, item_height)
            row.append((item, rect))
            x += item_width + self._horizontal_spacing
            line_height = max(line_height, item_height)

        for row_item, row_rect in row:
            positions.append((row_item, row_rect))
        height = top + bottom + (y + line_height if positions else 0)
        return height, y + line_height, positions

    def _apply(self, width: int, animate: bool) -> None:
        if width <= 0:
            return
        height, content_height, positions = self._calculate_positions(width)
        self._last_width = width
        self._last_height = height

        targets: dict[int, QRect] = {}
        for item, rect in positions:
            widget = item.widget()
            if widget is None:
                continue
            targets[id(widget)] = QRect(rect)
        self._targets = targets

        for item, rect in positions:
            widget = item.widget()
            if widget is None:
                continue
            key = id(widget)
            current = widget.geometry()
            if current == rect:
                self._stop_animation(key)
                continue
            if not animate or not self._animation_enabled or not widget.isVisible():
                self._stop_animation(key)
                widget.setGeometry(rect)
                continue
            existing = self._animations.get(key)
            if existing is not None and existing.endValue() == rect:
                continue
            self._animate(widget, current, rect)

        # Keep the scroll area's content tall enough for the final layout.  The
        # parent's minimum height is reduced only after a collapse, never while
        # an expansion is still animating.
        parent = self.parentWidget()
        if parent is not None and parent.minimumHeight() != height:
            parent.setMinimumHeight(height)

    def _animate(self, widget: QWidget, start: QRect, end: QRect) -> None:
        key = id(widget)
        self._stop_animation(key)
        animation = QPropertyAnimation(widget, b"geometry", self)
        animation.setDuration(self._duration)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.finished.connect(lambda key=key: self._animations.pop(key, None))
        self._animations[key] = animation
        animation.start()

    def _stop_animation(self, key: int) -> None:
        animation = self._animations.pop(key, None)
        if animation is not None:
            animation.stop()
            animation.deleteLater()

    def _stop_animations(self) -> None:
        for key in list(self._animations):
            self._stop_animation(key)
