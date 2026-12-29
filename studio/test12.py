import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import base64
import json
import time
from pathlib import Path

import numpy as np
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from simulator import demo
from transport import Link

from studio import Studio

app = QApplication([])
for f in ("segoeui", "segoeuib", "consola"):
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + f + ".ttf")
win = Studio()
win.show()
win.timer.stop()
path = Path("screens")
path.mkdir(exist_ok=True)


def snap(i, name):
    win.tabs.setCurrentIndex(i)
    win.sync()
    for _ in range(3):
        app.processEvents()
    win.grab().save(str(path / (name + ".png")))


win.demo_mode()
for i in range(160):
    m, meter, uart = demo(i)
    x = np.arange(1800) * 2 * np.pi / 1800
    a = (
        130
        + 60 * np.sin(x * (25 + i * 1.7))
        + 25 * np.sin(x * 110)
        + 8 * np.sin(x * (350 - i))
        + np.random.default_rng(i).normal(0, 1.2, len(x))
    )
    m["d"] = base64.b64encode(np.rint(a).astype("u1")).decode()
    win.i = i * 4
    win.accept(1800000000 + i * 0.2, meter)
    win.tabs.setCurrentIndex(5)
    win.accept(1800000000 + i * 0.2, m)
snap(5, "spectrogram")
win.tabs.setCurrentIndex(0)
win.accept(1800000040, next(demo(0)))
win.sync()
win.remember()
win.accept(1800000041, next(demo(8)))
win.sync()
win.chart.marks = [204, 510]
snap(0, "scope")
snap(2, "meter")
win.startout(True)
for _ in range(96):
    win.settle = 0
    win.accept(time.time(), win.demo_packets()[0])
assert len(win.curve) == 32
win.tabs.setCurrentIndex(6)
win.chart.marks = [0, 22]
snap(6, "response")
win.end()
win.reset()
win.link = Link("TEST")


def msg(t, **kw):
    win.accept(time.time(), dict(t=t, **kw))


msg("hello", proto=1, dev="DST-210", fw="RusXray 1.8b1", caps=["ctl18", "rx17"])
cmd = win.link.tx.get_nowait()
assert cmd["do"] == "rx17"
msg("ack", id=cmd["id"], ok=True)
assert win.fast
assert win.link.tx.get_nowait()["do"] == "get"
msg("state", app="logger", view="scope", run="run")
win.tabs.setCurrentIndex(9)
win.status.setText("USB • TEST")
p = win.panel
p.control(0)
cmd = win.link.tx.get_nowait()
assert cmd["op"] == 0
args = dict(
    tb=6,
    r=6,
    dc=1,
    man=0,
    level=128,
    norm=0,
    fall=0,
    trail=1,
    a=75,
    b=225,
    cur=1,
    zero=2048,
    run="run",
)
msg("ctl", id=cmd["id"], **args)
msg("ack", id=cmd["id"], ok=True)
assert p.values()["tb"] == 6
p.fields["man"].setCurrentIndex(1)
p.fields["level"].setValue(141)
msg("ctl", id=cmd["id"], **args)
assert p.values()["level"] == 141
p.control(5)
cmd = win.link.tx.get_nowait()
assert cmd["level"] == 141 and cmd["op"] == 5 and len(json.dumps(cmd, separators=(",", ":"))) < 199
args.update(p.values())
msg("ctl", id=cmd["id"], **args)
msg("ack", id=cmd["id"], ok=True)
assert not p.dirty
p.key("right")
cmd = win.link.tx.get_nowait()
assert cmd["k"] == "right"
p.screen()
assert win.link.tx.get_nowait()["do"] == "screen"
for y in range(240):
    x = np.arange(320)
    row = np.where((x % 30 == 10) | (y % 25 == 20), 0x2125, 0x0883)
    row[(x == 85) | (x == 235)] = 0xFBE0
    row[np.abs(110 + 56 * np.sin(x / 22) + 8 * np.cos(3 * x / 22) - y) < 1.4] = 0x47B7
    starts = np.r_[0, np.flatnonzero(np.diff(row)) + 1, 320]
    b = bytearray()
    for a, z in zip(starts[:-1], starts[1:]):
        b.extend([z - a - 1, int(row[a]) >> 8, int(row[a]) & 255])
    msg("screen", w=320, h=240, y=y, d=base64.b64encode(b).decode())
assert p.image.width() == 320 and not p.busy and p.image.pixelColor(85, 30).red() > 240
p.stamp.setText("Тестовый поток LCD    •    RGB565    /    320 × 240")
p.refresh()
snap(9, "remote")
for op in range(1, 5):
    p.control(op)
    assert win.link.tx.get_nowait()["op"] == op
msg("state", app="menu")
p.refresh()
assert not p.box.isEnabled()
win.link = None
win.close()
print(
    "PASS handshake, LCD RGB565, keys, settings read, edit conflict, acknowledgement, scope commands"
)
