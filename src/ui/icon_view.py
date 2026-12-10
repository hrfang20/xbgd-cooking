"""A small aspect-fit image widget used by cards, tiles and headers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from app_paths import asset_path
from theme import Theme
from ui.icon_loader import IconLoader


class IconView(QWidget):
    def __init__(
        self,
        loader: IconLoader,
        theme: Theme,
        size: int = 64,
        radius: int = 14,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._loader = loader
        self._theme = theme
        self._radius = radius
        self._image = QImage()
        self._placeholder = QImage()
        self._icon_path: str | None = None
        self._fallback_text = ""
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        loader.image_ready.connect(self._on_image_ready)

    def set_source(
        self,
        icon_relative: str | None,
        placeholder_relative: str,
        fallback_text: str = "",
    ) -> None:
        self._fallback_text = fallback_text[:1]
        self._placeholder = self._loader.load_placeholder(placeholder_relative)
        self._image = self._placeholder
        self._icon_path = None
        if not icon_relative:
            self.update()
            return
        path = asset_path(icon_relative)
        if path is None:
            self.update()
            return
        self._icon_path = str(path)
        if Path(path).suffix.lower() == ".svg":
            # Vector dish/utensil art renders synchronously; QImageReader has
            # no SVG plugin, so route it through the shared SVG renderer.
            self._image = self._loader.load_placeholder(icon_relative)
            self.update()
            return
        cached = self._loader.cached(self._icon_path)
        if cached is not None:
            if not cached.isNull():
                self._image = cached
            self.update()
            return
        self._loader.request(self._icon_path)
        self.update()

    def _on_image_ready(self, path: str, image: QImage) -> None:
        if path != self._icon_path or image.isNull():
            return
        self._image = image
        self.update()

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        background = QColor(self._theme.panel_alt)
        background.setAlpha(180)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(0, 0, -1, -1), self._radius, self._radius)
        painter.fillPath(path, background)

        image = self._image
        if image.isNull():
            painter.setPen(QPen(QColor(self._theme.border_strong), 1))
            painter.drawPath(path)
            if self._fallback_text:
                font = QFont(self.font())
                font.setPixelSize(max(18, int(self.width() * 0.46)))
                font.setWeight(QFont.Weight.DemiBold)
                painter.setFont(font)
                painter.setPen(QColor(self._theme.muted))
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._fallback_text)
            painter.end()
            return

        target = self.rect().adjusted(5, 5, -5, -5)
        scaled = image.size().scaled(
            target.size(), Qt.AspectRatioMode.KeepAspectRatio
        )
        draw_rect = QRect(0, 0, scaled.width(), scaled.height())
        draw_rect.moveCenter(target.center())
        painter.drawImage(draw_rect, image)
        painter.end()

    def sizeHint(self) -> QSize:
        return self.size()
