"""Dish card with a smooth, lazily-built expandable recipe panel."""

from __future__ import annotations

import math

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from recipe_loader import Recipe, RecipeIngredient
from recipe_inventory import check_recipe
from inventory import Inventory
from data_loader import Catalog
from theme import Theme
from ui.icon_loader import IconLoader
from ui.icon_view import IconView
from ui.tooltip_popup import TooltipPopup

DISH_CARD_WIDTH = 210
DISH_CARD_HEIGHT = 158
DISH_EXPANDED_WIDTH = 640
DISH_HEADER_HEIGHT = 70
SLOT_WIDTH = 128
SLOT_HEIGHT = 96
SLOT_COLUMNS = 4
SLOT_SPACING = 8


def _pointer_owner() -> QWidget | None:
    widget = QApplication.widgetAt(QCursor.pos())
    while widget is not None:
        if isinstance(widget, DishCard):
            return widget
        widget = widget.parentWidget()
    return None


def _blend(first: str, second: str, amount: float) -> QColor:
    amount = max(0.0, min(1.0, amount))
    a = QColor(first)
    b = QColor(second)
    return QColor(
        round(a.red() + (b.red() - a.red()) * amount),
        round(a.green() + (b.green() - a.green()) * amount),
        round(a.blue() + (b.blue() - a.blue()) * amount),
    )


def _alpha(color: str, alpha: int) -> QColor:
    value = QColor(color)
    value.setAlpha(alpha)
    return value


def _rgba(color: str, alpha: int) -> str:
    value = QColor(color)
    return f"rgba({value.red()}, {value.green()}, {value.blue()}, {alpha})"


def _chip_style(theme: Theme, color: str, background: str) -> str:
    return (
        "QLabel {"
        f"background: {background}; color: {color};"
        "border-radius: 7px; padding: 1px 7px;"
        "font-size: 10px; font-weight: 600;"
        "}"
    )


class _DishHeader(QWidget):
    clicked = Signal()

    def __init__(
        self,
        loader: IconLoader,
        theme: Theme,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(DISH_HEADER_HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.icon = IconView(loader, theme, 52, 14, self)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(2)
        self.name = QLabel("")
        self.name.setWordWrap(True)
        self.name.setMaximumHeight(42)
        self.name.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.subtitle = QLabel("")
        for label in (self.name, self.subtitle):
            label.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
            )
        text_box.addWidget(self.name)
        text_box.addWidget(self.subtitle)
        layout.addLayout(text_box, 1)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(4)
        self.badge = QLabel("")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFixedHeight(19)
        self.badge.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        self.chevron = QLabel("＋")
        self.chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.chevron.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        right.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignRight)
        right.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignRight)
        right.addStretch(1)
        layout.addLayout(right, 0)

    def set_content(self, recipe: Recipe, expanded: bool) -> None:
        self.name.setText(recipe.name)
        suffix = " · 已展开" if expanded else ""
        self.subtitle.setText(
            f"{recipe.category_short} · {recipe.dish_type} · {recipe.utensil}{suffix}"
        )
        self.chevron.setText("−" if expanded else "＋")

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.icon.set_theme(theme)
        self.name.setStyleSheet(
            f"color: {theme.text}; font-size: 15px; font-weight: 700;"
        )
        self.subtitle.setStyleSheet(f"color: {theme.muted}; font-size: 10px;")
        self.chevron.setStyleSheet(
            f"color: {theme.accent}; font-size: 15px; font-weight: 700;"
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)


class _IngredientSlot(QWidget):
    """One 原料N tile: art, name and its quality / colour constraint."""

    def __init__(
        self,
        slot: RecipeIngredient,
        loader: IconLoader,
        theme: Theme,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.slot = slot
        self.stock_status = "库存 0 · 缺少"
        self._theme = theme
        self.setFixedSize(SLOT_WIDTH, SLOT_HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.icon = IconView(loader, theme, 40, 10, self)
        self.icon.move(8, 9)
        self.icon.set_source(
            slot.art_path,
            slot.placeholder or "placeholders/missing.svg",
            slot.name[:1],
        )
        self.icon.show()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.icon.set_theme(theme)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        theme = self._theme
        slot = self.slot
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 11, 11)
        painter.fillPath(path, QColor(theme.card))
        painter.setPen(QPen(QColor(theme.border), 1.0))
        painter.drawPath(path)

        if slot.is_special:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.accent_soft))
            painter.drawRoundedRect(QRectF(self.width() - 36, 6, 30, 15), 6, 6)
            special_font = QFont(self.font())
            special_font.setPixelSize(8)
            special_font.setWeight(QFont.Weight.Bold)
            painter.setFont(special_font)
            painter.setPen(QColor(theme.accent_text))
            painter.drawText(
                QRectF(self.width() - 36, 6, 30, 15),
                Qt.AlignmentFlag.AlignCenter,
                "特殊",
            )

        name_font = QFont(self.font())
        name_font.setPixelSize(11)
        name_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(name_font)
        painter.setPen(QColor(theme.text))
        text_left = 54
        text_width = self.width() - text_left - 8
        name = QFontMetrics(name_font).elidedText(
            slot.name, Qt.TextElideMode.ElideRight, text_width
        )
        painter.drawText(
            QRectF(text_left, 11, text_width, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            name,
        )

        small_font = QFont(self.font())
        small_font.setPixelSize(9)
        painter.setFont(small_font)
        painter.setPen(QColor(theme.faint))
        painter.drawText(
            QRectF(text_left, 27, text_width, 14),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            slot.label,
        )
        painter.setPen(QColor(theme.text_soft))
        painter.drawText(QRectF(8, self.height() - 18, self.width() - 16, 15),
                         Qt.AlignmentFlag.AlignLeft, self.stock_status)

        y = 58.0
        if slot.quality_label:
            color = theme.quality_color(slot.quality_key or "normal")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(QRectF(8, y + 4.5, 5, 5))
            painter.setPen(QColor(color))
            painter.drawText(
                QRectF(17, y, self.width() - 25, 14),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                slot.quality_label,
            )
            y += 16
        if slot.color_label:
            color = theme.ingredient_color(slot.color_key or "")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(QRectF(8, y + 4.5, 5, 5))
            painter.setPen(QColor(color))
            painter.drawText(
                QRectF(17, y, self.width() - 25, 14),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                slot.color_label,
            )
            y += 16
        if slot.note and not slot.requirement_chips:
            painter.setPen(QColor(theme.muted))
            note = QFontMetrics(small_font).elidedText(
                slot.note, Qt.TextElideMode.ElideRight, self.width() - 16
            )
            painter.drawText(
                QRectF(8, 62, self.width() - 16, 24),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                note,
            )
        painter.end()


class _RecipePanel(QFrame):
    def __init__(
        self,
        recipe: Recipe,
        loader: IconLoader,
        theme: Theme,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setObjectName("DishRecipePanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.title = QLabel(f"配方 · {recipe.slot_count} 格原料")
        self.hint = QLabel("点击标题或卡片可收起")
        self.hint.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        title_row.addWidget(self.title)
        title_row.addStretch(1)
        title_row.addWidget(self.hint)
        layout.addLayout(title_row)

        self.grid = QGridLayout()
        self.slot_widgets = []
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(SLOT_SPACING)
        self.grid.setVerticalSpacing(SLOT_SPACING)
        for column in range(SLOT_COLUMNS):
            self.grid.setColumnStretch(column, 1)
        layout.addLayout(self.grid)

        utensil_row = QHBoxLayout()
        utensil_row.setSpacing(6)
        self.utensil_icon = IconView(loader, theme, 22, 6, self)
        self.utensil_icon.set_source(
            recipe.utensil_icon, "placeholders/missing.svg", recipe.utensil[:1]
        )
        self.utensil_label = QLabel(f"厨具 · {recipe.utensil}")
        self.energy_label = QLabel(recipe.energy_text)
        self.energy_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        utensil_row.addWidget(self.utensil_icon)
        utensil_row.addWidget(self.utensil_label)
        utensil_row.addStretch(1)
        utensil_row.addWidget(self.energy_label)
        layout.addLayout(utensil_row)

        for index, slot in enumerate(recipe.slots):
            widget = _IngredientSlot(slot, loader, theme, self)
            self.slot_widgets.append(widget)
            self.grid.addWidget(
                widget, index // SLOT_COLUMNS, index % SLOT_COLUMNS,
                Qt.AlignmentFlag.AlignLeft,
            )

        self.apply_theme(theme)

    def set_rows(self, rows: int) -> None:
        self.setFixedHeight(
            34 + rows * SLOT_HEIGHT + max(0, rows - 1) * SLOT_SPACING + 34
        )

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.setStyleSheet(
            "QFrame#DishRecipePanel {"
            f"background: {theme.panel_alt};"
            f"border: 1px solid {theme.border};"
            "border-radius: 12px;"
            "}"
        )
        self.title.setStyleSheet(
            f"color: {theme.text_soft}; font-size: 11px; font-weight: 700;"
        )
        self.hint.setStyleSheet(f"color: {theme.faint}; font-size: 10px;")
        self.utensil_label.setStyleSheet(
            f"color: {theme.text_soft}; font-size: 11px; font-weight: 600;"
        )
        self.energy_label.setStyleSheet(
            f"color: {theme.muted}; font-size: 10px;"
        )
        self.utensil_icon.set_theme(theme)


class DishCard(QWidget):
    layout_requested = Signal(object)

    def __init__(
        self,
        recipe: Recipe,
        loader: IconLoader,
        tooltip: TooltipPopup,
        theme: Theme,
        parent: QWidget | None = None,
        catalog: Catalog | None = None,
        inventory: Inventory | None = None,
    ) -> None:
        super().__init__(parent)
        self.recipe = recipe
        self._loader = loader
        self._tooltip = tooltip
        self._theme = theme
        self._catalog = catalog
        self._inventory = inventory
        self._expanded = False
        self._hover = 0.0
        self._hover_anim: QVariantAnimation | None = None
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(280)
        self._hover_timer.timeout.connect(self._show_tooltip)
        self._panel: _RecipePanel | None = None
        self._expanded_height = DISH_CARD_HEIGHT

        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)
        self.header = _DishHeader(loader, theme, self)
        self.header.installEventFilter(self)
        self.header.icon.set_source(
            recipe.icon_source, "placeholders/missing.svg", recipe.name[:1]
        )
        self.header.set_content(recipe, False)
        self.header.clicked.connect(self.toggle)
        root.addWidget(self.header)

        self.panel_host = QWidget(self)
        self.panel_host.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        panel_host_layout = QVBoxLayout(self.panel_host)
        panel_host_layout.setContentsMargins(0, 0, 0, 0)
        self.panel_host.hide()
        root.addWidget(self.panel_host)

        bottom = QWidget(self)
        bottom.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        bottom.setFixedHeight(22)
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(0, 0, 34, 0)
        bottom_layout.setSpacing(6)
        self.category_chip = QLabel(recipe.category_short)
        self.type_chip = QLabel(recipe.dish_type)
        self.quality_chip = QLabel(recipe.quality)
        for chip in (self.category_chip, self.type_chip, self.quality_chip):
            chip.setFixedHeight(20)
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chip.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
            )
        self.energy_chip = QLabel(recipe.energy_text)
        self.energy_chip.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.energy_chip.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        bottom_layout.addWidget(self.category_chip, 0)
        bottom_layout.addWidget(self.type_chip, 0)
        bottom_layout.addStretch(1)
        bottom_layout.addWidget(self.energy_chip, 0)
        self.mastery_button = QPushButton("○", self)
        self.mastery_button.setObjectName("MasteryButton")
        self.mastery_button.setFixedSize(28, 28)
        self.mastery_button.clicked.connect(self._toggle_mastery)
        self._sync_mastery()
        self.bottom = bottom
        root.addWidget(bottom)
        root.addStretch(1)

        self.set_theme(theme)
        self._sync_geometry()

    def resizeEvent(self, event) -> None:  # noqa: N802
        self.mastery_button.move(self.width() - 41, self.height() - 38)
        super().resizeEvent(event)

    def _sync_mastery(self) -> None:
        mastered = bool(self._inventory and self._inventory.is_mastered(self.recipe.id))
        self.mastery_button.setText("✓" if mastered else "○")
        self.mastery_button.setToolTip("已掌握 · 点击取消" if mastered else "点击标记为已掌握")
        color = self._theme.accent if mastered else self._theme.border_strong
        self.mastery_button.setStyleSheet(f"border: 2px solid {color}; border-radius: 14px; background: {color if mastered else self._theme.card}; color: {self._theme.panel if mastered else color}; font-weight: 700;")

    def _toggle_mastery(self) -> None:
        if self._inventory:
            self._inventory.set_mastered(self.recipe.id, not self._inventory.is_mastered(self.recipe.id))
        self._sync_mastery()

    def update_inventory(self) -> None:
        if self._panel is None or self._catalog is None or self._inventory is None:
            return
        status = check_recipe(self.recipe, self._catalog, self._inventory)
        for widget, state in zip(self._panel.slot_widgets, status.slots):
            widget.stock_status = "特殊槽位" if state.special else f"库存 {state.available} · {'充足' if state.allocated else '缺少'}"
            widget.update()

    # ------------------------------------------------------------------ state
    @property
    def expanded(self) -> bool:
        return self._expanded

    def _rows(self) -> int:
        return max(1, math.ceil(max(1, self.recipe.slot_count) / SLOT_COLUMNS))

    def _panel_height(self) -> int:
        rows = self._rows()
        return 34 + rows * SLOT_HEIGHT + max(0, rows - 1) * SLOT_SPACING + 34

    def _sync_geometry(self) -> None:
        self._expanded_height = (
            12 + DISH_HEADER_HEIGHT + 8 + self._panel_height() + 40
        )
        if self._expanded:
            self.setMinimumSize(DISH_EXPANDED_WIDTH, self._expanded_height)
            self.resize(DISH_EXPANDED_WIDTH, self._expanded_height)
        else:
            self.setMinimumSize(DISH_CARD_WIDTH, DISH_CARD_HEIGHT)
            self.resize(DISH_CARD_WIDTH, DISH_CARD_HEIGHT)
        self.updateGeometry()

    def sizeHint(self) -> QSize:  # noqa: N802
        if self._expanded:
            return QSize(DISH_EXPANDED_WIDTH, self._expanded_height)
        return QSize(DISH_CARD_WIDTH, DISH_CARD_HEIGHT)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()

    def toggle(self) -> None:
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded: bool) -> None:
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self._hover_timer.stop()
        self._tooltip.hide_for(self)
        if expanded:
            self._ensure_panel()
            self.update_inventory()
            self.panel_host.show()
            self.panel_host.setFixedHeight(self._panel_height())
            self.bottom.hide()
        else:
            self.panel_host.hide()
            self.bottom.show()
        self.header.set_content(self.recipe, expanded)
        self._sync_geometry()
        self.update()
        self.layout_requested.emit(self)
        if expanded:
            self.raise_()

    def _ensure_panel(self) -> None:
        if self._panel is not None:
            return
        self._panel = _RecipePanel(
            self.recipe, self._loader, self._theme, self.panel_host
        )
        self._panel.set_rows(self._rows())
        layout = self.panel_host.layout()
        if layout is not None:
            layout.addWidget(self._panel)

    # ------------------------------------------------------------------ hover
    def enterEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(1.0)
        self._begin_hover()
        super().enterEvent(event)

    def _begin_hover(self) -> None:
        self._tooltip.claim_hover(self)
        self._hover_timer.start()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.header and event.type() == QEvent.Type.Enter:
            self._begin_hover()
        return super().eventFilter(watched, event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(0.0)
        self._hover_timer.stop()
        self._tooltip.hide_for(self)
        super().leaveEvent(event)

    def _show_tooltip(self) -> None:
        if (
            self.isVisible()
            and self._tooltip.owns_hover(self)
            and _pointer_owner() is self
        ):
            self._tooltip.show_recipe(self.recipe, self, self._catalog, self._inventory)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._hover_timer.stop()
        self._tooltip.hide_for(self)
        super().hideEvent(event)

    def _animate_hover(self, target: float) -> None:
        if self._hover_anim is None:
            self._hover_anim = QVariantAnimation(self)
            self._hover_anim.setDuration(150)
            self._hover_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._hover_anim.valueChanged.connect(self._on_hover_value)
        self._hover_anim.stop()
        self._hover_anim.setStartValue(self._hover)
        self._hover_anim.setEndValue(target)
        self._hover_anim.start()

    def _on_hover_value(self, value) -> None:
        self._hover = float(value)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.toggle()
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------ theme
    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self._sync_mastery()
        self.header.apply_theme(theme)
        self.header.badge.setStyleSheet(
            _chip_style(
                theme,
                theme.dish_quality_color(self.recipe.quality_key),
                _rgba(theme.dish_quality_color(self.recipe.quality_key), 26),
            )
        )
        chip_color = theme.muted
        chip_background = theme.panel_alt
        self.category_chip.setStyleSheet(
            _chip_style(theme, theme.accent_text, theme.accent_soft)
        )
        self.type_chip.setStyleSheet(_chip_style(theme, chip_color, chip_background))
        self.quality_chip.setStyleSheet(
            _chip_style(
                theme,
                theme.dish_quality_color(self.recipe.quality_key),
                chip_background,
            )
        )
        self.energy_chip.setStyleSheet(
            f"color: {theme.muted}; font-size: 10px;"
        )
        if self._panel is not None:
            self._panel.apply_theme(theme)
        self.update()

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        theme = self._theme
        quality_color = theme.dish_quality_color(self.recipe.quality_key)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        shadow = QPainterPath()
        shadow.addRoundedRect(rect.translated(0, 2), 18, 18)
        painter.fillPath(
            shadow, _alpha(theme.shadow, 26 if not theme.is_dark else 70)
        )

        base = QColor(theme.card)
        if self._expanded:
            base = _blend(theme.card, theme.accent_soft, 0.20)
        elif self._hover > 0:
            base = _blend(theme.card, theme.card_hover, self._hover)
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        painter.fillPath(path, base)

        border = _blend(theme.border, quality_color, 0.45)
        if self._expanded or self._hover > 0.05:
            border = QColor(quality_color)
        painter.setPen(QPen(border, 1.6 if (self._hover > 0.05 or self._expanded) else 1.0))
        painter.drawPath(path)

        band = QPainterPath()
        band.addRoundedRect(
            QRectF(rect.x() + 1, rect.y() + 14, 3.5, rect.height() - 28), 1.75, 1.75
        )
        painter.fillPath(band, QColor(quality_color))

        if self.hasFocus():
            focus = QPainterPath()
            focus.addRoundedRect(rect.adjusted(4, 4, -4, -4), 14, 14)
            painter.setPen(QPen(_alpha(theme.accent, 110), 1.0, Qt.PenStyle.DashLine))
            painter.drawPath(focus)
        painter.end()
