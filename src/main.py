"""Application entry point for the Starbound Codex desktop app."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import traceback

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from app_paths import APP_NAME, APP_VERSION, resource_summary
from data_loader import Catalog
from inventory import Inventory
from recipe_loader import RecipeBook
from ui.category_nav import ENTRY_MATERIALS, ENTRY_RECIPES
from ui.main_window import MainWindow


def _write_startup_log(message: str) -> None:
    """Write a small diagnostic log outside the bundle.

    One-file builds have no useful console, so this log is the first place to
    look if a customer machine fails before the window appears.
    """

    override = os.environ.get("STARBOUND_CODEX_LOG")
    if override:
        candidates = [Path(override)]
    else:
        candidates = []
        for base in (
            os.environ.get("LOCALAPPDATA"),
            os.environ.get("TEMP"),
            os.environ.get("TMP"),
            str(Path.home()),
        ):
            if base:
                candidate = Path(base) / "StarboundCodex" / "startup.log"
                if candidate not in candidates:
                    candidates.append(candidate)
    for path in candidates:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(message.rstrip() + "\n")
            return
        except OSError:
            continue


def _install_exception_hook() -> None:
    def handle(exc_type, exc_value, exc_tb):
        text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        _write_startup_log("UNHANDLED\n" + text)
        if QApplication.instance() is not None:
            QMessageBox.critical(
                None,
                f"{APP_NAME} · 未处理错误",
                "程序遇到未预期的错误。\n\n" + text[-1800:],
            )
        else:
            sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = handle


def main() -> int:
    _install_exception_hook()
    self_test = "--self-test" in sys.argv
    screenshot_path: str | None = None
    for index, argument in enumerate(sys.argv):
        if argument == "--screenshot" and index + 1 < len(sys.argv):
            screenshot_path = sys.argv[index + 1]
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    QApplication.setApplicationName(APP_NAME)
    QApplication.setApplicationVersion(APP_VERSION)
    QApplication.setOrganizationName("StarboundCodex")
    QApplication.setDesktopFileName("starbound-codex")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    font = QFont("Microsoft YaHei UI", 10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)
    _write_startup_log(
        f"START {APP_VERSION} {resource_summary()} frozen="
        f"{getattr(sys, 'frozen', False)}"
    )
    try:
        catalog = Catalog.load()
        errors = catalog.validate()
        for error in errors:
            _write_startup_log(f"DATA WARNING: {error}")
        recipe_book = RecipeBook.load()
        recipe_errors = recipe_book.validate()
        for error in recipe_errors:
            _write_startup_log(f"RECIPE WARNING: {error}")
        window = MainWindow(catalog, recipe_book)
        window.show()
        if self_test:
            def finish_self_test() -> None:
                try:
                    assert len(window._cards) == catalog.stats["materials"]
                    window.search.setText("菠萝")
                    window._apply_filters()
                    names = {material.name for material in window._current_results}
                    assert names == {"菠萝", "海菠萝"}, names
                    window._reset_all()
                    if "--self-test-recipes" in sys.argv:
                        window.nav.entry_buttons["recipes"].click()
                        assert window.entry == "recipes"
                        assert window.stack.currentWidget() is window.dish_scroll
                        assert len(window._dish_cards) == len(window.recipe_book.recipes)
                        assert window.nav._recipe_buttons[window.recipe_book.categories[0].key].count > 0
                        _write_startup_log(
                            f"SELFTEST recipes={len(window._dish_cards)} "
                            f"visible={len(window._current_recipes)}"
                        )
                    card = window._cards["crop:p458"]
                    card.set_expanded(True)
                    assert card.expanded and len(card._variant_tiles) == 9
                    card.set_expanded(False)
                    assert not card.expanded

                    # Recipe module: dual entry, cross filters, expansion.
                    window.nav.set_entry(ENTRY_RECIPES, emit=True)
                    assert window.entry == ENTRY_RECIPES
                    assert len(window._dish_cards) == len(recipe_book.recipes)
                    assert window.stack.currentWidget() is window.dish_scroll
                    window.nav.set_recipe_category("simple")
                    window.nav.set_recipe_type("dessert")
                    cross = len(window._current_recipes)
                    assert cross == 2, cross
                    window.nav.set_recipe_category("all")
                    window.nav.set_recipe_type("all")
                    assert len(window._current_recipes) == len(
                        recipe_book.recipes
                    )
                    dish = next(iter(window._dish_cards.values()))
                    dish.set_expanded(True)
                    assert dish.expanded and dish.width() == 640
                    dish.set_expanded(False)
                    assert not dish.expanded
                    window.nav.set_entry(ENTRY_MATERIALS, emit=True)
                    assert window.entry == ENTRY_MATERIALS
                    assert window.stack.currentWidget() is window.scroll

                    # Inventory persistence must round-trip through disk.
                    if getattr(sys, "frozen", False):
                        folder = Path(tempfile.gettempdir()) / "StarboundCodex"
                    else:
                        folder = Path(__file__).resolve().parents[1] / "build"
                    folder.mkdir(parents=True, exist_ok=True)
                    probe_path = folder / "selftest-inventory.json"
                    probe_path.unlink(missing_ok=True)
                    probe = Inventory(probe_path)
                    probe.set_count("crop:p458", "crop:p458", 5)
                    assert probe.exists(), probe.last_error
                    assert Inventory(probe_path).count(
                        "crop:p458", "crop:p458"
                    ) == 5
                    _write_startup_log(
                        "SELFTEST ok materials="
                        f"{len(window._cards)} search={sorted(names)} "
                        f"expanded=9 recipes={len(recipe_book.recipes)} "
                        f"dish_cards={len(window._dish_cards)} cross={cross} "
                        "inventory=roundtrip"
                    )
                    if "--self-test-recipes" in sys.argv:
                        window.nav.entry_buttons["recipes"].click()
                        assert window.stack.currentWidget() is window.dish_scroll

                    def capture() -> None:
                        if screenshot_path:
                            image = window.grab()
                            ok = image.save(screenshot_path)
                            _write_startup_log(
                                f"SELFTEST screenshot={screenshot_path} saved={ok} "
                                f"size={image.width()}x{image.height()}"
                            )
                        app.quit()

                    # Let the collapse/reflow animation settle before grabbing.
                    QTimer.singleShot(700, capture)
                except Exception as exc:  # noqa: BLE001
                    _write_startup_log(
                        "SELFTEST FAILED\n"
                        + "".join(
                            traceback.format_exception(type(exc), exc, exc.__traceback__)
                        )
                    )
                    app.exit(1)

            QTimer.singleShot(1400, finish_self_test)
        code = app.exec()
        _write_startup_log(f"EXIT {code}")
        return code
    except Exception as exc:  # noqa: BLE001 - entry point must report cleanly
        text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        _write_startup_log("FATAL\n" + text)
        QMessageBox.critical(
            None,
            f"{APP_NAME} · 启动失败",
            f"无法加载图鉴数据或创建窗口。\n\n{exc}\n\n"
            "请确认 assets/ 与 data/ 已一并打包。",
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
