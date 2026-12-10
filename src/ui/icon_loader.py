"""Asynchronous raster icon loading with an in-process cache."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from PySide6.QtCore import QObject, QRunnable, QSize, QThreadPool, Qt, Signal, Slot
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtSvg import QSvgRenderer

from app_paths import asset_path


class _IconSignals(QObject):
    finished = Signal(str, QImage)


class _IconTask(QRunnable):
    def __init__(self, path: str, target: QSize) -> None:
        super().__init__()
        self.path = path
        self.target = target
        self.signals = _IconSignals()

    @Slot()
    def run(self) -> None:  # pragma: no cover - exercised by the running GUI
        reader = QImageReader(self.path)
        reader.setAutoTransform(True)
        original = reader.size()
        if original.isValid() and not original.isEmpty():
            # Fit inside the target box without distortion.  Qt handles both
            # portrait and landscape fish/crop sprites.
            scaled = original.scaled(
                self.target, Qt.AspectRatioMode.KeepAspectRatio
            )
            reader.setScaledSize(scaled)
        image = reader.read()
        if image.isNull():
            image = QImage()
        self.signals.finished.emit(self.path, image)


class IconLoader(QObject):
    """Loads ingredient images off the GUI thread and caches them.

    ``path`` arguments are absolute filesystem paths.  Cards request the same
    image only once; repeated requests receive the cached preview immediately
    on the next event-loop turn.
    """

    image_ready = Signal(str, QImage)

    def __init__(self, parent: QObject | None = None, cache_size: int = 192) -> None:
        super().__init__(parent)
        self._cache: dict[str, QImage] = {}
        self._pending: set[str] = set()
        self._target = QSize(cache_size, cache_size)
        self._pool = QThreadPool(self)
        # Leave headroom for the UI thread and plugin loading.
        self._pool.setMaxThreadCount(4)
        self._placeholders: dict[str, QImage] = {}

    def cached(self, path: str) -> QImage | None:
        return self._cache.get(path)

    def request(self, path: str | Path) -> None:
        key = str(path)
        cached = self._cache.get(key)
        if cached is not None:
            self.image_ready.emit(key, cached)
            return
        if key in self._pending:
            return
        if not Path(key).is_file():
            self._cache[key] = QImage()
            self.image_ready.emit(key, QImage())
            return
        self._pending.add(key)
        task = _IconTask(key, self._target)
        task.signals.finished.connect(self._on_loaded)
        self._pool.start(task)

    @Slot(str, QImage)
    def _on_loaded(self, path: str, image: QImage) -> None:
        self._pending.discard(path)
        self._cache[path] = image
        self.image_ready.emit(path, image)

    def load_placeholder(self, relative_path: str, size: int = 192) -> QImage:
        """Render a bundled SVG placeholder synchronously.

        SVG rendering is cheap and placeholders are shown immediately while the
        raster icon is still being decoded on a worker thread.
        """

        key = f"{relative_path}@{size}"
        cached = self._placeholders.get(key)
        if cached is not None:
            return cached
        path = asset_path(relative_path)
        image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        if path is None or not Path(path).is_file():
            self._placeholders[key] = image
            return image
        renderer = QSvgRenderer(str(path))
        if not renderer.isValid():
            self._placeholders[key] = image
            return image
        from PySide6.QtGui import QPainter

        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter)
        painter.end()
        self._placeholders[key] = image
        return image

    def shutdown(self, wait_ms: int = 1500) -> None:
        self._pool.clear()
        self._pool.waitForDone(wait_ms)


def raster_icon_paths(paths: Iterable[str | None]) -> list[str]:
    result: list[str] = []
    for relative in paths:
        if not relative:
            continue
        path = asset_path(relative)
        if path is not None:
            result.append(str(path))
    return result
