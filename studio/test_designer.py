"""Offline tests of the exact 1-bit payload, drafts and board bindings."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import json
from types import SimpleNamespace

import numpy as np

from dashboard import METRICS, TEMPLATES, item, render, validate
from lcd_panel import encode
from pixel17 import GLYPHS, write
from studio import QApplication, Studio, demo

app = QApplication([])
w = Studio()
w.timer.stop()
w.demo_mode()
d = w.desktop
m = next(demo(0))
d.feed(1, m)
hist = {key: np.linspace(0, 1, 80) for key in METRICS}


def payload(items, probe=None, result=None):
    raw, img = encode(render(validate(items), m, hist, result, probe))
    assert len(raw) == 1920 and any(raw)
    return raw


def invalid(items):
    try:
        d.publish(items)
    except ValueError:
        return
    raise AssertionError("Invalid draft accepted")


for ch in "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
    assert ch in GLYPHS
    buf = np.zeros((14, 24), dtype="u1")
    write(buf, 0, 0, ch + ch, 2)
    assert not buf[:, 10:12].any() and not buf[:, 22:24].any()
    assert set(np.unique(buf)) == {0, 255}
for template in TEMPLATES.values():
    payload(json.loads(json.dumps(template)))
for metric in METRICS:
    for k in ("value", "bar", "trend"):
        payload([item(k, 0, 0, 8, 4, metric=metric)])
probe = [item("probe", 0, 0, 16, 3)]
assert payload(probe, "GND: TP0 ЩУП: TP1") != payload(probe, "GND: TP0 ЩУП: TP2")
assert payload(probe, "x" * 80) == payload(probe, "СВЕРЬТЕ ТОЧКИ В STUDIO")
res = [item("result", 0, 0, 12, 2)]
for kind in ["mixed", "skipped", "pass", "fail"]:
    payload(res, result=dict(step=32, result=kind, value=1.2, unit="В п-п"))
d.publish(TEMPLATES["Два графика"])
prior = d.layout_data()
for widgets in [
    [],
    probe + probe,
    probe * 11,
    [item("value", -1, 0, 16, 3)],
    [item("bar", 0, 0, 8, 4, low=5, high=0)],
    [item("text", 0, 0, 3, 1, text="СЛИШКОМ ДЛИННО")],
    [dict(kind="script")],
    [dict(kind="probe", text="x" * 81)],
    [dict(kind="text", text="<svg>", onload="x")],
]:
    invalid(widgets)
    assert d.layout_data() == prior
d.open_editor()
app.processEvents()
e = d.editor
e.replace(TEMPLATES["Новый экран"])
e.add()
assert len(e.draft) == 2
e.inputs["w"].setValue(16)
e.inputs["text"].setText("ПРОВЕРКА")
assert e.commit()
e.inputs["color"].setCurrentIndex(e.inputs["color"].findData("laser"))
e.inputs["background"].setCurrentIndex(e.inputs["background"].findData("navy"))
assert e.commit()
assert e.draft[1]["color"] == "laser"
e.move_history(False)
assert e.draft[1]["color"] == "auto"
e.move_history(True)
assert e.draft[1]["background"] == "navy"
e.apply()
assert d.layout_data()["widgets"][1]["text"] == "ПРОВЕРКА"
assert d.undo() == prior
w.board.j = SimpleNamespace(
    current=dict(mode="scope", point="TP3"), stage="waiting", info={"ground": "TP0"}, steps=[]
)
w.board.owner = w.bridge.session
assert d.probe() == "GND: TP0  ЩУП: TP3"
w.board.j.stage = "ready"
assert d.probe() is None
w.board.j = None
w.end()
assert not d.previous and d.editor is None
w.close()
print("PASS pixel font, templates, bounds, collisions, live probe, evidence, editor and rollback")
