import numpy as np
from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QWidget,
)

mint = "#48e5c2"
gold = "#ffbc63"


class Chart(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(500, 240)
        self.overlay = None
        self.x = []
        self.step = 0
        self.reset()

    def reset(self):
        self.zoom = 1
        self.start = 0
        self.marks = []
        self.update()

    def data(self, x, y, xu, yu, color):
        if (xu, yu) != getattr(self, "units", None):
            self.reset()
        self.units = xu, yu
        self.x, self.y, self.color = x, y, color
        self.update()

    def span(self):
        n = len(self.x)
        k = min(n, max(8, int(n / self.zoom)))
        a = max(0, min(n - k, int(n * self.start)))
        return a, a + k

    def frac(self, e):
        return max(0, min(1, (e.position().x() - 82) / (self.width() - 116)))

    def wheelEvent(self, e):
        if len(self.x) < 9:
            return
        f = self.frac(e)
        old = 1 / self.zoom
        self.zoom = max(
            1, min(len(self.x) / 8, self.zoom * (1.5 if e.angleDelta().y() > 0 else 1 / 1.5))
        )
        a, b = self.span()
        self.start = max(0, min(1 - 1 / self.zoom, self.start + f * (old - 1 / self.zoom)))
        self.update()

    def mousePressEvent(self, e):
        if not len(self.x):
            return
        a, b = self.span()
        if e.button() == Qt.RightButton:
            self.reset()
            return
        if len(self.marks) == 2:
            self.marks = []
        self.marks.append(round(a + self.frac(e) * (b - a - 1)))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0c1623"))
        p.setPen(QColor("#93abc1"))

        if not len(self.x):
            p.drawText(
                self.rect(), Qt.AlignCenter, "Подключите DST-210, откройте запись или включите демо"
            )
            return
        a, b = self.span()
        x, y = self.x[a:b], self.y[a:b]
        w, h = self.width() - 116, self.height() - 96
        lo, hi = y.min(), y.max()
        overlay = (
            self.overlay[a:b]
            if self.overlay is not None and len(self.overlay) == len(self.y)
            else None
        )
        if overlay is not None:
            lo = min(lo, overlay.min())
            hi = max(hi, overlay.max())
        if self.step and hi - lo < 16 * self.step:
            mid = round((hi + lo) / (2 * self.step)) * self.step
            lo, hi = mid - 8 * self.step, mid + 8 * self.step
        pad = max(0.0001, (hi - lo) * 0.12)
        lo -= pad
        hi += pad
        for i in range(9):
            xx = 82 + int(w * i / 8)
            yy = 46 + int(h * i / 8)
            p.setPen(QColor("#203349"))
            p.drawLine(xx, 46, xx, 46 + h)
            p.drawLine(82, yy, 82 + w, yy)
            p.setPen(QColor("#99b2c9"))
            p.drawText(
                QRect(xx - 40, h + 55, 80, 24),
                Qt.AlignCenter,
                f"{x[0] + (x[-1] - x[0]) * i / 8:.4g}",
            )
            p.drawText(
                QRect(1, yy - 12, 74, 24),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{hi - (hi - lo) * i / 8:.5g}",
            )
        p.drawText(12, 26, self.units[1])
        p.drawText(82, h + 88, self.units[0])
        X = 82 + (x - x[0]) * w / max(1e-18, x[-1] - x[0])
        Y = 46 + (hi - y) * h / (hi - lo)

        def trace(xx, yy, color, width):
            if len(yy) > w * 3:
                step = len(yy) // w
                z = yy[: step * w].reshape(w, step)
                idx = np.column_stack((z.argmin(1), z.argmax(1)))
                ids = np.r_[
                    (np.sort(idx, axis=1) + np.arange(w)[:, None] * step).flatten(),
                    np.arange(w * step, len(yy)),
                ]
                xx, yy = xx[ids], yy[ids]
            dense = np.abs(np.diff(yy)).sum() > 8 * w
            p.setPen(QPen(QColor(color), 1 if dense else width))
            p.setRenderHint(QPainter.Antialiasing, not dense)
            if len(yy) == 1:
                p.drawEllipse(QPointF(xx[0], yy[0]), 3, 3)
            else:
                p.drawPolyline(QPolygonF([QPointF(u, v) for u, v in zip(xx, yy)]))

        if overlay is not None:
            trace(X, 46 + (hi - overlay) * h / (hi - lo), gold, 1.4)
        trace(X, Y, self.color, 1.7)
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setPen(QPen(QColor(gold), 1))
        self.marks = [k for k in self.marks if k < len(self.x)]
        info = []
        for name, k in zip("AB", self.marks):
            if a <= k < b:
                u = 82 + (self.x[k] - x[0]) * w / max(1e-18, x[-1] - x[0])
                p.drawLine(QPointF(u, 46), QPointF(u, h + 46))
            info.append(f"{name}  {self.y[k]:.5g} {self.units[1]}")
        if len(self.marks) == 2:
            i, j = self.marks
            info.append(
                f"ΔX  {abs(self.x[j] - self.x[i]):.6g} {self.units[0]}     ΔY  {self.y[j] - self.y[i]:+.5g} {self.units[1]}"
            )
        p.drawText(
            82,
            26,
            getattr(self, "banner", "")
            or "      ".join(info)
            or "ЛКМ   курсоры A / B      •      Колесо   масштаб      •      ПКМ   сброс",
        )
