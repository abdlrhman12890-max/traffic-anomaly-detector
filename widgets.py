"""Hand-styled widgets: cards, sliders, segmented control, small tables."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from theme import (
    ACCENT,
    CARD_ALT,
    FONT_MONO,
    TEXT,
    TEXT_DIM,
    TEXT_FAINT,
    TRACK,
)


class Card(QFrame):
    """Rounded white panel with an optional small caps title."""

    def __init__(self, title: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 15)
        self.body.setSpacing(11)
        self.title_label = None
        if title:
            self.title_label = QLabel(title.upper())
            self.title_label.setObjectName("cardTitle")
            self.body.addWidget(self.title_label)

    def add(self, widget, stretch=0):
        self.body.addWidget(widget, stretch)
        return widget

    def add_layout(self, layout):
        self.body.addLayout(layout)
        return layout


class NiceSlider(QSlider):
    """Slim slider with a filled track and a ringed handle."""

    def __init__(self, color: str = ACCENT, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.setRange(0, 1000)
        self.setFixedHeight(22)
        self.setCursor(Qt.PointingHandCursor)
        self._color = QColor(color)
        self._hover = False
        self.setMouseTracking(True)

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def _set_from_x(self, x: float):
        inset = 9.0
        width = max(self.width() - 2 * inset, 1.0)
        t = min(max((x - inset) / width, 0.0), 1.0)
        self.setValue(int(round(self.minimum() + t * (self.maximum() - self.minimum()))))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._set_from_x(event.position().x())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._set_from_x(event.position().x())
        super().mouseMoveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        inset = 9.0
        width = max(self.width() - 2 * inset, 1.0)
        mid = self.height() / 2.0
        span = max(self.maximum() - self.minimum(), 1)
        t = (self.value() - self.minimum()) / span

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(TRACK))
        painter.drawRoundedRect(QRectF(inset, mid - 2.0, width, 4.0), 2.0, 2.0)

        fill = width * t
        if fill > 0.6:
            painter.setBrush(self._color)
            painter.drawRoundedRect(QRectF(inset, mid - 2.0, fill, 4.0), 2.0, 2.0)

        cx = inset + fill
        radius = 7.5 if self._hover else 7.0
        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(self._color, 2.0))
        painter.drawEllipse(QPointF(cx, mid), radius, radius)
        painter.setBrush(self._color)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, mid), 2.6, 2.6)


class SliderRow(QWidget):
    """Caption + live value above a slider."""

    valueChanged = Signal(float)

    def __init__(self, label, lo, hi, value, fmt="{:.2f}", suffix="", parent=None):
        super().__init__(parent)
        self.lo, self.hi, self.fmt, self.suffix = float(lo), float(hi), fmt, suffix
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(3)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(6)
        self.name = QLabel(label)
        self.name.setObjectName("paramName")
        self.value_label = QLabel(self._text(value))
        self.value_label.setObjectName("paramValue")
        head.addWidget(self.name)
        head.addStretch(1)
        head.addWidget(self.value_label)
        box.addLayout(head)

        self.slider = NiceSlider()
        self.slider.setRange(0, 1000)
        self.slider.setValue(self._to_slider(value))
        self.slider.valueChanged.connect(self._on_slider)
        box.addWidget(self.slider)

    def _text(self, value):
        return self.fmt.format(value) + self.suffix

    def _to_slider(self, value):
        t = (float(value) - self.lo) / (self.hi - self.lo)
        return int(round(min(max(t, 0.0), 1.0) * 1000))

    def _on_slider(self, raw):
        value = self.lo + (self.hi - self.lo) * raw / 1000.0
        self.value_label.setText(self._text(value))
        self.valueChanged.emit(value)

    def value(self):
        return self.lo + (self.hi - self.lo) * self.slider.value() / 1000.0

    def set_value(self, value):
        self.slider.blockSignals(True)
        self.slider.setValue(self._to_slider(value))
        self.slider.blockSignals(False)
        self.value_label.setText(self._text(value))


class Segmented(QWidget):
    """Two or three mutually exclusive options in one rounded track."""

    changed = Signal(int)

    def __init__(self, options, parent=None):
        super().__init__(parent)
        self.frame = QFrame(self)
        self.frame.setObjectName("seg")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.frame)

        row = QHBoxLayout(self.frame)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(3)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for index, text in enumerate(options):
            button = QPushButton(text)
            button.setObjectName("segBtn")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.group.addButton(button, index)
            row.addWidget(button)
            self.buttons.append(button)
        self.buttons[0].setChecked(True)
        self.group.idClicked.connect(self.changed.emit)

    def set_index(self, index: int):
        for button in self.buttons:
            button.setChecked(False)
        self.buttons[index].setChecked(True)


class Dot(QWidget):
    def __init__(self, color: str, size=9, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(QRectF(0, 0, self.width(), self.height()))


class MiniBar(QWidget):
    def __init__(self, color: str, height=6, parent=None):
        super().__init__(parent)
        self._value = 0.0
        self._color = QColor(color)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_value(self, value: float):
        value = min(max(float(value), 0.0), 1.0)
        if abs(value - self._value) > 1e-4:
            self._value = value
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(0, 0, self.width(), self.height())
        radius = rect.height() / 2.0
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(TRACK))
        painter.drawRoundedRect(rect, radius, radius)
        width = rect.width() * self._value
        if width > 1.0:
            painter.setBrush(self._color)
            painter.drawRoundedRect(QRectF(0, 0, width, rect.height()), radius, radius)


class Chip(QLabel):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.set_tone(TEXT_DIM, "#F3F5FA")

    def set_tone(self, color: str, background: str, border: str = "transparent"):
        self.setStyleSheet(
            "QLabel {"
            f" color: {color}; background: {background}; border: 1px solid {border};"
            " border-radius: 9px; padding: 3px 9px; font-size: 11px; font-weight: 600;"
            "}"
        )


class ProfileRow(QWidget):
    """One measurement in plain words: its average and its spread."""

    def __init__(self, name, parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(2)
        self.name = QLabel(name)
        self.name.setStyleSheet(f"color:{TEXT}; font-size:11.5px; font-weight:600;")
        self.detail = QLabel("")
        self.detail.setStyleSheet(
            f"color:{TEXT_DIM}; font-size:10.5px; font-family:{FONT_MONO};"
        )
        box.addWidget(self.name)
        box.addWidget(self.detail)

    def set_values(self, average, spread):
        self.detail.setText(f"average {average:.2f}   spread ±{spread:.2f}")


class FlagTable(QWidget):
    """2x2: what the connection really was, against what the app marked it."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(5)
        self.grid.setVerticalSpacing(5)
        self.build(0, 0, 0, 0)

    def _clear(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def build(self, true_normal, false_alarm, missed, caught):
        self._clear()
        head = f"color:{TEXT_FAINT}; font-size:9.5px; font-weight:700;"
        for column, text in enumerate(["", "marked normal", "marked flagged"]):
            label = QLabel(text)
            label.setStyleSheet(head)
            label.setAlignment(Qt.AlignCenter if column else Qt.AlignLeft)
            self.grid.addWidget(label, 0, column)

        cell_base = (
            "QLabel { border-radius: 7px; padding: 6px 0px; font-size: 12px;"
            f" font-family: {FONT_MONO}; font-weight: 600; "
        )
        rows = [
            ("actually normal", [(true_normal, True), (false_alarm, False)]),
            ("actually attack", [(missed, False), (caught, True)]),
        ]
        for row, (name, cells) in enumerate(rows):
            label = QLabel(name)
            label.setStyleSheet(f"color:{TEXT_FAINT}; font-size:9.5px; font-weight:700;")
            label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.grid.addWidget(label, row + 1, 0)
            for column, (value, good) in enumerate(cells):
                cell = QLabel(str(value))
                cell.setAlignment(Qt.AlignCenter)
                if good:
                    tone = "color:#0B7A57; background:#E8F7F1;"
                elif value:
                    tone = "color:#B23B2E; background:#FDEDEA;"
                else:
                    tone = f"color:{TEXT_FAINT}; background:{CARD_ALT};"
                cell.setStyleSheet(cell_base + tone + "}")
                self.grid.addWidget(cell, row + 1, column + 1)
        for column in range(3):
            self.grid.setColumnStretch(column, 1)
