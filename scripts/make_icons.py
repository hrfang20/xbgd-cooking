#!/usr/bin/env python3
"""Render the bundled SVG logo to PNG and a multi-resolution Windows ICO."""

from __future__ import annotations

import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402

SVG = ROOT / "assets" / "app_icon.svg"
PNG = ROOT / "assets" / "app_icon.png"
ICO = ROOT / "assets" / "app_icon.ico"
SIZES = [16, 24, 32, 48, 64, 128, 256]


def render(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    renderer = QSvgRenderer(str(SVG))
    if not renderer.isValid():
        raise RuntimeError(f"无法读取 SVG: {SVG}")
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter)
    painter.end()
    return image


def png_bytes(image: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise RuntimeError("PNG 编码失败")
    buffer.close()
    return bytes(data)


def write_ico(images: list[QImage]) -> None:
    payloads = [png_bytes(image) for image in images]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries = []
    for image, payload in zip(images, payloads):
        width = 0 if image.width() >= 256 else image.width()
        height = 0 if image.height() >= 256 else image.height()
        entries.append(
            struct.pack(
                "<BBBBHHII",
                width,
                height,
                0,
                0,
                1,
                32,
                len(payload),
                offset,
            )
        )
        offset += len(payload)
    ICO.write_bytes(header + b"".join(entries) + b"".join(payloads))


def main() -> int:
    app = QGuiApplication(sys.argv)
    images = [render(size) for size in SIZES]
    images[-1].save(str(PNG), "PNG")
    write_ico(images)
    print(f"PNG: {PNG} ({images[-1].width()}x{images[-1].height()})")
    print(f"ICO: {ICO} ({len(images)} sizes)")
    del app
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
