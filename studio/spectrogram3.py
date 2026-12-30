"""Peak-preserving spectrum history. The colour scale never edits exported bins."""

import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from workspace3 import font

PALETTES = {
    "Полярная": (
        "#091421",
        "#19356b",
        "#5558bc",
        "#288ed0",
        "#1cd8d0",
        "#98ec79",
        "#ffca55",
        "#ff7360",
        "#ffedee",
    ),
    "Тепловая": (
        "#0d101c",
        "#261c4b",
        "#54237c",
        "#952785",
        "#d83d6b",
        "#f86a49",
        "#fca635",
        "#ffe066",
        "#fffbd5",
    ),
    "Океан": (
        "#05111e",
        "#102947",
        "#104878",
        "#186da1",
        "#218cb1",
        "#16bac0",
        "#48dbbb",
        "#a8ebd3",
        "#f6fffa",
    ),
}
SCALES = {
    "Общая": (-90, 10),
    "Слабый сигнал": (-120, -40),
    "Высокий уровень": (-50, 30),
}


def lookup(colors):
    """The same 256 entries serve both raster and legend."""
    rgb = np.array([QColor(c).getRgb()[:3] for c in colors])
    values = np.stack(
        [np.interp(np.linspace(0, len(colors) - 1, 256), np.arange(len(colors)), v) for v in rgb.T],
        axis=-1,
    )
    return [QColor(*row.tolist()).rgb() for row in np.rint(values).astype("u1")]


TABLES = {name: lookup(colors) for name, colors in PALETTES.items()}


def bands(sample_rate, count, groups):
    """First and last actual rFFT bins for each reduced display column."""
    cuts = np.arange(groups + 1) * (count // 2 + 1) // groups
    return cuts[:-1] * sample_rate / count, (cuts[1:] - 1) * sample_rate / count


class Spectrogram(QWidget):
    LEFT = 73
    TOP = 42

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumSize(400, 200)
        self.setCursor(Qt.CrossCursor)
        self.clear()

    def clear(self):
        self.z = None
        self.image = QImage()
        self.hover = None
        self.update()

    def display(self, values, rate, count, palette, scale):
        self.z = values
        self.palette = palette
        self.low, self.high = SCALES[scale]
        h, w = values.shape
        self.first, self.last = bands(rate, count, w)
        raw = np.clip((values - self.low) * (255 / (self.high - self.low)), 0, 255).astype("u1")
        self.image = QImage(raw.data, w, h, raw.strides[0], QImage.Format_Indexed8).copy()
        self.image.setColorTable(TABLES[palette])
        self.update()

    def plot(self):
        return QRect(
            self.LEFT, self.TOP, self.width() - self.LEFT - 93, self.height() - self.TOP - 41
        )

    def mouseMoveEvent(self, e):
        self.hover = e.position().toPoint()
        self.update()

    def leaveEvent(self, e):
        self.hover = None
        self.update()

    def paintEvent(self, e):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor("#0d1828"))
            p.setFont(font(13))
            p.setPen(QColor("#b2c8e0"))
            if self.z is None:
                p.drawText(self.rect(), Qt.AlignCenter, "Нет кадров осциллографа")
                return
            rows, cols = self.z.shape
            rect = self.plot()
            p.drawImage(rect, self.image)
            p.drawText(self.LEFT, 25, "Частота, Гц")
            p.drawText(12, 25, "Кадр")
            p.drawText(rect.right() + 16, 25, "дБ / 1 В")
            steps = 8 if rect.width() > 800 else 5
            for i in range(steps + 1):
                x = rect.left() + round(rect.width() * i / steps)
                p.drawText(
                    QRect(x - 45, rect.bottom() + 6, 90, 22),
                    Qt.AlignCenter,
                    f"{self.last[-1] * i / steps:.6g}",
                )
            side = QRect(rect.right() + 16, rect.top(), 12, rect.height())
            ramp = QLinearGradient(0, rect.bottom(), 0, rect.top())
            colors = PALETTES[self.palette]
            for i, c in enumerate(colors):
                ramp.setColorAt(i / (len(colors) - 1), QColor(c))
            p.fillRect(side, ramp)
            ticks = max(1, min(5, rows - 1))
            for i in range(ticks + 1):
                y = rect.top() + round((rect.height() - 1) * i / ticks)
                if rows == 1 and i:
                    continue
                num = 1 + round((rows - 1) * i / ticks)
                p.drawText(
                    QRect(4, y - 12, rect.left() - 16, 24),
                    Qt.AlignRight | Qt.AlignVCenter,
                    str(num),
                )
            for i in range(6):
                y = rect.top() + round((rect.height() - 1) * i / 5)
                p.drawText(
                    side.right() + 9, y + 4, f"{self.high - (self.high - self.low) * i / 5:g}"
                )
            if self.hover is not None and rect.contains(self.hover):
                x, y = self.hover.x(), self.hover.y()
                c = min(cols - 1, int((x - rect.left() + 0.5) * cols / rect.width()))
                r = min(rows - 1, int((y - rect.top() + 0.5) * rows / rect.height()))
                p.setPen(QPen(QColor("#eaf8ff"), 1, Qt.DotLine))
                p.drawLine(x, rect.top(), x, rect.bottom())
                p.drawLine(rect.left(), y, rect.right(), y)
                f = f"{self.first[c]:.6g}"
                if self.last[c] != self.first[c]:
                    f += f"–{self.last[c]:.6g}"
                caption = f"Кадр {r + 1}     {f} Гц     Пик {self.z[r, c]:.2f} дБ"
            else:
                caption = "Наведите курсор на нужный участок"
            p.setPen(QColor("#72e8c9"))
            p.drawText(
                QRect(rect.left() + 116, 7, rect.width() - 116, 24),
                Qt.AlignRight | Qt.AlignVCenter,
                caption,
            )
