"""Synthetic USB, source transitions, weak signals and physical key behaviour."""

import base64
import json
import os
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import numpy as np
from dashboard import TEMPLATES, item
from engine import volts
from lcd_wire import tiles
from live22 import MODES
from smart22 import inspect_input, learn

from studio import Link, QApplication, Studio

app = QApplication([])
w = Studio()
w.timer.stop()
w.link = Link("TEST")


def msg(t, **kw):
    w.accept(time.time(), dict(t=t, **kw))


msg(
    "hello",
    proto=1,
    dev="DST-210",
    fw="RusXray 2.2b1",
    caps=["ctl18", "rx17", "lcd20", "lcd21", "panel22"],
)
msg("ack", id=w.link.tx.get_nowait()["id"], ok=True)
d = w.desktop
assert d.multi
shots = os.getenv("PANEL_SHOTS")


def wave(hz):
    t = np.arange(900) / 6000
    data = np.rint(128 + 62 * np.sin(t * 2 * np.pi * hz) + 3 * np.sin(t * 2 * np.pi * 737)).astype(
        "u1"
    )
    data[60] += 20
    return dict(
        src="scope",
        kind="live",
        hz=6000,
        perVolt=1000,
        zero=128,
        cnt=len(t),
        d=base64.b64encode(data).decode(),
    )


for hz in (50, 60):
    m = wave(hz)
    raw = volts(m)
    a, z = inspect_input(m, learn(m), True)
    assert a["background_match"] and a["line_hz"] == hz and a["pulse_samples"]
    assert np.array_equal(volts(m), raw) and np.std(z) < 0.1 * np.std(raw)
    assert abs(z[60]) > 0.012
    assert not inspect_input(dict(m, hz=300000))[0]["cycles_ok"]
    assert not inspect_input(dict(m, range=1), learn(m), True)[0]["background_match"]
    msg("wave", **m)
    w.sync()
    for i in [1, 2, 0]:
        w.inputMode.setCurrentIndex(i)
        assert np.array_equal(w.exportdata[2], raw) and np.array_equal(w.chart.y, raw)


def draw(name):
    d.refresh()
    data, a, k = w.link.lcd.mail.get_nowait()
    assert a == d.live.mode and len(data) == 2304
    commit = json.loads(list(tiles(1, data, None, a, k))[-1][1])
    assert commit["a"] == a and commit["k"] == k
    if shots:
        assert d.canvas.pixmap().save(str(Path(shots) / (name + ".png")))
    return data


for a in MODES:
    msg(
        "state",
        panel=a,
        app="logger" if a == 9 else "test",
        view="scope" if a == 9 else "other",
        run="run",
    )
    d.enabled.setChecked(True)
    if a in (9, 25):
        msg("wave", **dict(wave(50), src="scope" if a == 9 else "fft"))
    if a in (6, 8):
        for i in range(40):
            msg(
                "meter",
                pos=2,
                unit="V",
                count=3300 + round(np.sin(i / 6) * 3),
                dp=3,
                num=True,
                ac="DC",
            )
    if a == 1:
        msg("bytes", h="48656C6C6F210D0A0102")
    if a in (32, 33):
        msg(
            "frame",
            src="bus19",
            proto="CAN",
            baud=500000,
            title="ID 7E8",
            count=77,
            hex="04 41 0C 0F A0",
            info="RPM 1000",
        )
    if a in (22, 23):
        msg(
            "panel",
            mode="rc",
            ok=1,
            step=2,
            busy=0,
            error=0,
            ohm=10000,
            us=1000,
            nf100=10000,
            trace=bytes(np.rint(72 - 72 * np.exp(-np.arange(128) / 24)).astype("u1")).hex(),
        )
    if a == 24:
        msg("panel", mode="generator", on=0, blocked=0, shape=0, hz=1000, duty=50, mv=2000)
    if a == 28:
        msg("panel", mode="power", run=1, dc=4972, pp=110, clip=0, limit=100, target=5000, tol=5)
    if a in (29, 31):
        msg("panel", mode="events", run=1, kind=2, count=4, value=5060, stamp=4455)
    first = draw("panel" + str(a))
    assert d.ticket == -1
    msg("panelkey", k=-1, a=a)
    assert d.live.page == 1
    draw("other" + str(a))
    msg("panelkey", k=-1, a=a)
    if a == 8:
        d.live.last -= 4
        assert "reading" not in d.live.context(None, None)
        assert first != draw("old")
    if a == 9:
        for i, layout in enumerate(TEMPLATES.values()):
            d.publish(layout)
            draw("template" + str(i))
        for kind in ("led", "notice", "component"):
            d.publish([item(kind, 0, 0, 16, 6)])
            draw(kind)
        d.kind.setCurrentIndex(6)
    if a == 24:
        msg("panellocal")
        assert not d.enabled.isChecked()
w.tabs.setCurrentIndex(6)
w.curve = [(100, 0), (1000, -3)]
w.draw()
w.link = None
w.close()
print(
    "PASS panel22 modes, both pages, committed keys, stale data, RAW/CSV, 50/60, pulses and templates"
)
