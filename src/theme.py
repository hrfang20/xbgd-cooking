"""Light/dark farm-kitchen themes and the application stylesheet."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ThemeName = Literal["light", "dark"]


@dataclass(frozen=True)
class Theme:
    name: ThemeName
    bg: str
    bg_alt: str
    panel: str
    panel_alt: str
    card: str
    card_hover: str
    text: str
    text_soft: str
    muted: str
    faint: str
    border: str
    border_strong: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_text: str
    nav_selected: str
    nav_hover: str
    shadow: str
    quality_normal: str
    quality_purple: str
    quality_gold: str
    dish_normal: str
    dish_rare: str
    dish_legendary: str
    color_red: str
    color_yellow: str
    color_green: str
    color_blue: str
    danger: str

    @property
    def is_dark(self) -> bool:
        return self.name == "dark"

    def quality_color(self, key: str) -> str:
        return {
            "normal": self.quality_normal,
            "purple": self.quality_purple,
            "gold": self.quality_gold,
        }.get(key, self.faint)

    def ingredient_color(self, key: str) -> str:
        return {
            "红色": self.color_red,
            "黄色": self.color_yellow,
            "绿色": self.color_green,
            "蓝色": self.color_blue,
        }.get(key, self.faint)

    def dish_quality_color(self, key: str) -> str:
        """Dish quality uses the game's 普通 / 稀有 / 珍贵 scale."""
        return {
            "normal": self.dish_normal,
            "rare": self.dish_rare,
            "legendary": self.dish_legendary,
        }.get(key, self.dish_normal)


LIGHT = Theme(
    name="light",
    bg="#F4EFE4",
    bg_alt="#EDE5D5",
    panel="#FBF8F0",
    panel_alt="#F3ECDD",
    card="#FFFDF7",
    card_hover="#FFFBF1",
    text="#2E382E",
    text_soft="#4C574B",
    muted="#7B806F",
    faint="#A8AA98",
    border="#E2D8C5",
    border_strong="#CFC1A7",
    accent="#6F9464",
    accent_hover="#5D8252",
    accent_soft="#E5EEDD",
    accent_text="#3F6239",
    nav_selected="#E9F0E1",
    nav_hover="#F1EADB",
    shadow="#2B3222",
    quality_normal="#76816F",
    quality_purple="#8B6DB2",
    quality_gold="#C29534",
    dish_normal="#8A8478",
    dish_rare="#5B87AC",
    dish_legendary="#B07A32",
    color_red="#D56F63",
    color_yellow="#D3A73F",
    color_green="#77A166",
    color_blue="#6D91B7",
    danger="#B85F55",
)

DARK = Theme(
    name="dark",
    bg="#171C18",
    bg_alt="#121613",
    panel="#1F2620",
    panel_alt="#252E27",
    card="#232C25",
    card_hover="#29342B",
    text="#F1EEE3",
    text_soft="#D8D7CB",
    muted="#A8B0A1",
    faint="#778172",
    border="#354138",
    border_strong="#4C5D4F",
    accent="#90B57E",
    accent_hover="#A5C893",
    accent_soft="#2C3A2D",
    accent_text="#CAE6B9",
    nav_selected="#2B3A2D",
    nav_hover="#252E27",
    shadow="#000000",
    quality_normal="#A7B0A1",
    quality_purple="#B79AD8",
    quality_gold="#E0B85B",
    dish_normal="#B3AB99",
    dish_rare="#8FB6D8",
    dish_legendary="#E3B25C",
    color_red="#E48A7E",
    color_yellow="#E1BC61",
    color_green="#97BD83",
    color_blue="#8DAFCE",
    danger="#D77C70",
)


def get_theme(name: ThemeName) -> Theme:
    return DARK if name == "dark" else LIGHT


def build_stylesheet(t: Theme) -> str:
    """Global QSS.  Custom-painted cards consume the same tokens directly."""

    return f"""
    * {{
        outline: none;
    }}
    QMainWindow, QWidget#Root {{
        background: qlineargradient(x1:0, y1:0, x2:0.9, y2:1,
            stop:0 {t.bg}, stop:1 {t.bg_alt});
        color: {t.text};
    }}
    QWidget {{
        color: {t.text};
        font-family: "Microsoft YaHei UI", "Segoe UI", "Noto Sans CJK SC";
        font-size: 13px;
    }}
    QFrame#HeaderPanel {{
        background: transparent;
    }}
    QLabel#AppTitle {{
        color: {t.text};
        font-size: 23px;
        font-weight: 700;
        letter-spacing: 0.4px;
    }}
    QLabel#AppSubtitle {{
        color: {t.muted};
        font-size: 12px;
    }}
    QLabel#Eyebrow {{
        color: {t.accent_text};
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1.4px;
    }}
    QLabel#SectionTitle {{
        color: {t.text};
        font-size: 17px;
        font-weight: 700;
    }}
    QLabel#Muted {{
        color: {t.muted};
    }}
    QLabel#ResultCount {{
        color: {t.muted};
        font-size: 12px;
    }}
    QFrame#SearchPanel, QFrame#NavPanel {{
        background: {t.panel};
        border: 1px solid {t.border};
        border-radius: 18px;
    }}
    QLineEdit#SearchInput {{
        background: {t.card};
        border: 1px solid {t.border};
        border-radius: 13px;
        padding: 10px 14px;
        color: {t.text};
        selection-background-color: {t.accent_soft};
        selection-color: {t.text};
        font-size: 14px;
    }}
    QLineEdit#SearchInput:hover {{
        border-color: {t.border_strong};
    }}
    QLineEdit#SearchInput:focus {{
        border: 1px solid {t.accent};
        background: {t.card_hover};
    }}
    QComboBox {{
        background: {t.card};
        border: 1px solid {t.border};
        border-radius: 11px;
        padding: 8px 30px 8px 12px;
        min-width: 104px;
        color: {t.text_soft};
    }}
    QComboBox:hover {{
        border-color: {t.border_strong};
        color: {t.text};
    }}
    QComboBox:focus {{
        border-color: {t.accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox::down-arrow {{
        image: none;
        width: 0px;
        height: 0px;
    }}
    QComboBox QAbstractItemView {{
        background: {t.panel};
        color: {t.text};
        border: 1px solid {t.border};
        border-radius: 10px;
        padding: 5px;
        selection-background-color: {t.accent_soft};
        selection-color: {t.text};
        outline: 0;
    }}
    QPushButton#GhostButton, QPushButton#ThemeButton {{
        background: {t.panel};
        border: 1px solid {t.border};
        border-radius: 12px;
        padding: 9px 13px;
        color: {t.text_soft};
        font-weight: 600;
    }}
    QPushButton#GhostButton:hover, QPushButton#ThemeButton:hover {{
        border-color: {t.accent};
        color: {t.accent_text};
        background: {t.accent_soft};
    }}
    QPushButton#GhostButton:pressed, QPushButton#ThemeButton:pressed {{
        background: {t.panel_alt};
    }}
    QLineEdit#SearchInput {{
        min-height: 22px;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px 0 2px 0;
    }}
    QScrollBar::handle:vertical {{
        background: {t.border_strong};
        min-height: 42px;
        border-radius: 4px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {t.accent};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}
    QScrollBar:horizontal {{
        height: 0px;
    }}
    QToolTip {{
        background: {t.panel};
        color: {t.text};
        border: 1px solid {t.border_strong};
        padding: 5px;
    }}
    QLabel#EmptyTitle {{
        color: {t.text};
        font-size: 19px;
        font-weight: 700;
    }}
    QLabel#EmptyBody {{
        color: {t.muted};
        font-size: 13px;
    }}
    QFrame#FooterBar {{
        background: transparent;
        border-top: 1px solid {t.border};
    }}
    QLabel#StatusText {{
        color: {t.muted};
        font-size: 11px;
    }}
    QLabel#Chip {{
        background: {t.accent_soft};
        color: {t.accent_text};
        border-radius: 8px;
        padding: 3px 8px;
        font-size: 11px;
        font-weight: 600;
    }}
    QFrame#EntrySwitch {{
        background: {t.panel_alt};
        border: 1px solid {t.border};
        border-radius: 15px;
    }}
    QPushButton#EntryTab {{
        background: transparent;
        border: none;
        border-radius: 11px;
        padding: 7px 19px;
        color: {t.muted};
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#EntryTab:hover {{
        color: {t.text};
        background: {t.nav_hover};
    }}
    QPushButton#EntryTab:checked {{
        background: {t.accent_soft};
        color: {t.accent_text};
    }}
    QLabel#NavSection {{
        color: {t.faint};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.3px;
    }}
    QSpinBox#QuantityInput {{
        background: {t.card};
        border: 1px solid {t.border};
        border-radius: 10px;
        padding: 4px 6px;
        color: {t.text};
        font-size: 14px;
        font-weight: 700;
        min-width: 74px;
        min-height: 24px;
    }}
    QSpinBox#QuantityInput:hover {{
        border-color: {t.border_strong};
    }}
    QSpinBox#QuantityInput:focus {{
        border-color: {t.accent};
        background: {t.card_hover};
    }}
    QPushButton#QuantityStep {{
        background: {t.panel_alt}; color: {t.text_soft};
        border: 1px solid {t.border}; border-radius: 10px;
        font-size: 17px; font-weight: 700;
    }}
    QPushButton#QuantityStep:hover {{
        background: {t.accent_soft}; border-color: {t.accent};
    }}
    QPushButton#QuantityStep:disabled {{
        color: {t.faint};
    }}
    QLabel#QuantityHint {{
        color: {t.faint};
        font-size: 10px;
    }}
    """
