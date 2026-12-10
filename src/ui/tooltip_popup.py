"""Rich hover popup for base materials and individual variants."""

from __future__ import annotations

from typing import Iterable

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import delete, isValid

from data_loader import Material, Variant
from app_paths import asset_path
from recipe_loader import Recipe
from recipe_inventory import check_recipe
from text_utils import color_label, quality_label
from theme import Theme


def _rgba(hex_color: str, alpha: int) -> str:
    color = QColor(hex_color)
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"


class _Chip(QLabel):
    def __init__(self, text: str, color: str, background: str, parent=None) -> None:
        super().__init__(text, parent)
        self.setStyleSheet(
            "QLabel {"
            f"background: {background}; color: {color};"
            "border-radius: 7px; padding: 3px 8px;"
            "font-size: 11px; font-weight: 600;"
            "}"
        )


class TooltipPopup(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setObjectName("TooltipPanel")
        self.setFixedWidth(374)
        self._theme: Theme | None = None
        self._current_anchor: QWidget | None = None
        self._current_object: tuple[str, str] | None = None
        self._hover_anchor: QWidget | None = None
        self._root_layout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(0, 0, 0, 0)
        self._content: QWidget | None = None
        self._reset()
        self.hide()

    def apply_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.setStyleSheet(
            f"QLabel {{ color: {theme.text}; background: transparent; }}"
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        theme = self._theme
        if theme is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.fillPath(path, QColor(theme.panel))
        painter.setPen(QPen(QColor(theme.border_strong), 1.0))
        painter.drawPath(path)
        painter.end()

    def show_material(self, material: Material, anchor: QWidget) -> None:
        theme = self._theme
        if theme is None:
            return
        self._reset()
        self._current_object = ("material", material.id)
        self._add_header(
            material.name,
            f"基础材料 · {material.category_label} · {material.variant_count} 个变种",
            f"×{material.variant_count}",
            theme,
        )
        kinds = material.kinds or (material.category_label,)
        self._add_chip_block("种类", [(kind, theme.accent_text, _rgba(theme.accent, 38)) for kind in kinds], theme)
        if material.colors:
            self._add_chip_block(
                "颜色",
                [
                    (
                        color_label(color),
                        theme.ingredient_color(color),
                        _rgba(theme.ingredient_color(color), 32),
                    )
                    for color in material.colors
                ],
                theme,
            )
        self._add_chip_block(
            "品质",
            [
                (
                    quality_label(key),
                    theme.quality_color(key),
                    _rgba(theme.quality_color(key), 32),
                )
                for key in material.qualities
            ],
            theme,
        )
        if material.recipe_slots:
            self._add_chip_block(
                "菜谱槽位",
                [
                    (slot, theme.text_soft, _rgba(theme.border_strong, 60))
                    for slot in material.recipe_slots
                ],
                theme,
            )
        self._add_footer("点击主卡展开全部变种 · 悬停子变种查看精确属性", theme)
        self._present(anchor)

    def show_variant(self, variant: Variant, base: Material, anchor: QWidget) -> None:
        theme = self._theme
        if theme is None:
            return
        self._reset()
        self._current_object = ("variant", variant.id)
        self._add_header(
            variant.name,
            f"子变种 · {base.name} · {quality_label(variant.quality)}",
            quality_label(variant.quality, short=True),
            theme,
            badge_color=theme.quality_color(variant.quality),
        )
        if variant.colors:
            self._add_chip_block(
                "颜色",
                [
                    (
                        color_label(color),
                        theme.ingredient_color(color),
                        _rgba(theme.ingredient_color(color), 32),
                    )
                    for color in variant.colors
                ],
                theme,
            )
        self._add_chip_block(
            "品质",
            [
                (
                    variant.quality_label,
                    theme.quality_color(variant.quality),
                    _rgba(theme.quality_color(variant.quality), 32),
                )
            ],
            theme,
        )
        slot_conditions = list(
            dict.fromkeys(slot.condition for slot in variant.recipe_slots if slot.condition)
        )
        if slot_conditions:
            self._add_chip_block(
                "可匹配",
                [
                    (condition, theme.accent_text, _rgba(theme.accent, 34))
                    for condition in slot_conditions
                ],
                theme,
            )
        if variant.tags:
            self._add_chip_block(
                "标签",
                [
                    (tag, theme.muted, _rgba(theme.border_strong, 45))
                    for tag in variant.tags[:8]
                ],
                theme,
            )
        self._add_footer("点击选中此变种 · 不会收起整张材料卡", theme)
        self._present(anchor)

    def show_recipe(self, recipe: Recipe, anchor: QWidget, catalog=None, inventory=None) -> None:
        theme = self._theme
        if theme is None:
            return
        self._reset()
        self._current_object = ("recipe", recipe.id)
        if catalog is not None and inventory is not None:
            enough = check_recipe(recipe, catalog, inventory).enough
            status = QLabel("·当前库存足够" if enough else "·当前库存缺少")
            status.setObjectName("RecipeInventoryStatus")
            status.setStyleSheet(f"color: {theme.color_red if enough else theme.color_green}; font-size: 14px; font-weight: 700;")
            self._layout.addWidget(status)
        quality_color = theme.dish_quality_color(recipe.quality_key)
        self._add_header(
            recipe.name,
            f"{recipe.category} · {recipe.dish_type} · {recipe.utensil}",
            recipe.quality,
            theme,
            badge_color=quality_color,
            icon=recipe.icon,
        )
        self._add_info_line("力气", recipe.energy_text, theme)
        self._add_info_line("厨具", f"{recipe.utensil} · 需要 {recipe.slot_count} 格原料", theme)
        chips: list[tuple[str, str, str]] = []
        for slot in recipe.slots:
            if slot.quality_key:
                color = theme.quality_color(slot.quality_key)
            elif slot.color_key:
                color = theme.ingredient_color(slot.color_key)
            else:
                color = theme.text_soft
            text = f"{slot.label} · {slot.name}"
            if slot.note:
                text += f"（{slot.note}）"
            chips.append((text, color, _rgba(color, 30)))
        self._add_chip_block("原料", chips, theme, per_row=1)
        if recipe.special and recipe.notes:
            self._add_chip_block(
                "特殊配方",
                [
                    (note, theme.accent_text, _rgba(theme.accent, 36))
                    for note in recipe.notes
                ],
                theme,
                per_row=1,
            )
        self._add_footer("点击卡片展开完整配方 · 再点一次收起", theme)
        self._present(anchor)

    # ------------------------------------------------------------------ build
    def _reset(self) -> None:
        # No graphics-effect cache and no deferred child widgets surviving a
        # content switch on the Windows translucent native tooltip surface.
        self.hide()
        if self._content is not None:
            self._root_layout.removeWidget(self._content)
            delete(self._content)
        self._content = QWidget(self)
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(18, 16, 18, 15)
        self._layout.setSpacing(8)
        self._root_layout.addWidget(self._content)

    def _add_header(
        self,
        title: str,
        subtitle: str,
        badge: str,
        theme: Theme,
        badge_color: str | None = None,
        icon: str = "",
    ) -> None:
        row = QHBoxLayout()
        row.setSpacing(8)
        if icon:
            path = asset_path(icon)
            if path is not None and path.is_file():
                icon_label = QLabel()
                icon_label.setPixmap(QPixmap(str(path)).scaled(34, 34, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                row.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("TooltipTitle")
        title_label.setStyleSheet(
            f"font-size: 17px; font-weight: 700; color: {theme.text};"
        )
        title_label.setWordWrap(True)
        subtitle_label = QLabel(subtitle)
        subtitle_label.setStyleSheet(f"font-size: 11px; color: {theme.muted};")
        subtitle_label.setWordWrap(True)
        text_box.addWidget(title_label)
        text_box.addWidget(subtitle_label)
        row.addLayout(text_box, 1)
        badge_label = QLabel(badge)
        color = badge_color or theme.accent
        badge_label.setStyleSheet(
            "QLabel {"
            f"background: {_rgba(color, 38)}; color: {color};"
            "border-radius: 8px; padding: 3px 8px;"
            "font-size: 11px; font-weight: 700;"
            "}"
        )
        row.addWidget(badge_label, 0, Qt.AlignmentFlag.AlignTop)
        self._layout.addLayout(row)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.border}; border: none;")
        self._layout.addWidget(line)

    def _add_chip_block(
        self,
        caption: str,
        chips: Iterable[tuple[str, str, str]],
        theme: Theme,
        per_row: int = 3,
    ) -> None:
        values = list(chips)
        if not values:
            return
        for index in range(0, len(values), per_row):
            row = QHBoxLayout()
            row.setSpacing(6)
            if index == 0:
                label = QLabel(caption)
                label.setFixedWidth(61)
                label.setStyleSheet(
                    f"font-size: 11px; color: {theme.muted}; font-weight: 600;"
                )
                row.addWidget(label, 0, Qt.AlignmentFlag.AlignTop)
            else:
                spacer = QLabel("")
                spacer.setFixedWidth(61)
                row.addWidget(spacer)
            for text, color, background in values[index : index + per_row]:
                row.addWidget(_Chip(text, color, background), 0, Qt.AlignmentFlag.AlignTop)
            row.addStretch(1)
            self._layout.addLayout(row)

    def _add_info_line(self, caption: str, value: str, theme: Theme) -> None:
        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel(caption)
        label.setFixedWidth(61)
        label.setStyleSheet(
            f"font-size: 11px; color: {theme.muted}; font-weight: 600;"
        )
        value_label = QLabel(value)
        value_label.setWordWrap(True)
        value_label.setStyleSheet(f"font-size: 12px; color: {theme.text_soft};")
        row.addWidget(label, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(value_label, 1)
        self._layout.addLayout(row)

    def _add_footer(self, text: str, theme: Theme) -> None:
        footer = QLabel(text)
        footer.setWordWrap(True)
        footer.setStyleSheet(
            f"font-size: 10px; color: {theme.faint}; padding-top: 3px;"
        )
        self._layout.addWidget(footer)

    def _present(self, anchor: QWidget) -> None:
        self._current_anchor = anchor
        self._layout.activate()
        self.layout().activate()
        self.adjustSize()
        self.updateGeometry()
        global_pos = anchor.mapToGlobal(QPoint(0, 0))
        screen = QGuiApplication.screenAt(global_pos)
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        available = screen.availableGeometry()
        x = global_pos.x() + anchor.width() + 14
        y = global_pos.y() - 4
        if x + self.width() > available.right():
            x = global_pos.x() - self.width() - 14
        x = max(available.left() + 8, min(x, available.right() - self.width() - 8))
        y = max(available.top() + 8, min(y, available.bottom() - self.height() - 8))
        self.move(x, y)
        self.show()
        self.raise_()
        self._content.update()
        self.repaint()

    def claim_hover(self, anchor: QWidget) -> None:
        previous = self._hover_anchor
        if previous is anchor:
            return
        if previous is not None and isValid(previous):
            previous._hover_timer.stop()
        self.hide_for()
        self._hover_anchor = anchor

    def owns_hover(self, anchor: QWidget) -> bool:
        return self._hover_anchor is anchor

    def hide_for(self, anchor: QWidget | None = None) -> None:
        if anchor is None or anchor is self._hover_anchor:
            self._hover_anchor = None
        if anchor is None or anchor is self._current_anchor:
            self.hide()
            self._current_anchor = None
            self._current_object = None
