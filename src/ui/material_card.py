"""Base-material card and its expandable variant tiles."""

from __future__ import annotations

import math

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QRect,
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
    QFrame,
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from data_loader import Material, Variant
from inventory import Inventory
from text_utils import color_label, quality_label
from theme import Theme
from ui.icon_loader import IconLoader
from ui.icon_view import IconView
from ui.tooltip_popup import TooltipPopup

CARD_WIDTH = 194
CARD_HEIGHT = 150
EXPANDED_WIDTH = 630
HEADER_HEIGHT = 66
TILE_WIDTH = 140
TILE_HEIGHT = 78
GRID_COLUMNS = 4
GRID_SPACING = 8


def _pointer_owner() -> QWidget | None:
    """Resolve the actual card/tile under the cursor, including icon children."""
    widget = QApplication.widgetAt(QCursor.pos())
    while widget is not None:
        if isinstance(widget, (MaterialCard, VariantTile)):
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


class _QualityDots(QWidget):
    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._qualities: list[str] = []
        self.setFixedHeight(14)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_qualities(self, qualities) -> None:
        self._qualities = list(qualities)
        self.setFixedWidth(max(6, 10 * len(self._qualities)))
        self.update()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        if not self._qualities:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        x = 0.0
        for quality in self._qualities:
            painter.setBrush(QColor(self._theme.quality_color(quality)))
            painter.drawEllipse(QRectF(x, 4.0, 6.0, 6.0))
            x += 10.0
        painter.end()


class _ColorDots(QWidget):
    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._colors: list[str] = []
        self.setFixedHeight(14)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_colors(self, colors) -> None:
        self._colors = list(colors)
        self.setFixedWidth(max(6, 10 * len(self._colors)))
        self.update()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        if not self._colors:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        x = 0.0
        for color in self._colors:
            painter.setBrush(QColor(self._theme.ingredient_color(color)))
            painter.drawEllipse(QRectF(x, 4.0, 6.0, 6.0))
            x += 10.0
        painter.end()


class _CategoryChip(QLabel):
    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setFixedHeight(20)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.setStyleSheet(
            "QLabel {"
            f"background: {theme.accent_soft}; color: {theme.accent_text};"
            "border-radius: 8px; padding: 1px 8px;"
            "font-size: 10px; font-weight: 700;"
            "}"
        )


class _CountBadge(QLabel):
    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.setStyleSheet(
            "QLabel {"
            f"background: {theme.panel_alt}; color: {theme.muted};"
            "border-radius: 7px; padding: 1px 6px;"
            "font-size: 10px; font-weight: 700;"
            "}"
        )


class _CardHeader(QWidget):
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
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setFixedHeight(HEADER_HEIGHT)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.icon = IconView(loader, theme, 58, 16, self)
        self.name = QLabel("")
        self.name.setWordWrap(True)
        self.name.setMaximumHeight(43)
        self.name.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.subtitle = QLabel("")
        self.subtitle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(1)
        text_box.addWidget(self.name)
        text_box.addWidget(self.subtitle)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(text_box, 1)
        self.chevron = QLabel("＋")
        self.chevron.setFixedWidth(18)
        self.chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_content(self, material: Material, expanded: bool) -> None:
        self.name.setText(material.name)
        if expanded:
            self.subtitle.setText(f"{material.variant_count} 个变种 · 点击标题收起")
            self.chevron.setText("−")
        elif material.variant_count == 1:
            self.subtitle.setText("单一形态 · 点击展开")
            self.chevron.setText("＋")
        else:
            self.subtitle.setText(f"{material.variant_count} 个变种 · 点击展开")
            self.chevron.setText("＋")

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


class _VariantPanel(QFrame):
    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setObjectName("VariantPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 9, 10, 9)
        layout.setSpacing(6)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.title = QLabel("全部变种")
        self.hint = QLabel("点击主卡可收起")
        self.hint.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        title_row.addWidget(self.title)
        title_row.addStretch(1)
        title_row.addWidget(self.hint)
        layout.addLayout(title_row)
        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(GRID_SPACING)
        self.grid.setVerticalSpacing(GRID_SPACING)
        for column in range(GRID_COLUMNS):
            self.grid.setColumnStretch(column, 1)
        layout.addLayout(self.grid)
        self._layout = layout

    def set_rows(self, rows: int) -> None:
        self.setFixedHeight(39 + rows * TILE_HEIGHT + max(0, rows - 1) * GRID_SPACING)

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.setStyleSheet(
            "QFrame#VariantPanel {"
            f"background: {theme.panel_alt};"
            f"border: 1px solid {theme.border};"
            "border-radius: 12px;"
            "}"
        )
        self.title.setStyleSheet(
            f"color: {theme.text_soft}; font-size: 11px; font-weight: 700;"
        )
        self.hint.setStyleSheet(f"color: {theme.faint}; font-size: 10px;")


class VariantTile(QWidget):
    activated = Signal(object)

    def __init__(
        self,
        variant: Variant,
        base: Material,
        loader: IconLoader,
        tooltip: TooltipPopup,
        theme: Theme,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.variant = variant
        self.base = base
        self._loader = loader
        self._tooltip = tooltip
        self._theme = theme
        self._hover = False
        self._selected = False
        self.owned_count = 0
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(210)
        self._hover_timer.timeout.connect(self._show_tooltip)
        self.setFixedSize(TILE_WIDTH, TILE_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.icon = IconView(loader, theme, 44, 11, self)
        self.icon.set_source(
            variant.icon, variant.placeholder, variant.name[:1]
        )
        self.icon.move(9, 17)
        self.icon.show()

    def set_selected(self, selected: bool) -> None:
        if self._selected == selected:
            return
        self._selected = selected
        self.update()

    def set_owned(self, count: int) -> None:
        """Show a compact owned-quantity pill when the user saved a count."""
        try:
            number = max(0, int(count))
        except (TypeError, ValueError):
            number = 0
        if self.owned_count != number:
            self.owned_count = number
            self.update()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.icon.set_theme(theme)
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()
        self._tooltip.claim_hover(self)
        self._hover_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()
        self._hover_timer.stop()
        self._tooltip.hide_for(self)
        super().leaveEvent(event)

    def _show_tooltip(self) -> None:
        if self.isVisible() and self._tooltip.owns_hover(self) and _pointer_owner() is self:
            self._tooltip.show_variant(self.variant, self.base, self)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._hover_timer.stop()
        self._tooltip.hide_for(self)
        super().hideEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._tooltip.hide_for(self)
            self.activated.emit(self.variant)
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        theme = self._theme
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 12, 12)
        if self._selected:
            background = QColor(theme.accent_soft)
            border = QColor(theme.accent)
        else:
            background = QColor(theme.card)
            border = QColor(theme.accent if self._hover else theme.border)
        painter.fillPath(path, background)
        painter.setPen(QPen(border, 1.4 if (self._selected or self._hover) else 1.0))
        painter.drawPath(path)

        text_left = 60
        text_width = self.width() - text_left - 8
        name_font = QFont(self.font())
        name_font.setPixelSize(11)
        name_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(name_font)
        painter.setPen(QColor(theme.text))
        name = QFontMetrics(name_font).elidedText(
            self.variant.name, Qt.TextElideMode.ElideRight, text_width
        )
        painter.drawText(
            QRect(text_left, 14, text_width, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            name,
        )

        quality_font = QFont(self.font())
        quality_font.setPixelSize(9)
        painter.setFont(quality_font)
        quality_color = theme.quality_color(self.variant.quality)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(quality_color))
        painter.drawEllipse(QRectF(text_left, 39, 5, 5))
        painter.setPen(QColor(quality_color))
        painter.drawText(
            QRect(text_left + 9, 33, text_width - 9, 15),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            quality_label(self.variant.quality, short=True),
        )

        x = float(text_left)
        for color in self.variant.colors[:4]:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.ingredient_color(color)))
            painter.drawEllipse(QRectF(x, 57, 6, 6))
            x += 10

        if self.owned_count:
            badge_font = QFont(self.font())
            badge_font.setPixelSize(9)
            badge_font.setWeight(QFont.Weight.Bold)
            painter.setFont(badge_font)
            badge_text = f"×{self.owned_count}"
            badge_width = QFontMetrics(badge_font).horizontalAdvance(badge_text) + 11
            badge_rect = QRectF(
                self.width() - 6 - badge_width, self.height() - 20.0, badge_width, 14.0
            )
            badge_path = QPainterPath()
            badge_path.addRoundedRect(badge_rect, 7, 7)
            painter.fillPath(badge_path, QColor(theme.accent_soft))
            painter.setPen(QPen(QColor(theme.accent), 0.8))
            painter.drawPath(badge_path)
            painter.setPen(QColor(theme.accent_text))
            painter.drawText(
                badge_rect,
                Qt.AlignmentFlag.AlignCenter,
                badge_text,
            )

        if self._selected:
            painter.setBrush(QColor(theme.accent))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(self.width() - 15, 8, 9, 9))
            painter.setPen(QPen(QColor("white"), 1.4))
            painter.drawLine(self.width() - 12, 12, self.width() - 10, 14)
            painter.drawLine(self.width() - 10, 14, self.width() - 7, 10)
        painter.end()


class MaterialCard(QWidget):
    layout_requested = Signal(object)
    variant_selected = Signal(object, object)

    def __init__(
        self,
        material: Material,
        loader: IconLoader,
        tooltip: TooltipPopup,
        theme: Theme,
        parent: QWidget | None = None,
        *,
        inventory: Inventory | None = None,
    ) -> None:
        super().__init__(parent)
        self.material = material
        self._loader = loader
        self._tooltip = tooltip
        self._theme = theme
        self._inventory = inventory
        self._expanded = False
        self._hover = 0.0
        self._hover_anim: QVariantAnimation | None = None
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(280)
        self._hover_timer.timeout.connect(self._show_tooltip)
        self._variant_tiles: list[VariantTile] = []
        self._selected_variant_id: str | None = None
        self._variants_built = False
        self._expanded_height = CARD_HEIGHT

        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)
        self.header = _CardHeader(loader, theme, self)
        self.header.installEventFilter(self)
        self.header.icon.set_source(
            material.icon, material.placeholder, material.name[:1]
        )
        self.header.set_content(material, False)
        self.header.clicked.connect(self.toggle)
        root.addWidget(self.header)

        self.panel = _VariantPanel(theme, self)
        self.panel.hide()
        root.addWidget(self.panel)

        bottom = QWidget(self)
        bottom.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        bottom.setFixedHeight(22)
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(6)
        self.category_chip = _CategoryChip(theme, bottom)
        self.category_chip.setText(
            "特殊" if not material.primary_category else material.primary_category
        )
        self.category_chip.apply_theme(theme)
        self.quality_dots = _QualityDots(theme, bottom)
        self.quality_dots.set_qualities(material.qualities)
        self.color_dots = _ColorDots(theme, bottom)
        self.color_dots.set_colors(material.colors)
        self.count_badge = _CountBadge(theme, bottom)
        self.count_badge.setText(f"×{material.variant_count}")
        self.count_badge.apply_theme(theme)
        self.owned_badge = _CountBadge(theme, bottom)
        self.owned_badge.setText("持有 0")
        self.owned_badge.hide()
        bottom_layout.addWidget(self.category_chip, 0)
        bottom_layout.addWidget(self.quality_dots, 0)
        bottom_layout.addWidget(self.color_dots, 0)
        bottom_layout.addStretch(1)
        bottom_layout.addWidget(self.owned_badge, 0)
        bottom_layout.addWidget(self.count_badge, 0)
        self.bottom = bottom
        root.addWidget(bottom)
        root.addStretch(1)

        self.update_inventory()
        self._apply_theme_to_children()
        self._sync_geometry()

    # ------------------------------------------------------------------ state
    @property
    def expanded(self) -> bool:
        return self._expanded

    def _sync_geometry(self) -> None:
        rows = max(1, math.ceil(self.material.variant_count / GRID_COLUMNS))
        panel_height = 39 + rows * TILE_HEIGHT + max(0, rows - 1) * GRID_SPACING
        self._expanded_height = 12 + HEADER_HEIGHT + 8 + panel_height + 12
        self.panel.set_rows(rows)
        self.updateGeometry()
        if self._expanded:
            self.setMinimumSize(EXPANDED_WIDTH, self._expanded_height)
            self.resize(EXPANDED_WIDTH, self._expanded_height)
        else:
            self.setMinimumSize(CARD_WIDTH, CARD_HEIGHT)
            self.resize(CARD_WIDTH, CARD_HEIGHT)

    def sizeHint(self) -> QSize:  # noqa: N802
        if self._expanded:
            return QSize(EXPANDED_WIDTH, self._expanded_height)
        return QSize(CARD_WIDTH, CARD_HEIGHT)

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
            self._ensure_variants()
            self.panel.show()
            self.bottom.hide()
        else:
            self.panel.hide()
            self.bottom.show()
        self.header.set_content(self.material, expanded)
        if expanded:
            self.setMinimumSize(EXPANDED_WIDTH, self._expanded_height)
        else:
            self.setMinimumSize(CARD_WIDTH, CARD_HEIGHT)
        self._sync_geometry()
        self.update()
        self.layout_requested.emit(self)
        if expanded:
            # Keep the expanded card above neighbours during the brief reflow
            # animation, preventing transient overlap from hiding it.
            self.raise_()

    def _ensure_variants(self) -> None:
        if self._variants_built:
            return
        self._variants_built = True
        for index, variant in enumerate(self.material.variants):
            tile = VariantTile(
                variant,
                self.material,
                self._loader,
                self._tooltip,
                self._theme,
                self.panel,
            )
            tile.activated.connect(self._on_variant_activated)
            self.panel.grid.addWidget(
                tile, index // GRID_COLUMNS, index % GRID_COLUMNS
            )
            self._variant_tiles.append(tile)
            if self._inventory is not None:
                tile.set_owned(self._inventory.count(self.material.id, variant.id))
        self.panel.title.setText(f"全部变种 · {self.material.variant_count}")

    def _on_variant_activated(self, variant: Variant) -> None:
        self._selected_variant_id = variant.id
        for tile in self._variant_tiles:
            tile.set_selected(tile.variant.id == variant.id)
        self.variant_selected.emit(self.material, variant)

    def update_inventory(self) -> None:
        """Refresh the owned-count badge and every variant pill."""
        total = (
            self._inventory.material_total(self.material.id)
            if self._inventory is not None
            else 0
        )
        if total > 0:
            self.owned_badge.setText(f"持有 {total}")
            self.owned_badge.show()
            self.count_badge.hide()
        else:
            self.owned_badge.hide()
            self.count_badge.show()
        for tile in self._variant_tiles:
            count = (
                self._inventory.count(self.material.id, tile.variant.id)
                if self._inventory is not None
                else 0
            )
            tile.set_owned(count)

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

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._tooltip.owns_hover(self) and _pointer_owner() is self:
            self._begin_hover()
        super().mouseMoveEvent(event)

    def hideEvent(self, event) -> None:  # noqa: N802
        self._hover_timer.stop()
        self._tooltip.hide_for(self)
        super().hideEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._animate_hover(0.0)
        self._hover_timer.stop()
        self._tooltip.hide_for(self)
        super().leaveEvent(event)

    def _show_tooltip(self) -> None:
        if self.isVisible() and self._tooltip.owns_hover(self) and _pointer_owner() is self:
            self._tooltip.show_material(self.material, self)

    def _animate_hover(self, target: float) -> None:
        if self._hover_anim is None:
            self._hover_anim = QVariantAnimation(self)
            self._hover_anim.setDuration(140)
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
        if event.button() == Qt.MouseButton.LeftButton and not self._expanded:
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
        self._apply_theme_to_children()
        for tile in self._variant_tiles:
            tile.set_theme(theme)
        self.update()

    def _apply_theme_to_children(self) -> None:
        self.header.apply_theme(self._theme)
        self.panel.apply_theme(self._theme)
        self.category_chip.apply_theme(self._theme)
        self.quality_dots.set_theme(self._theme)
        self.color_dots.set_theme(self._theme)
        self.count_badge.apply_theme(self._theme)
        self.owned_badge.apply_theme(self._theme)
        self.owned_badge.setStyleSheet(
            "QLabel {"
            f"background: {self._theme.accent_soft}; color: {self._theme.accent_text};"
            "border-radius: 7px; padding: 1px 6px;"
            "font-size: 10px; font-weight: 700;"
            "}"
        )

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        theme = self._theme
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        shadow = QPainterPath()
        shadow.addRoundedRect(rect.translated(0, 2), 18, 18)
        painter.fillPath(
            shadow,
            _alpha(theme.shadow, 26 if not theme.is_dark else 70),
        )

        base = QColor(theme.card)
        if self._expanded:
            base = _blend(theme.card, theme.accent_soft, 0.22)
        elif self._hover > 0:
            base = _blend(theme.card, theme.card_hover, self._hover)
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        painter.fillPath(path, base)

        border = _blend(theme.border, theme.accent, self._hover)
        if self._expanded:
            border = QColor(theme.accent)
        painter.setPen(QPen(border, 1.6 if (self._hover > 0.05 or self._expanded) else 1.0))
        painter.drawPath(path)

        if self.hasFocus():
            focus = QPainterPath()
            focus.addRoundedRect(rect.adjusted(4, 4, -4, -4), 14, 14)
            painter.setPen(QPen(_alpha(theme.accent, 110), 1.0, Qt.PenStyle.DashLine))
            painter.drawPath(focus)
        painter.end()
