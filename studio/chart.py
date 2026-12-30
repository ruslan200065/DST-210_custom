"""Plot original samples and inspect ranges without modifying captured data."""

import math

import numpy as np
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from measure3 import dominant_bins
from workspace3 import AMBER as gold
from workspace3 import BLUE, font

CURSORS = (BLUE, "#f7a3d8")
GRID = "#25394e"


def axis_ticks(start, stop, divisions):
    """Use human-friendly increments without snapping any measured sample."""
    if start == stop:
        return [float(start)]
    lo, hi = sorted((float(start), float(stop)))
    target = (hi - lo) / divisions
    power = 10.0 ** math.floor(math.log10(target))
    gap = min((1, 2, 2.5, 5, 10), key=lambda n: abs(n * power - target)) * power
    first = math.ceil(lo / gap - 1e-10)
    last = math.floor(hi / gap + 1e-10)
    return [step * gap for step in range(first, last + 1)]


def visible_extrema(y, columns):
    """Bound painting cost while preserving both extremes, in sample order."""
    if len(y) <= 3 * columns:
        return slice(None)
    size = (len(y) + columns - 1) // columns
    count, rest = divmod(len(y), size)
    bins = y[: count * size].reshape(count, size)
    ids = np.stack((bins.argmin(1), bins.argmax(1)), axis=1)
    ids.sort(axis=1)
    ids += (np.arange(count) * size)[:, None]
    tail = []
    if rest:
        last = y[-rest:]
        tail = sorted([last.argmin() + count * size, last.argmax() + count * size])
    return np.concatenate(([0], ids.ravel(), np.asarray(tail, dtype=int), [len(y) - 1]))


def segment_metrics(x, y, marks):
    """A and B refer to original sample indices. Include both endpoints."""
    first, second = marks
    start, stop = sorted(marks)
    segment = y[start : stop + 1]
    return dict(
        count=len(segment),
        dx=abs(float(x[second] - x[first])),
        dy=float(y[second] - y[first]),
        peak_to_peak=float(np.ptp(segment)),
        rms=float(np.sqrt(np.mean(np.square(segment, dtype=float)))),
        mean=float(np.mean(segment)),
        maximum=float(np.max(segment)),
        peak_x=float(x[start + int(np.argmax(segment))]),
    )


class Chart(QWidget):
    cursorPlaced = Signal()
    rangeChanged = Signal()
    LEFT, RIGHT, TOP, BOTTOM = 79, 38, 42, 44

    def __init__(self):
        super().__init__()
        self.setMinimumSize(450, 205)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.overlay = None
        self.title = ""
        self.secondary = ""
        self.x = []
        self.step = 0
        self.show_peaks = True
        self.reset()

    def reset(self):
        self.zoom = 1.0
        self.start = 0.0
        self.marks = []
        self.active = 0
        self.hover = None
        self.panning = None
        self.drag = None
        self.rangeChanged.emit()
        self.update()

    def data(self, x, y, xu, yu, color):
        if (xu, yu) != getattr(self, "units", None) or (
            len(self.x)
            and len(x)
            and (xu == "мкс" or (xu == "Гц" and yu != "дБ"))
            and (len(self.x) != len(x) or self.x[-1] != x[-1])
        ):
            self.reset()
        self.units = xu, yu
        self.x, self.y, self.color = x, y, color
        if any(k >= len(x) for k in self.marks):
            self.reset()
        self.update()

    def span(self):
        n = len(self.x)
        k = min(n, max(8, round(n / self.zoom)))
        a = max(0, min(n - k, round(n * self.start)))
        return a, a + k

    def selection(self):
        if len(self.marks) != 2 or max(self.marks) >= len(self.x) or min(self.marks) < 0:
            return None
        start, stop = sorted(self.marks)
        return slice(start, stop + 1)

    def focus_selection(self):
        selection = self.selection()
        if selection is None:
            return
        n = len(self.x)
        k = min(n, max(8, selection.stop - selection.start))
        self.zoom = n / k
        self.start = max(0, min(1 - k / n, (selection.stop + selection.start - k) / (2 * n)))
        self.update()

    def plot_width(self):
        return max(1, self.width() - self.LEFT - self.RIGHT)

    def frac(self, e):
        return max(0, min(1, (e.position().x() - self.LEFT) / self.plot_width()))

    def nearest(self, fraction):
        """Handle irregular DMM timestamps and geometrically spaced Bode points."""
        a, b = self.span()
        x = self.x[a:b]
        target = x[0] + fraction * (x[-1] - x[0])
        if self.units[0] == "мкс" or self.units[1] == "дБ / 1 В":
            return round(a + fraction * (b - a - 1))
        if x[-1] == x[0]:
            return a
        if np.any(x[1:] < x[:-1]):
            return a + int(np.abs(x - target).argmin())
        k = int(np.searchsorted(x, target))
        if k and (k == len(x) or target - x[k - 1] <= x[k] - target):
            k -= 1
        return a + k

    def wheelEvent(self, e):
        if len(self.x) < 9 or not e.angleDelta().y():
            return
        f = self.frac(e)
        a, b = self.span()
        old = b - a
        self.zoom = max(
            1, min(len(self.x) / 8, self.zoom * (1.5 if e.angleDelta().y() > 0 else 1 / 1.5))
        )
        length = round(len(self.x) / self.zoom)
        self.start = max(0, min(len(self.x) - length, a + f * (old - length))) / len(self.x)
        self.update()

    def marker_pos(self, k):
        a, b = self.span()
        dx = self.x[b - 1] - self.x[a]
        if not dx:
            return self.LEFT
        return self.LEFT + (self.x[k] - self.x[a]) * self.plot_width() / dx

    def mousePressEvent(self, e):
        if not len(self.x):
            return
        if e.button() == Qt.RightButton:
            self.reset()
            return
        if e.button() == Qt.MiddleButton or (
            e.button() == Qt.LeftButton and e.modifiers() & Qt.ShiftModifier
        ):
            self.panning = (self.frac(e), self.start)
            self.setCursor(Qt.ClosedHandCursor)
            return
        if e.button() != Qt.LeftButton:
            return
        # Freeze the visible scope frame before placing a sample-level cursor.
        self.cursorPlaced.emit()
        k = self.nearest(self.frac(e))
        near = [
            (abs(self.marker_pos(i) - e.position().x()), idx) for idx, i in enumerate(self.marks)
        ]
        if near and min(near)[0] <= 7:
            self.active = min(near)[1]
        else:
            if len(self.marks) == 2:
                self.marks = []
            self.active = len(self.marks)
            self.marks.append(k)
            self.rangeChanged.emit()
        self.drag = self.active
        self.update()

    def mouseMoveEvent(self, e):
        if not len(self.x):
            return
        f = self.frac(e)
        self.hover = f
        if self.panning is not None:
            x, start = self.panning
            self.start = max(0, min(1 - 1 / self.zoom, start + (x - f) / self.zoom))
        elif self.drag is not None and self.drag < len(self.marks):
            self.marks[self.drag] = self.nearest(f)
        self.update()

    def mouseReleaseEvent(self, e):
        self.panning = None
        self.drag = None
        self.setCursor(Qt.CrossCursor)

    def leaveEvent(self, e):
        self.hover = None
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Left, Qt.Key_Right) and self.marks:
            direction = -1 if e.key() == Qt.Key_Left else 1
            index = min(self.active, len(self.marks) - 1)
            new = max(0, min(len(self.x) - 1, self.marks[index] + direction))
            self.marks[index] = new
            a, b = self.span()
            if not a <= new < b:
                self.start = max(0, min(len(self.x) - (b - a), new - (b - a) // 2)) / len(self.x)
            self.update()
        elif e.key() == Qt.Key_Delete:
            self.reset()
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor("#0d1828"))
            p.setPen(QColor("#21354b"))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
            p.setFont(font(13))
            if not len(self.x):
                p.setPen(QColor("#d0dfee"))
                p.setFont(font(18, True))
                rect = self.rect().translated(0, -14)
                p.drawText(rect, Qt.AlignCenter, "Нет данных для этого графика")
                p.setFont(font(14))
                p.setPen(QColor("#9db2cc"))
                p.drawText(
                    rect.translated(0, 31),
                    Qt.AlignCenter,
                    "Подключите DST-210, откройте запись или включите демо",
                )
                return
            self.draw_plot(p)

    def draw_plot(self, p):
        a, b = self.span()
        x, y = self.x[a:b], self.y[a:b]
        left, top = self.LEFT, self.TOP
        w = self.plot_width()
        selection = self.selection()
        h = self.height() - top - self.BOTTOM - (30 if selection else 0)
        right = left + w
        bottom = top + h
        xu, yu = self.units
        color = QColor(self.color)
        overlay = (
            self.overlay[a:b]
            if self.overlay is not None and len(self.overlay) == len(self.y)
            else None
        )
        lo, hi = float(y.min()), float(y.max())
        if overlay is not None:
            lo = min(lo, overlay.min())
            hi = max(hi, overlay.max())
        if self.step and hi - lo < 16 * self.step:
            mid = round((hi + lo) / (2 * self.step)) * self.step
            lo, hi = mid - 8 * self.step, mid + 8 * self.step
        pad = max(1e-9, (hi - lo) * 0.13, abs(hi) * 1e-12)
        if hi == lo:
            pad = max(1e-6, abs(hi) * 0.01)
        lo -= pad
        hi += pad
        scale = w / (x[-1] - x[0]) if x[-1] != x[0] else 0

        def X(value):
            return left + (value - x[0]) * scale

        def Y(value):
            return top + (hi - value) * h / (hi - lo)

        p.setFont(font(12))
        p.setPen(QColor("#aac1d9"))
        p.drawText(QRect(3, 8, left - 12, 22), Qt.AlignRight | Qt.AlignVCenter, yu)
        p.fillRect(left, top, w, h, QColor("#091421"))
        nx = 10 if w >= 910 else 8 if w >= 650 else 5
        ny = 8 if h >= 270 else 6 if h >= 205 else 4
        for xpos in axis_ticks(x[0], x[-1], nx):
            xx = round(X(xpos))
            p.setPen(QColor(GRID))
            p.drawLine(xx, top, xx, bottom)
            p.setPen(QColor("#9eb6cd"))
            p.drawText(QRect(xx - 41, bottom + 5, 82, 24), Qt.AlignCenter, f"{xpos:.8g}")
        p.drawText(QRect(1, bottom + 5, left - 12, 24), Qt.AlignRight | Qt.AlignVCenter, xu)
        for val in axis_ticks(lo, hi, ny):
            yy = round(Y(val))
            p.setPen(QColor(GRID))
            p.drawLine(left, yy, right, yy)
            p.setPen(QColor("#9eb6cd"))
            p.drawText(
                QRect(2, yy - 12, left - 12, 24), Qt.AlignRight | Qt.AlignVCenter, f"{val:.7g}"
            )
        if lo <= 0 <= hi:
            p.setPen(QPen(QColor("#466480"), 1, Qt.DashLine))
            p.drawLine(left, round(Y(0)), right, round(Y(0)))

        if selection:
            start = max(left, X(self.x[selection.start]))
            end = min(right, X(self.x[selection.stop - 1]))
            if end > start:
                p.fillRect(QRectF(start, top, end - start, h), QColor(83, 144, 230, 33))

        def trace(values, ink, width):
            ids = visible_extrema(values, w)
            xx = X(x[ids])
            yy = Y(values[ids])
            dense = np.abs(np.diff(yy)).sum() > 8 * w
            p.setPen(QPen(QColor(ink), 1 if dense else width))
            p.setRenderHint(QPainter.Antialiasing, not dense)
            if len(yy) == 1:
                p.drawEllipse(QPointF(xx[0], yy[0]), 3, 3)
            else:
                p.drawPolyline(QPolygonF([QPointF(u, v) for u, v in zip(xx, yy)]))

        if overlay is not None:
            trace(overlay, gold, 1.5)
        trace(y, self.color, 1.8)
        p.setRenderHint(QPainter.Antialiasing, False)
        if (
            self.show_peaks
            and xu == "Гц"
            and yu in ("дБ / 1 В", "В")
            and not self.marks
            and len(y) > 1
        ):
            peaks = []
            for i in dominant_bins(y):
                if (yu == "дБ / 1 В" and y[i] <= -180) or (yu == "В" and y[i] <= 0):
                    continue
                xx = X(x[i])
                yy = Y(y[i])
                caption = f"{x[i]:.5g} Гц"
                width = p.fontMetrics().horizontalAdvance(caption) + 12
                pos = int(min(max(left, xx - width / 2), right - width))
                # Stagger labels if two strong lines occupy adjacent pixels.
                ytop = max(top, round(yy) - 26)
                for _ in range(3):
                    if not any(
                        r.intersects(QRect(pos - 3, ytop - 2, width + 6, 24)) for r in peaks
                    ):
                        break
                    ytop += 25
                if ytop + 20 >= bottom:
                    continue
                peaks.append(QRect(pos, ytop, width, 20))
                p.fillRect(pos, ytop, width, 20, QColor("#3c3020"))
                p.setPen(QColor(gold))
                p.drawText(QRect(pos, ytop, width, 20), Qt.AlignCenter, caption)
                p.drawEllipse(QPointF(xx, yy), 2, 2)

        info = []
        p.setFont(font(13, True))
        for idx, k in enumerate(self.marks):
            if k >= len(self.x):
                continue
            u, v = X(self.x[k]), Y(self.y[k])
            name = "AB"[idx]
            ink = QColor(CURSORS[idx])
            if a <= k < b:
                p.setPen(QPen(ink, 1))
                p.drawLine(QPointF(u, top), QPointF(u, bottom))
                p.setBrush(ink)
                p.drawEllipse(QPointF(u, v), 4, 4)
                p.setBrush(Qt.NoBrush)
                tag = QRect(max(left, min(right - 20, round(u) - 10)), top, 20, 20)
                p.fillRect(tag, ink)
                p.setPen(QColor("#091421"))
                p.drawText(tag, Qt.AlignCenter, name)
            info.append(f"{name}   {self.x[k]:.6g} {xu}   {self.y[k]:.5g} {yu}")
        if selection:
            stats = segment_metrics(self.x, self.y, self.marks)
            dt = stats["dx"]
            items = [f"ΔX  {dt:.6g} {xu}", f"ΔY  {stats['dy']:+.5g} {yu}"]
            if xu == "мкс" and dt > 0:
                items.append(f"1/Δt  {1e6 / dt:.5g} Гц")
            if xu == "Гц":
                items.extend([f"Пик  {stats['maximum']:.5g} {yu}", f"при {stats['peak_x']:.6g} Гц"])
            else:
                items.extend(
                    [
                        f"Размах  {stats['peak_to_peak']:.5g} {yu}",
                        f"СКЗ  {stats['rms']:.5g} {yu}",
                        f"Среднее  {stats['mean']:.5g} {yu}",
                    ]
                )
            items.append(f"{stats['count']} точек")
            p.fillRect(1, self.height() - 36, self.width() - 2, 35, QColor("#14263b"))
            p.setPen(QColor("#cae0f9"))
            text = "      ".join(items)
            p.drawText(
                16,
                self.height() - 13,
                p.fontMetrics().elidedText(text, Qt.ElideRight, self.width() - 32),
            )

        if self.hover is not None and self.panning is None and self.drag is None:
            k = self.nearest(self.hover)
            u, v = X(self.x[k]), Y(self.y[k])
            p.setPen(QPen(QColor("#7796b5"), 1, Qt.DotLine))
            p.drawLine(QPointF(u, top), QPointF(u, bottom))
            p.setPen(color)
            p.drawEllipse(QPointF(u, v), 3, 3)
            hover = f"{self.x[k]:.7g} {xu}    {self.y[k]:.6g} {yu}"
        else:
            hover = ""
        banner = getattr(self, "banner", "")
        if banner:
            p.setPen(QColor(gold))
            p.drawText(left, 24, banner)
            return
        at = left
        if info:
            for label, marker in zip(info, CURSORS):
                p.setPen(QColor(marker))
                p.drawText(at, 24, label)
                at += p.fontMetrics().horizontalAdvance(label) + 25
        else:
            for label, ink in [
                (self.title or "Сигнал", color),
                (self.secondary if overlay is not None else "", QColor(gold)),
            ]:
                if label:
                    p.setPen(QPen(ink, 2))
                    p.drawLine(at, 19, at + 16, 19)
                    p.drawText(at + 23, 24, label)
                    at += p.fontMetrics().horizontalAdvance(label) + 46
        p.setFont(font(12))
        tip = hover or (
            "Перетащите курсор   ·   ← →  один отсчёт"
            if info
            else "Клик  A / B     ·     Колесо  масштаб     ·     Shift + ЛКМ  сдвиг     ·     ПКМ  сброс"
        )
        if self.zoom > 1:
            tip = f"×{self.zoom:.3g}     " + tip
        p.setPen(QColor("#b9d1e9" if hover else "#8da6c0"))
        if right > at + 5:
            p.drawText(
                QRect(at, 7, right - at, 24),
                Qt.AlignRight | Qt.AlignVCenter,
                p.fontMetrics().elidedText(tip, Qt.ElideRight, right - at),
            )
