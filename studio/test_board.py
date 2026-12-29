"""Journal rules, sample validation and simulated operator workflow."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import json
import time
from pathlib import Path

from board import Journal, meter_v

from studio import QApplication, QFontDatabase, Studio


def reject(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except ValueError:
        return
    raise AssertionError("Expected validation failure")


j = Journal("demo", "Тест", "Сбой", "GND", None)
reject(j.plan, "TP1", "Проверка", "dc_v", 2, 1)
reject(j.plan, "TP1", "Проверка", "dc_v", 0, float("nan"))
j.plan("TP1", "Вход", "dc_v", 4.75, 5.25)
reject(j.plan, "TP2", "Вход", "dc_v", 0, 1)
j.stage = "sampling"
j.record([4.7, 5, 5, 5, 5.1], [])
assert j.steps[-1]["result"] == "mixed"
reject(j.plan, "TP2", "Проверка", "peak_hz", 10, 100, reference=1)
j.plan("TP2", "Проверка", "dc_v", 4, 6, reference=1, delta_min=-0.1, delta_max=0.1)
j.stage = "sampling"
j.record([4.6] * 5, [])
assert j.steps[-1]["result"] == "fail"
j.plan("TP3", "Проверка", "dc_v", 1, 2)
j.skip()
reject(j.finish, [dict(steps=[3], cause="Проблема", verify="Повторить")])
j.finish([])
assert "Пропуск" in j.report()
reject(j.plan, "TP4", "Тест", "dc_v", 0, 1)
v = dict(pos=2, unit="V", ac="DC", count=3300, num=True, dp=3)
assert meter_v(v) == meter_v(dict(v, unit="mV", dp=0)) == 3.3
for diff in [dict(ac="AC"), dict(pos=5), dict(num=False), dict(unit="A")]:
    reject(meter_v, dict(v, **diff))

app = QApplication([])
for f in ("segoeui", "segoeuib", "consola"):
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + f + ".ttf")
w = Studio()
w.show()
w.timer.stop()
panel = w.board
panel.open_panel()
panel.demo.click()
app.processEvents()


def shot(name):
    for _ in range(3):
        app.processEvents()
    if os.getenv("BOARD_SHOTS"):
        path = Path(os.environ["BOARD_SHOTS"])
        assert panel.grab().save(str(path / (name + ".png")))
        if panel.j.stage == "complete":
            (path / "demo-report.txt").write_text(panel.j.report(), encoding="utf8")
            (path / "demo-report.json").write_text(
                json.dumps(panel.j.snapshot(), ensure_ascii=False, indent=2), encoding="utf8"
            )


for n in range(3):
    assert panel.j.stage == "waiting"
    if n == 2:
        shot("board-step")
    panel.confirm.click()
    assert panel.j.stage == "sampling"
    panel.since = time.time() - 1
    for i in range(5):
        w.i += 4
        for m in w.demo_packets():
            w.accept(time.time() - 0.9 + i * 0.1, m)
    assert len(panel.j.steps) == n + 1
assert panel.j.stage == "complete"
assert [r["result"] for r in panel.j.steps] == ["pass", "fail", "fail"]
assert len(panel.j.causes) == 2
shot("board-report")
panel.erase()
panel.example()
panel.confirm.click()
panel.deadline = time.monotonic() - 1
panel.timeout()
assert panel.j.stage == "retry"
panel.skip.click()
assert panel.j.steps[0]["result"] == "skipped"
panel.skip.click()
panel.confirm.click()
panel.since = time.time() - 1
m = w.demo_packets()[0]
import base64

m.update(d=base64.b64encode(bytes(m["cnt"])).decode())
w.accept(time.time(), m)
assert panel.j.stage == "retry" and not panel.values
w.end()
assert panel.j.stage == "interrupted" and len(panel.j.steps) == 2
w.close()
print(
    "PASS journal, mixed readings, delta limits, skipped evidence, wrong units, clipping, timeout, demo wizard and report"
)
