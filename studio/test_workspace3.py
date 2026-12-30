"""Studio 3 graph tests, offline only. No generator, COM port or MCP server."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from chart import axis_ticks, dominant_bins, segment_metrics, visible_extrema
from engine import frame_spectrum, volts
from simulator import demo
from spectrogram3 import PALETTES, SCALES, bands
from studio import Studio


def numeric():
    samples = np.zeros(65536)
    samples[[0, 32761, 32762, 65534, 65535]] = [0.003, 0.001, -0.002, 4, -3]
    indices = visible_extrema(samples, 1103)
    assert np.all(np.diff(indices) >= 0) and len(indices) <= 2 * 1103 + 4
    assert {0, 32761, 32762, 65534, 65535}.issubset(set(indices))
    assert dominant_bins(np.array([0, 5, 0, 4, 0, 3, 0, 0, 0, 1])) == [1, 5, 9]
    assert axis_ticks(-0.5, 1.5, 4) == [-0.5, 0, 0.5, 1, 1.5]
    assert axis_ticks(10.0, 10.0, 10) == [10.0]
    result = segment_metrics(np.arange(4), np.array([1.0, 2.0, 3.0, 4.0]), [3, 1])
    assert result["count"] == 3 and result["dy"] == -2 and result["mean"] == 3
    assert np.isclose(result["rms"], np.sqrt(29 / 3)) and result["dx"] == 2
    for cnt in (9, 128, 1801, 65536):
        n = cnt // 2 + 1
        buckets = min(n, 512)
        starts, ends = bands(cnt, cnt, buckets)
        assert starts[0] == 0 and ends[-1] == cnt // 2
        np.testing.assert_array_equal(starts[1:], ends[:-1] + 1)


def controls(app):
    studio = Studio()
    studio.resize(1280, 694)
    studio.show()
    studio.timer.stop()
    studio.demo_mode()
    for i in range(12):
        for packet in demo(i):
            studio.accept(1800000000.0 + i * 0.25, packet)
    studio.sync()
    app.processEvents()
    chart = studio.chart
    raw = volts(studio.frozen[1]).copy()
    assert chart.height() >= 300
    for point in (QPoint(210, 130), QPoint(650, 130)):
        QTest.mouseClick(chart, Qt.LeftButton, pos=point)
    assert studio.pause.isChecked() and studio.range_csv.isVisible()
    first, second = chart.marks
    assert 0 < first < second < len(raw)
    QTest.keyClick(chart, Qt.Key_Right)
    assert chart.marks == [first, second + 1]
    QTest.mousePress(chart, Qt.LeftButton, pos=QPoint(210, 130))
    QTest.mouseMove(chart, QPoint(314, 161))
    QTest.mouseRelease(chart, Qt.LeftButton, pos=QPoint(314, 161))
    assert first < chart.marks[0] < chart.marks[1]
    studio.to_range.click()
    selection = chart.selection()
    assert chart.span() == (selection.start, selection.stop)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "AB.csv"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
            studio.range_csv.click()
        csv = np.loadtxt(path, delimiter=",", skiprows=1)
        np.testing.assert_array_equal(csv[:, 1], raw[selection])
    studio.accept(1800000005, next(demo(99)))
    studio.sync()
    np.testing.assert_array_equal(chart.y, raw)
    QTest.mouseClick(chart, Qt.RightButton, pos=QPoint(177, 111))
    assert chart.zoom == 1 and not chart.marks and studio.range_csv.isHidden()
    studio.tabs.setCurrentIndex(1)
    studio.fftScale.setCurrentIndex(1)
    frequency, spectrum = frame_spectrum(studio.frozen[1])
    np.testing.assert_array_equal(chart.y, spectrum)
    studio.fftScale.setCurrentIndex(0)
    np.testing.assert_array_equal(studio.exportdata[2], spectrum)
    studio.tabs.setCurrentIndex(5)
    matrix = studio.exportdata[2].copy()
    for i, _ in enumerate(PALETTES):
        studio.heatPalette.setCurrentIndex(i)
        for j, _ in enumerate(SCALES):
            studio.heatScale.setCurrentIndex(j)
            assert not studio.water.image.isNull()
            np.testing.assert_array_equal(matrix, studio.exportdata[2])
    studio.tabs.setCurrentIndex(2)
    assert chart.nearest(0.5) in (5, 6)
    chart.data(np.array([0.0, 2.0, 9.0, 10.0]), np.arange(4.0), "Гц", "дБ", "#ffffff")
    assert chart.nearest(0.62) == 2
    for tab in range(10):
        studio.tabs.setCurrentIndex(tab)
        studio.resize(1024, 630)
        studio.sync()
        app.processEvents()
        assert studio.minimumSizeHint().width() <= 1024
        assert not studio.grab().isNull()
    studio.close()


if __name__ == "__main__":
    numeric()
    app = QApplication([])
    for f in ("segoeui", "segoeuib", "consola"):
        QFontDatabase.addApplicationFont(f"C:/Windows/Fonts/{f}.ttf")
    controls(app)
    print(
        "PASS Studio 3 cursor drag, sample nudge, zoom, exact raw CSV, FFT, palettes, envelopes, all tabs"
    )
