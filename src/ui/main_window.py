"""Main window: category navigation, filters, animated card grid and details."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app_paths import (
    APP_NAME,
    APP_VERSION,
    app_icon_path,
    data_path,
    resource_summary,
)
from data_loader import (
    COLOR_FILTERS,
    QUALITY_FILTERS,
    Catalog,
    Material,
    Variant,
)
from inventory import Inventory
from recipe_loader import (
    ALL as RECIPE_ALL,
    DISH_QUALITY_FILTERS,
    DISH_TYPE_FILTERS,
    UTENSIL_FILTERS,
    Recipe,
    RecipeBook,
)
from theme import DARK, LIGHT, Theme, build_stylesheet, get_theme
from ui.category_nav import ENTRY_MATERIALS, ENTRY_RECIPES, CategoryNav
from ui.detail_bar import DetailBar
from ui.dish_card import DishCard
from ui.flow_layout import AnimatedFlowLayout
from ui.filter_combo import FilterComboBox
from ui.icon_loader import IconLoader
from ui.material_card import MaterialCard
from ui.tooltip_popup import TooltipPopup


class MainWindow(QMainWindow):
    def __init__(
        self,
        catalog: Catalog,
        recipe_book: RecipeBook | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.recipe_book = recipe_book if recipe_book is not None else RecipeBook.load()
        self.inventory = Inventory()
        self._settings = QSettings("StarboundCodex", "MumuPantry")
        self._theme: Theme = get_theme(
            "dark" if self._settings.value("theme", "light") == "dark" else "light"
        )
        self._entry = ENTRY_MATERIALS
        self._cards: dict[str, MaterialCard] = {}
        self._dish_cards: dict[str, DishCard] = {}
        self._current_results: list[Material] = []
        self._current_recipes: list[Recipe] = []
        self._current_category = "全部"
        self._layout_pending = False
        self._relayout_animate = True
        self._detail_variant: tuple[Material, Variant] | None = None
        self._dish_built = False

        self.loader = IconLoader(self)
        self.tooltip = TooltipPopup(self)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(170)
        self._search_timer.timeout.connect(self._apply_filters)

        self.setWindowTitle(f"{APP_NAME} · {APP_VERSION}")
        self.setWindowIcon(QIcon(str(app_icon_path())))
        self.setMinimumSize(1080, 720)
        self.resize(1360, 900)

        self._build_ui()
        self._apply_theme()
        self._populate_cards()
        self._apply_filters()
        self._restore_geometry()

        QTimer.singleShot(0, self._finish_initial_layout)
        QTimer.singleShot(50, self._load_initial_icons)

    # ------------------------------------------------------------------ build
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(26, 18, 26, 12)
        outer.setSpacing(12)

        outer.addWidget(self._build_header())

        self.search_panel = QFrame()
        self.search_panel.setObjectName("SearchPanel")
        search_layout = QVBoxLayout(self.search_panel)
        search_layout.setContentsMargins(14, 12, 14, 10)
        search_layout.setSpacing(9)
        search_layout.addLayout(self._build_search_row())
        info_row = QHBoxLayout()
        info_row.setSpacing(10)
        self.result_label = QLabel("")
        self.result_label.setObjectName("ResultCount")
        self.hint_label = QLabel(
            "支持简繁搜索 · 品质 / 颜色筛选 · 鼠标悬停查看属性"
        )
        self.hint_label.setObjectName("ResultCount")
        self.hint_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        info_row.addWidget(self.result_label, 0)
        info_row.addStretch(1)
        info_row.addWidget(self.hint_label, 0)
        search_layout.addLayout(info_row)
        outer.addWidget(self.search_panel)

        body = QHBoxLayout()
        body.setSpacing(16)
        self.nav = CategoryNav(self.catalog, self._theme, recipe_book=self.recipe_book)
        self.nav.category_changed.connect(self._on_category_changed)
        self.nav.entry_changed.connect(self._on_entry_changed)
        self.nav.recipe_category_changed.connect(self._on_recipe_filter_changed)
        self.nav.recipe_type_changed.connect(self._on_recipe_filter_changed)
        body.addWidget(self.nav, 0)

        right = QVBoxLayout()
        right.setSpacing(10)
        self.detail_bar = DetailBar(
            self.loader, self._theme, self, inventory=self.inventory
        )
        self.detail_bar.closed.connect(self._on_detail_closed)
        self.detail_bar.quantity_changed.connect(self._on_quantity_changed)
        right.addWidget(self.detail_bar)

        self.stack = QStackedWidget()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.content = QWidget()
        self.content.setObjectName("FlowContent")
        self.flow = AnimatedFlowLayout(
            self.content,
            margin=4,
            horizontal_spacing=16,
            vertical_spacing=16,
            duration=245,
        )
        self.flow.set_animation_enabled(False)
        self.scroll.setWidget(self.content)
        self.scroll.viewport().installEventFilter(self)
        self.scroll.verticalScrollBar().valueChanged.connect(self._hide_tooltip)
        self.stack.addWidget(self.scroll)

        self.empty_page = self._build_empty_page()
        self.stack.addWidget(self.empty_page)

        self.dish_scroll = QScrollArea()
        self.dish_scroll.setWidgetResizable(True)
        self.dish_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.dish_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.dish_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.dish_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.dish_content = QWidget()
        self.dish_content.setObjectName("FlowContent")
        self.dish_flow = AnimatedFlowLayout(
            self.dish_content,
            margin=4,
            horizontal_spacing=16,
            vertical_spacing=16,
            duration=245,
        )
        self.dish_flow.set_animation_enabled(False)
        self.dish_scroll.setWidget(self.dish_content)
        self.dish_scroll.viewport().installEventFilter(self)
        self.dish_scroll.verticalScrollBar().valueChanged.connect(self._hide_tooltip)
        self.stack.addWidget(self.dish_scroll)

        self.dish_empty_page = self._build_empty_page(
            title="找不到符合的料理",
            body="试试菜名或原料关键词，或放宽分类、类型、品质与厨具筛选。",
        )
        self.stack.addWidget(self.dish_empty_page)
        right.addWidget(self.stack, 1)
        body.addLayout(right, 1)
        outer.addLayout(body, 1)

        footer = QFrame()
        footer.setObjectName("FooterBar")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(2, 7, 2, 0)
        footer_layout.setSpacing(10)
        self.status_label = QLabel(
            "准备就绪 · 点击卡片展开变种，悬停查看属性"
        )
        self.status_label.setObjectName("StatusText")
        source_label = QLabel(
            f"数据：木木攻略 · 本地离线 · {APP_VERSION}"
        )
        source_label.setObjectName("StatusText")
        source_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        footer_layout.addWidget(self.status_label, 1)
        footer_layout.addWidget(source_label, 0)
        outer.addWidget(footer)

        self._find_shortcut = QShortcut(QKeySequence.StandardKey.Find, self)
        self._find_shortcut.activated.connect(self._focus_search)

    def _build_header(self) -> QWidget:
        header = QWidget()
        layout = QHBoxLayout(header)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.setSpacing(14)

        logo = QLabel()
        logo.setFixedSize(58, 58)
        icon = QIcon(str(app_icon_path()))
        logo.setPixmap(icon.pixmap(QSize(58, 58)))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(0)
        eyebrow = QLabel("PETIT PLANET · INGREDIENT CODEX")
        eyebrow.setObjectName("Eyebrow")
        title = QLabel("星布谷地 · 食材图鉴")
        title.setObjectName("AppTitle")
        subtitle = QLabel(
            f"{self.catalog.stats.get('materials', 0)} 张基础材料卡 · "
            f"{self.catalog.stats.get('variants', 0)} 个子变种 · "
            f"{len(self.recipe_book.recipes)} 道料理 · "
            f"{sum(1 for c in self.catalog.categories if c.id not in ('全部', '其他'))} 个种类"
        )
        subtitle.setObjectName("AppSubtitle")
        text_box.addWidget(eyebrow)
        text_box.addWidget(title)
        text_box.addWidget(subtitle)
        layout.addLayout(text_box, 0)
        layout.addStretch(1)

        chip_materials = QLabel(f"{self.catalog.stats.get('materials', 0)} 材料")
        chip_materials.setObjectName("Chip")
        chip_variants = QLabel(f"{self.catalog.stats.get('variants', 0)} 变种")
        chip_variants.setObjectName("Chip")
        chip_recipes = QLabel(f"{len(self.recipe_book.recipes)} 料理")
        chip_recipes.setObjectName("Chip")
        layout.addWidget(chip_materials)
        layout.addWidget(chip_variants)
        layout.addWidget(chip_recipes)

        self.theme_button = QPushButton()
        self.theme_button.setObjectName("ThemeButton")
        self.theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_button.clicked.connect(self._toggle_theme)
        layout.addWidget(self.theme_button)

        about_button = QPushButton("?")
        about_button.setObjectName("GhostButton")
        about_button.setFixedWidth(38)
        about_button.setCursor(Qt.CursorShape.PointingHandCursor)
        about_button.setToolTip("关于此图鉴")
        about_button.clicked.connect(self._show_about)
        layout.addWidget(about_button)
        return header

    def _build_search_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(9)
        self.search = QLineEdit()
        self.search.setObjectName("SearchInput")
        self.search.setPlaceholderText("搜索食材、变种、菜谱槽位…（支持简繁）")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumHeight(40)
        self.search.textChanged.connect(lambda _text: self._search_timer.start())
        self.search.returnPressed.connect(self._apply_filters)
        row.addWidget(self.search, 1)

        self.quality_combo = self._make_combo(QUALITY_FILTERS)
        self.color_combo = self._make_combo(COLOR_FILTERS)
        self.dish_quality_combo = self._make_combo(DISH_QUALITY_FILTERS)
        self.utensil_combo = self._make_combo(UTENSIL_FILTERS)
        self.dish_quality_combo.setVisible(False)
        self.utensil_combo.setVisible(False)
        row.addWidget(self.quality_combo)
        row.addWidget(self.color_combo)
        row.addWidget(self.dish_quality_combo)
        row.addWidget(self.utensil_combo)

        self.reset_button = QPushButton("重置筛选")
        self.reset_button.setObjectName("GhostButton")
        self.reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_button.clicked.connect(self._reset_filters)
        row.addWidget(self.reset_button)
        return row

    def _make_combo(self, values) -> QComboBox:
        combo = FilterComboBox()
        combo.setMinimumHeight(38)
        for option in values:
            first, second = option[0], option[1]
            if first.isascii():
                key, label = first, second
            else:
                label, key = first, second
            combo.addItem(label, key)
        combo.currentIndexChanged.connect(lambda _index: self._apply_filters())
        return combo

    def _build_empty_page(
        self,
        *,
        title: str = "找不到符合的材料",
        body: str = "试试简体或繁体关键词，或放宽品质与颜色筛选。",
    ) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addStretch(1)
        glyph = QLabel("⌕")
        glyph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glyph.setStyleSheet("font-size: 52px; color: #9AA38F;")
        title_label = QLabel(title)
        title_label.setObjectName("EmptyTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body_label = QLabel(body)
        body_label.setObjectName("EmptyBody")
        body_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body_label.setWordWrap(True)
        reset = QPushButton("清除所有筛选")
        reset.setObjectName("GhostButton")
        reset.setCursor(Qt.CursorShape.PointingHandCursor)
        reset.clicked.connect(self._reset_all)
        layout.addWidget(glyph)
        layout.addSpacing(4)
        layout.addWidget(title_label)
        layout.addWidget(body_label)
        layout.addSpacing(10)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(reset)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------------ cards
    def _populate_cards(self) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for material in self.catalog.materials:
                card = MaterialCard(
                    material,
                    self.loader,
                    self.tooltip,
                    self._theme,
                    inventory=self.inventory,
                )
                card.layout_requested.connect(self._on_card_layout_requested)
                card.variant_selected.connect(self._on_variant_selected)
                self.flow.addWidget(card)
                card.show()
                self._cards[material.id] = card
        finally:
            QApplication.restoreOverrideCursor()

    def _populate_dish_cards(self) -> None:
        if self._dish_built:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for recipe in self.recipe_book.recipes:
                card = DishCard(
                    recipe, self.loader, self.tooltip, self._theme,
                    catalog=self.catalog, inventory=self.inventory,
                )
                card.layout_requested.connect(self._schedule_relayout)
                self.dish_flow.addWidget(card)
                card.show()
                self._dish_cards[recipe.id] = card
            self._dish_built = True
        finally:
            QApplication.restoreOverrideCursor()

    def _load_initial_icons(self) -> None:
        # Icons are queued by the cards already; this tick only lets the first
        # paint happen before the loader starts saturating the worker pool.
        self.flow.set_animation_enabled(True)

    def _finish_initial_layout(self) -> None:
        width = self.scroll.viewport().width()
        if width > 0:
            self.flow.relayout(animate=False)
            self.content.setMinimumHeight(self.flow.heightForWidth(width))
        self.flow.set_animation_enabled(True)
        self._apply_filters()

    # ------------------------------------------------------------------ entries
    @property
    def entry(self) -> str:
        return self._entry

    def _on_entry_changed(self, entry: str) -> None:
        if entry == self._entry:
            return
        self._commit_detail()
        self._entry = entry
        self.nav.set_entry(entry, emit=False)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self._search_timer.stop()
        material_entry = entry == ENTRY_MATERIALS
        self.quality_combo.setVisible(material_entry)
        self.color_combo.setVisible(material_entry)
        self.dish_quality_combo.setVisible(not material_entry)
        self.utensil_combo.setVisible(not material_entry)
        self.detail_bar.setVisible(False)
        self._detail_variant = None
        self.tooltip.hide()
        if material_entry:
            self.search.setPlaceholderText(
                "搜索食材、变种、菜谱槽位…（支持简繁）"
            )
            self.hint_label.setText(
                "支持简繁搜索 · 品质 / 颜色筛选 · 鼠标悬停查看属性"
            )
            self.scroll.verticalScrollBar().setValue(0)
        else:
            self._populate_dish_cards()
            self.search.setPlaceholderText(
                "搜索菜名、原料、类型或厨具…（支持简繁）"
            )
            self.hint_label.setText(
                "分类与类型可自由组合 · 悬停查看配方 · 点击展开完整做法"
            )
            self.dish_scroll.verticalScrollBar().setValue(0)
        self._apply_filters()

    def _on_recipe_filter_changed(self, _value: str) -> None:
        if self._entry == ENTRY_RECIPES:
            self._apply_filters()

    # ------------------------------------------------------------------ filters
    def _on_category_changed(self, category_id: str) -> None:
        self._current_category = category_id
        if self._entry == ENTRY_MATERIALS:
            self._apply_filters()

    def _focus_search(self) -> None:
        self.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.search.selectAll()

    def _apply_filters(self) -> None:
        self._search_timer.stop()
        if self._entry == ENTRY_RECIPES:
            self._apply_recipe_filters()
            return
        self._apply_material_filters()

    def _apply_material_filters(self) -> None:
        quality = self.quality_combo.currentData()
        color = self.color_combo.currentData()
        results = self.catalog.filter_materials(
            category_id=self._current_category,
            query=self.search.text(),
            quality=quality,
            color=color,
        )
        result_ids = {material.id for material in results}
        self._current_results = results
        for material_id, card in self._cards.items():
            visible = material_id in result_ids
            if not visible and card.expanded:
                card.set_expanded(False)
            if visible and card.isHidden():
                card.show()
            elif not visible and not card.isHidden():
                card.hide()
        variant_count = self.catalog.matching_variant_count(
            results, quality=quality, color=color
        )
        if results:
            self.result_label.setText(
                f"显示 {len(results)} 张材料卡 · {variant_count} 个变种"
            )
            self.stack.setCurrentWidget(self.scroll)
        else:
            self.result_label.setText("没有符合条件的材料")
            self.stack.setCurrentWidget(self.empty_page)
        self.tooltip.hide()
        if self.detail_bar.isVisible():
            self.detail_bar.commit()
            self.detail_bar.hide()
        self.scroll.verticalScrollBar().setValue(0)
        filter_active = bool(
            self.search.text()
            or quality
            or color
            or self._current_category != "全部"
        )
        if not results:
            self.status_label.setText("没有符合条件的材料")
        elif filter_active:
            self.status_label.setText(f"已套用筛选 · {len(results)} 张卡片")
        else:
            self.status_label.setText(
                "准备就绪 · 点击卡片展开变种，悬停查看属性"
            )
        self._schedule_relayout(animate=True)

    def _apply_recipe_filters(self) -> None:
        category = self.nav.active_recipe_category
        dish_type = self.nav.active_recipe_type
        quality = self.dish_quality_combo.currentData()
        utensil = self.utensil_combo.currentData()
        query = self.search.text()
        results = self.recipe_book.filter_recipes(
            category=category,
            dish_type=dish_type,
            query=query,
            quality=quality,
            utensil=utensil,
        )
        result_ids = {recipe.id for recipe in results}
        self._current_recipes = results
        for card in self._dish_cards.values():
            if card.expanded:
                card.update_inventory()
        for recipe_id, card in self._dish_cards.items():
            visible = recipe_id in result_ids
            if not visible and card.expanded:
                card.set_expanded(False)
            if visible and card.isHidden():
                card.show()
            elif not visible and not card.isHidden():
                card.hide()
        self.nav.update_counts(
            category_counts=self.recipe_book.category_counts(
                dish_type=dish_type,
                query=query,
                quality=quality,
                utensil=utensil,
            ),
            type_counts=self.recipe_book.type_counts(
                category=category,
                query=query,
                quality=quality,
                utensil=utensil,
            ),
        )
        slot_count = sum(recipe.slot_count for recipe in results)
        if results:
            self.result_label.setText(
                f"显示 {len(results)} 道料理 · {slot_count} 格原料"
            )
            self.stack.setCurrentWidget(self.dish_scroll)
        else:
            self.result_label.setText("没有符合条件的料理")
            self.stack.setCurrentWidget(self.dish_empty_page)
        self.tooltip.hide()
        if self.detail_bar.isVisible():
            self.detail_bar.commit()
            self.detail_bar.hide()
        self.dish_scroll.verticalScrollBar().setValue(0)
        filter_active = bool(
            query
            or quality
            or utensil
            or category != RECIPE_ALL
            or dish_type != RECIPE_ALL
        )
        if not results:
            self.status_label.setText("没有符合条件的料理")
        elif filter_active:
            self.status_label.setText(f"已套用筛选 · {len(results)} 道料理")
        else:
            self.status_label.setText(
                "准备就绪 · 悬停查看配方，点击料理卡展开完整做法"
            )
        self._schedule_relayout(animate=True)

    def _reset_filters(self) -> None:
        combos = (self.quality_combo, self.color_combo,
                  self.dish_quality_combo, self.utensil_combo)
        for widget in (self.search, *combos):
            widget.blockSignals(True)
        self.search.clear()
        for combo in combos:
            combo.setCurrentIndex(0)
        for widget in (self.search, *combos):
            widget.blockSignals(False)
        self._apply_filters()

    def _reset_all(self) -> None:
        if self._entry == ENTRY_RECIPES:
            self.nav.set_recipe_category(RECIPE_ALL)
            self.nav.set_recipe_type(RECIPE_ALL)
            self._reset_filters()
            return
        self.nav.set_active("全部")
        self._current_category = "全部"
        self._reset_filters()

    # ------------------------------------------------------------------ layout
    def _on_card_layout_requested(self, card: MaterialCard) -> None:
        self._schedule_relayout(animate=True)

    def _schedule_relayout(self, animate: bool) -> None:
        self._relayout_animate = self._relayout_animate and animate
        if not animate:
            self._relayout_animate = False
        if self._layout_pending:
            return
        self._layout_pending = True
        QTimer.singleShot(0, self._do_relayout)

    def _do_relayout(self) -> None:
        self._layout_pending = False
        animate = self._relayout_animate
        self._relayout_animate = True
        if self._entry == ENTRY_RECIPES:
            width = self.dish_scroll.viewport().width()
            if width <= 0:
                return
            self.dish_flow.set_animation_enabled(animate)
            self.dish_flow.relayout(animate=animate)
            height = self.dish_flow.heightForWidth(width)
            if self.dish_content.minimumHeight() != height:
                self.dish_content.setMinimumHeight(height)
            self.dish_content.updateGeometry()
            return
        width = self.scroll.viewport().width()
        if width <= 0:
            return
        self.flow.set_animation_enabled(animate)
        self.flow.relayout(animate=animate)
        height = self.flow.heightForWidth(width)
        if self.content.minimumHeight() != height:
            self.content.setMinimumHeight(height)
        self.content.updateGeometry()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        viewports = [self.scroll.viewport()]
        dish_scroll = getattr(self, "dish_scroll", None)
        if dish_scroll is not None:
            viewports.append(dish_scroll.viewport())
        if watched in viewports and event.type() == QEvent.Type.Resize:
            self._schedule_relayout(animate=False)
        return super().eventFilter(watched, event)

    # ------------------------------------------------------------------ events
    def _commit_detail(self) -> None:
        self.detail_bar.commit()
        self.detail_bar.hide()
        self._detail_variant = None

    def _on_variant_selected(self, material: Material, variant: Variant) -> None:
        self._detail_variant = (material, variant)
        self.detail_bar.show_variant(material, variant)
        self.status_label.setText(
            f"已选中 {variant.name} · {material.name} · {variant.quality_label}"
        )
        self._schedule_relayout(animate=False)

    def _on_quantity_changed(
        self, material_id: str, variant_id: str, count: int
    ) -> None:
        card = self._cards.get(material_id)
        if card is not None:
            card.update_inventory()
        material = self.catalog.by_id.get(material_id)
        if material is not None:
            total = self.inventory.material_total(material_id)
            self.status_label.setText(
                f"{material.name} 持有 {total} 个 · 已自动保存"
            )

    def _on_detail_closed(self) -> None:
        self._detail_variant = None
        self.status_label.setText("准备就绪 · 点击卡片展开变种，悬停查看属性")

    def _hide_tooltip(self) -> None:
        self.tooltip.hide()

    def _toggle_theme(self) -> None:
        self._theme = DARK if not self._theme.is_dark else LIGHT
        self._apply_theme()
        self._settings.setValue("theme", self._theme.name)

    def _apply_theme(self) -> None:
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(self._theme))
        self.tooltip.apply_theme(self._theme)
        self.nav.set_theme(self._theme)
        self.detail_bar.apply_theme(self._theme)
        for card in self._cards.values():
            card.set_theme(self._theme)
        for dish_card in self._dish_cards.values():
            dish_card.set_theme(self._theme)
        self.theme_button.setText(
            "☀ 浅色模式" if self._theme.is_dark else "☾ 深色模式"
        )
        self._settings.setValue("theme", self._theme.name)

    def _show_about(self) -> None:
        summary = resource_summary()
        QMessageBox.about(
            self,
            "关于星布谷地食材图鉴",
            "<h3>星布谷地 · 食材图鉴</h3>"
            f"<p>版本 {APP_VERSION} · PySide6 桌面版</p>"
            f"<p>{self.catalog.stats.get('materials', 0)} 张基础材料卡，"
            f"{self.catalog.stats.get('variants', 0)} 个子变种，"
            f"{len(self.recipe_book.recipes)} 道料理配方，"
            "数据来源为本地保存的《料理食材分类｜木木｜星布谷地攻略》"
            "与《星布谷地菜谱整理》。</p>"
            f"<p><small>数据文件：{data_path()}<br>"
            f"资源根目录：{summary['bundle_root']}</small></p>",
        )

    def _restore_geometry(self) -> None:
        geometry = self._settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._commit_detail()
        self.inventory.save()
        self._settings.setValue("geometry", self.saveGeometry())
        self._settings.setValue("theme", self._theme.name)
        self.tooltip.hide()
        self.loader.shutdown()
        super().closeEvent(event)
