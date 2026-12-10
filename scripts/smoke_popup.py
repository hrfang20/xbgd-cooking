#!/usr/bin/env python3
"""Capture a real expanded filter popup for visual inspection."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtWidgets import QApplication

from data_loader import Catalog
from theme import DARK, LIGHT
from ui.main_window import MainWindow


def main() -> None:
    app = QApplication([])
    window = MainWindow(Catalog.load())
    window.show()
    app.processEvents()
    for theme in (LIGHT, DARK):
        window._theme = theme
        window._apply_theme()
        app.processEvents()
        combo = window.quality_combo
        combo.showPopup()
        app.processEvents()
        popup = combo.view().window()
        output = ROOT / "build" / f"popup-{theme.name}-smoke.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        image = popup.grab()
        image.save(str(output))
        window_image = ROOT / "build" / f"popup-{theme.name}-window.png"
        window.grab().save(str(window_image))
        pixels = image.toImage()
        corners = [pixels.pixelColor(x, y).getRgb() for x, y in
                   ((0, 0), (pixels.width()-1, 0), (0, pixels.height()-1),
                    (pixels.width()-1, pixels.height()-1))]
        assert all(alpha == 0 for *_rgb, alpha in corners), corners
        print(f"popup={output} size={pixels.width()}x{pixels.height()} corners={corners}")
        print(f"window={window_image}")
        combo.hidePopup()
    window.close()


if __name__ == "__main__":
    main()
