"""Filter combo with a clean translucent popup and painted chevron."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QComboBox


class FilterComboBox(QComboBox):
    def showPopup(self) -> None:  # noqa: N802
        view = self.view()
        popup = view.window()
        popup.setWindowFlags(
            popup.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        popup.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        popup.setAutoFillBackground(False)
        view.setAutoFillBackground(False)
        view.viewport().setAutoFillBackground(False)
        super().showPopup()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        color = QColor(self.palette().color(self.foregroundRole()))
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        x = self.width() - 16
        y = self.height() // 2
        painter.drawLine(x - 4, y - 2, x, y + 2)
        painter.drawLine(x, y + 2, x + 4, y - 2)
