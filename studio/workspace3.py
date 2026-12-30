"""Instrument chrome and lightweight, semantic metric cards for Studio."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

MINT = "#5de2c2"
BLUE = "#74baff"
AMBER = "#ffca72"
LILAC = "#c0a3ff"
CORAL = "#ff8c91"
PALETTE = (BLUE, MINT, AMBER, LILAC)

STYLE = """
QWidget {background:#0b121e; color:#e4edf9; font:10pt 'Segoe UI'}
QLabel {background:transparent}
QPushButton, QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {
    background:#152338; border:1px solid #293d57; border-radius:6px; padding:5px 10px;
}
QSpinBox,QDoubleSpinBox{padding:5px 3px 5px 7px; color:#d5e5f6}
QComboBox {padding-right:21px}
QComboBox QLineEdit{padding:0; border:0}
QComboBox QAbstractItemView{background:#121f32; padding:4px; selection-background-color:#254669}
QPushButton:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {border-color:#5de2c2}
QPushButton:pressed {background:#254258}
QPushButton:disabled, QComboBox:disabled{color:#7c8fa9; background:#101a29; border-color:#1b2b40}
QPushButton:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus{border-color:#7bbffc}
QPushButton#go:enabled{background:#5de2c2; border-color:#5de2c2; color:#06231e; font-weight:600}
QPushButton#go:enabled:hover{background:#8ff6df}
QPushButton#cursorAction:enabled{color:#94d1ff; border-color:#315775; background:#152c40}
QPushButton#record:enabled{color:#ff9da0}
QPushButton#assist{color:#cfbaff; background:#221f3c; border-color:#403960}
QLabel#brand {color:#5de2c2; font:bold 15pt 'Segoe UI'}
QLabel#source{color:#99caff; background:#122941; border-radius:5px; padding:4px 9px; font-weight:600}
QLabel#section{color:#8da7c3; font-weight:600; padding-right:4px}
QLabel#help {color:#96afc7}
QLabel#message {color:#ffd489; padding-left:6px}
QLabel#foot {color:#9baec6; padding:1px 3px}
QLabel#counter {color:#afc4db; font:10pt 'Consolas'}
QTabBar{background:#0b121e}
QTabBar::tab {padding:8px 8px; color:#a3b6cd; border-bottom:2px solid #213248}
QTabBar::tab:selected {color:#71e5cb; background:#112932; border-bottom-color:#5de2c2}
QTabBar::tab:hover:!selected{color:#ffffff;background:#152337}
QPlainTextEdit {font:11pt Consolas; background:#0e1929; padding:12px; border:1px solid #20354a; border-radius:7px}
QCheckBox {spacing:6px}
QCheckBox::indicator:unchecked{width:12px;height:12px;border:1px solid #607c97; border-radius:3px; background:#101a29}
QCheckBox::indicator:checked{width:14px;height:14px;}
QCheckBox::indicator:unchecked:disabled{border-color:#334562}
QCheckBox:disabled{color:#7388a1}
QSlider::groove:horizontal{background:#253951; height:5px; border-radius:2px}
QSlider::sub-page:horizontal{background:#397f80;border-radius:2px}
QSlider::handle:horizontal{background:#74e9cf; width:12px; margin:-4px 0; border-radius:6px}
QToolTip{color:#eaf3ff;background:#152338; border:1px solid #4b6685;padding:4px}
"""


def font(px, bold=False):
    f = QFont("Segoe UI")
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.DemiBold)
    return f


def poly(p, coords):
    p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in coords]))


class Brand(QWidget):
    """Logo as strokes so that portable builds need no extra assets."""

    def __init__(self, version):
        super().__init__()
        self.version = version
        self.setFixedSize(274, 37)
        self.setAccessibleName("RusXray Studio " + version)

    def paintEvent(self, e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#143942"))
            p.drawRoundedRect(QRectF(0, 2, 34, 33), 8, 8)
            p.setPen(QPen(QColor(MINT), 2.1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            poly(p, [(4, 19), (10, 19), (14, 10), (19, 27), (23, 16), (26, 19), (30, 19)])
            p.setFont(font(19, True))
            p.setPen(QColor("#edf6ff"))
            p.drawText(44, 25, "RusXray")
            x = 44 + p.fontMetrics().horizontalAdvance("RusXray") + 6
            p.setPen(QColor(MINT))
            p.drawText(x, 25, "Studio")
            x += p.fontMetrics().horizontalAdvance("Studio") + 8
            p.setFont(font(12, True))
            p.setPen(QColor("#9db2cc"))
            p.drawText(x, 24, self.version)


def hint(text, name="help"):
    w = QLabel(text)
    w.setObjectName(name)
    return w


class Metric(QLabel):
    def __init__(self, index):
        super().__init__()
        self.index = index
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setFixedHeight(65)
        self.setTextFormat(Qt.PlainText)
        self.key = self.value = ""
        self.ink = PALETTE[index]

    def set_metric(self, key, value):
        value = str(value)
        if self.key == key and self.value == value:
            return
        self.key, self.value = key, value
        self.ink = CORAL if key == "ВНЕ ДОПУСКА" else PALETTE[self.index]
        self.setText(f"{key}   {value}")
        self.setToolTip(self.text())
        self.update()

    def paintEvent(self, e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor("#111e30"))
            p.setPen(QColor("#213447"))
            p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 8, 8)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(self.ink), 3, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(1, 13, 1, 51)
            p.setFont(font(13))
            p.setPen(QColor("#a8bdd5"))
            p.drawText(
                15, 21, p.fontMetrics().elidedText(self.key, Qt.ElideRight, self.width() - 34)
            )
            p.setFont(font(23, True))
            p.setPen(QColor(self.ink))
            if p.fontMetrics().horizontalAdvance(self.value) > self.width() - 30:
                p.setFont(font(17, True))
            p.drawText(
                14, 50, p.fontMetrics().elidedText(self.value, Qt.ElideRight, self.width() - 28)
            )
            # The icon encodes the measured quantity, never a synthetic history.
            if self.width() < 208 or self.key not in {
                "Пик FFT",
                "Размах",
                "СКЗ",
                "Среднее",
                "Амплитуда пика",
                "Шаг FFT",
                "Окно",
            }:
                return
            if p.fontMetrics().horizontalAdvance(self.value) > self.width() - 97:
                return
            p.translate(self.width() - 61, 19)
            p.setPen(QPen(QColor(self.ink), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setOpacity(0.78)
            if self.key == "Пик FFT":
                for i, v in enumerate([4, 8, 24, 11, 5, 12, 6, 3]):
                    p.drawLine(i * 6, 24 - v, i * 6, 24)
            elif self.key in {"Размах", "Амплитуда пика"}:
                poly(p, [(1, 12), (7, 12), (12, 2), (22, 24), (27, 12), (31, 12)])
                poly(p, [(35, 6), (39, 2), (43, 6)])
                poly(p, [(35, 20), (39, 24), (43, 20)])
                p.drawLine(39, 2, 39, 24)
            elif self.key in {"СКЗ", "Шаг FFT"}:
                poly(
                    p,
                    [
                        (0, 22),
                        (0, 4),
                        (12, 4),
                        (12, 22),
                        (25, 22),
                        (25, 4),
                        (38, 4),
                        (38, 22),
                        (43, 22),
                    ],
                )
                p.setPen(QPen(QColor(self.ink), 1, Qt.DashLine))
                p.drawLine(0, 13, 44, 13)
            else:
                p.drawLine(0, 13, 44, 13)
                p.setOpacity(0.5)
                poly(p, [(0, 13), (6, 3), (12, 3), (20, 13), (27, 23), (34, 23), (43, 13)])
