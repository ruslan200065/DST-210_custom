import base64
import os
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import numpy as np
from dashboard import graph
from PySide6.QtWidgets import QApplication
from simulator import demo

from studio import Studio

app = QApplication([])
w = Studio()
w.timer.stop()
w.demo_mode()
m = next(demo(0))
raw = np.random.default_rng(42).integers(127, 129, 900, dtype="u1")
m.update(cnt=900, hz=300000, perVolt=5.125, zero=128, d=base64.b64encode(raw).decode())
w.accept(time.time(), m)
w.sync()
assert w.chart.step == 1 / 5.125 and "USB" in w.cards[0].text()
y = w.chart.y.copy()
assert np.array_equal(y, (raw.astype(float) - 128) / 5.125)
w.stable.setChecked(False)
assert w.chart.step == 0 and np.array_equal(y, w.chart.y) and np.array_equal(y, w.exportdata[2])
img = np.zeros((48, 158), dtype="u1")
graph(img, y, False, 1 / 5.125)
assert np.ptp(np.where(img[:, 0])[0]) <= 4
w.tabs.setCurrentIndex(1)
assert w.chart.step == 0
w.close()
print("PASS scale, raw, CSV, FFT, LCD")
