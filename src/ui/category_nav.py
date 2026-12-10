"""Left-hand navigation with two top-level entries: 材料 and 料理.

The material page keeps the original 14-kind parent/child hierarchy.  The recipe
page adds the dish-category list and a freely combinable dish-type list.  Both
pages show live result counts on their buttons.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from data_loader import Catalog
from recipe_loader import (
    ALL,
    DISH_CATEGORY_FILTERS,
    DISH_TYPE_FILTERS,
    RecipeBook,
)
from theme import Theme

ENTRY_MATERIALS = "materials"
ENTRY_RECIPES = "recipes"


class _NavButton(QWidget):
    clicked = Signal(str)

    def __init__(
        self,
        category_id: str,
        label: str,
        count: int,
        theme: Theme,
        depth: int = 0,
        note: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.category_id = category_id
        self.label = label
        self.count = count
        self._theme = theme
        self._depth = depth
        self._active = False
        self._hover = False
        self._note = note
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34 if depth == 0 else 30)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        if note:
            self.setToolTip(note)

    @property
    def active(self) -> bool:
        return self._active

    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self.update()

    def set_count(self, count: int) -> None:
        if self.count != count:
            self.count = count
            self.update()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.category_id)
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.category_id)
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        theme = self._theme
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        if self._active:
            painter.fillPath(path, QColor(theme.nav_selected))
        elif self._hover:
            painter.fillPath(path, QColor(theme.nav_hover))

        if self._active:
            accent_path = QPainterPath()
            accent_path.addRoundedRect(QRectF(1, 8, 3, self.height() - 16), 2, 2)
            painter.fillPath(accent_path, QColor(theme.accent))

        left = 12 + self._depth * 14
        if self._depth:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.border_strong))
            painter.drawEllipse(QRectF(left - 7, self.height() / 2 - 2, 4, 4))

        font = QFont(self.font())
        font.setPixelSize(12 if self._depth == 0 else 11)
        font.setWeight(
            QFont.Weight.DemiBold if self._depth == 0 else QFont.Weight.Normal
        )
        painter.setFont(font)
        text_color = theme.accent_text if self._active else theme.text_soft
        painter.setPen(QColor(text_color))
        text_width = self.width() - left - 46
        label = self.label
        if self.category_id == "其他":
            label = "商店 / 特殊"
        elided = painter.fontMetrics().elidedText(
            label, Qt.TextElideMode.ElideRight, max(20, text_width)
        )
        painter.drawText(
            QRectF(left, 0, text_width, self.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided,
        )

        count_font = QFont(self.font())
        count_font.setPixelSize(10)
        painter.setFont(count_font)
        painter.setPen(
            QColor(theme.accent if self._active else theme.faint)
        )
        painter.drawText(
            QRectF(self.width() - 42, 0, 32, self.height()),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            str(self.count),
        )
        painter.end()


class CategoryNav(QFrame):
    category_changed = Signal(str)
    entry_changed = Signal(str)
    recipe_category_changed = Signal(str)
    recipe_type_changed = Signal(str)

    def __init__(
        self,
        catalog: Catalog,
        theme: Theme,
        parent: QWidget | None = None,
        *,
        recipe_book: RecipeBook | None = None,
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._theme = theme
        self._recipe_book = recipe_book
        self._buttons: dict[str, _NavButton] = {}
        self._recipe_buttons: dict[str, _NavButton] = {}
        self._type_buttons: dict[str, _NavButton] = {}
        self._active = "全部"
        self._active_recipe_category = ALL
        self._active_recipe_type = ALL
        self._entry = ENTRY_MATERIALS
        self.setObjectName("NavPanel")
        self.setFixedWidth(224)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 10)
        outer.setSpacing(8)

        switch = QFrame()
        switch.setObjectName("EntrySwitch")
        switch_layout = QHBoxLayout(switch)
        switch_layout.setContentsMargins(3, 3, 3, 3)
        switch_layout.setSpacing(3)
        self._entry_group = QButtonGroup(self)
        self._entry_group.setExclusive(True)
        self.entry_buttons: dict[str, QPushButton] = {}
        for key, text in ((ENTRY_MATERIALS, "材料"), (ENTRY_RECIPES, "料理")):
            button = QPushButton(text)
            button.setObjectName("EntryTab")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setToolTip(
                "浏览食材材料与变种" if key == ENTRY_MATERIALS else "浏览菜谱与配方"
            )
            switch_layout.addWidget(button, 1)
            self._entry_group.addButton(button)
            self.entry_buttons[key] = button
            button.clicked.connect(lambda _=False, k=key: self._on_entry_clicked(k))
        outer.addWidget(switch)

        self.stack = QStackedWidget()
        self.stack.setObjectName("NavStack")
        self._material_page = self._build_material_page()
        self._recipe_page = self._build_recipe_page()
        self.stack.addWidget(self._material_page)
        self.stack.addWidget(self._recipe_page)
        outer.addWidget(self.stack, 1)

        self.entry_buttons[ENTRY_MATERIALS].setChecked(True)
        self._buttons["全部"].set_active(True)

    # -- material page ---------------------------------------------------
    def _build_material_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        heading = QLabel("材料种类")
        heading.setObjectName("NavSection")
        layout.addWidget(heading)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 2, 0, 2)
        body_layout.setSpacing(2)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)

        for category, depth in self._catalog.category_tree():
            if category.id == "全部":
                button = _NavButton(
                    category.id,
                    "全部材料",
                    category.count,
                    self._theme,
                    0,
                    category.note,
                )
                body_layout.addWidget(button)
                body_layout.addSpacing(4)
                section = QLabel("分类")
                section.setObjectName("NavSection")
                body_layout.addWidget(section)
            else:
                button = _NavButton(
                    category.id,
                    category.label,
                    category.count,
                    self._theme,
                    depth,
                    category.note,
                )
                body_layout.addWidget(button)
            button.clicked.connect(self._on_clicked)
            self._buttons[category.id] = button
        body_layout.addStretch(1)

        legend = QLabel("父类包含子类；点击种类筛选材料")
        legend.setObjectName("Muted")
        legend.setWordWrap(True)
        legend.setStyleSheet("font-size: 9px; line-height: 1.5;")
        layout.addWidget(legend)
        return page

    # -- recipe page -----------------------------------------------------
    def _build_recipe_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 2, 0, 2)
        body_layout.setSpacing(2)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)

        section = QLabel("料理分类")
        section.setObjectName("NavSection")
        body_layout.addWidget(section)
        options = (
            self._recipe_book.categories
            if self._recipe_book is not None
            else tuple(
                (key, label, short) for key, label, short in DISH_CATEGORY_FILTERS
            )
        )
        for option in options:
            if isinstance(option, tuple):
                key, label, short = option
                count = 0
            else:
                key, label, short, count = (
                    option.key,
                    option.label,
                    option.short,
                    option.count,
                )
            button = _NavButton(
                key,
                label if key == ALL else short,
                count,
                self._theme,
                0,
                f"筛选{label}" if key != ALL else "显示全部料理",
            )
            button.clicked.connect(self._on_recipe_category)
            self._recipe_buttons[key] = button
            body_layout.addWidget(button)

        body_layout.addSpacing(6)
        type_section = QLabel("菜品类型")
        type_section.setObjectName("NavSection")
        body_layout.addWidget(type_section)
        type_options = (
            self._recipe_book.types
            if self._recipe_book is not None
            else tuple((key, label) for key, label in DISH_TYPE_FILTERS)
        )
        for option in type_options:
            if isinstance(option, tuple):
                key, label = option
                count = 0
            else:
                key, label, count = option.key, option.label, option.count
            button = _NavButton(
                key,
                label,
                count,
                self._theme,
                1,
                f"只看{label}" if key != ALL else "全部菜品类型",
            )
            button.clicked.connect(self._on_recipe_type)
            self._type_buttons[key] = button
            body_layout.addWidget(button)

        if self._recipe_buttons:
            self._recipe_buttons[ALL].set_active(True)
        if self._type_buttons:
            self._type_buttons[ALL].set_active(True)

        legend = QLabel("分类与类型可自由组合；数字随筛选实时变化")
        legend.setObjectName("Muted")
        legend.setWordWrap(True)
        legend.setStyleSheet("font-size: 9px; line-height: 1.5;")
        layout.addWidget(legend)
        return page

    # -- state -----------------------------------------------------------
    @property
    def entry(self) -> str:
        return self._entry

    @property
    def active_category(self) -> str:
        return self._active

    @property
    def active_recipe_category(self) -> str:
        return self._active_recipe_category

    @property
    def active_recipe_type(self) -> str:
        return self._active_recipe_type

    def _on_entry_clicked(self, entry: str) -> None:
        self.set_entry(entry, emit=True)

    def set_entry(self, entry: str, *, emit: bool = False) -> None:
        if entry not in self.entry_buttons:
            return
        if self._entry != entry:
            self._entry = entry
            self.stack.setCurrentIndex(0 if entry == ENTRY_MATERIALS else 1)
        self.entry_buttons[entry].setChecked(True)
        if emit:
            self.entry_changed.emit(entry)

    def _on_clicked(self, category_id: str) -> None:
        self.set_active(category_id)
        self.category_changed.emit(category_id)

    def set_active(self, category_id: str) -> None:
        if category_id not in self._buttons:
            return
        self._active = category_id
        for key, button in self._buttons.items():
            button.set_active(key == category_id)

    def _on_recipe_category(self, category_id: str) -> None:
        self.set_recipe_category(category_id, emit=False)
        self.recipe_category_changed.emit(category_id)

    def set_recipe_category(
        self, category_id: str, *, emit: bool = True
    ) -> None:
        if category_id not in self._recipe_buttons:
            return
        changed = self._active_recipe_category != category_id
        self._active_recipe_category = category_id
        for key, button in self._recipe_buttons.items():
            button.set_active(key == category_id)
        if emit and changed:
            self.recipe_category_changed.emit(category_id)

    def _on_recipe_type(self, type_id: str) -> None:
        self.set_recipe_type(type_id, emit=False)
        self.recipe_type_changed.emit(type_id)

    def set_recipe_type(self, type_id: str, *, emit: bool = True) -> None:
        if type_id not in self._type_buttons:
            return
        changed = self._active_recipe_type != type_id
        self._active_recipe_type = type_id
        for key, button in self._type_buttons.items():
            button.set_active(key == type_id)
        if emit and changed:
            self.recipe_type_changed.emit(type_id)

    def update_counts(
        self,
        *,
        material_counts: dict[str, int] | None = None,
        category_counts: dict[str, int] | None = None,
        type_counts: dict[str, int] | None = None,
    ) -> None:
        if material_counts:
            for key, value in material_counts.items():
                button = self._buttons.get(key)
                if button is not None:
                    button.set_count(value)
        if category_counts:
            for key, value in category_counts.items():
                button = self._recipe_buttons.get(key)
                if button is not None:
                    button.set_count(value)
        if type_counts:
            for key, value in type_counts.items():
                button = self._type_buttons.get(key)
                if button is not None:
                    button.set_count(value)

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        for button in (
            list(self._buttons.values())
            + list(self._recipe_buttons.values())
            + list(self._type_buttons.values())
        ):
            button.set_theme(theme)
        self.style().unpolish(self)
        self.style().polish(self)


def nav_size_hint(
    catalog: Catalog, recipe_book: RecipeBook | None = None
) -> QSize:
    material_height = 52 + len(catalog.categories) * 34
    recipe_height = 52 + 8 * 34 + 10 * 30 + 40
    if recipe_book is not None:
        recipe_height = (
            52
            + max(1, len(recipe_book.categories)) * 34
            + max(1, len(recipe_book.types)) * 30
            + 40
        )
    return QSize(224, max(material_height, recipe_height) + 56)
