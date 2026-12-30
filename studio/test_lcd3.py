"""Feed every LCD30 brush through native firmware, verify bursts and legacy fallback."""

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from color21 import LEGACY, NAMES, PAPER, RGB, encode21, picture_cells
from dashboard import TEMPLATES, item, render, validate
from engine import volts
from lcd_wire import Uploader
from measure3 import interval, spectrum_report
from pixel17 import bitmap
from simulator import demo
from test_color21 import code, expected, packets, root


def run_checks():
    assert len(set(NAMES)) == len(set(map(tuple, RGB))) == 64
    assert len(set(map(tuple, PAPER))) == 4
    assert list(LEGACY[:16]) == list(range(16))
    mask = np.indices((96, 160)).sum(0) % 2
    inks = np.arange(384, dtype=np.uint16).astype("u1").reshape(12, 32)
    image = bitmap((mask * 255).astype("u1"))
    raw, pic = encode21(image, inks)
    assert len(raw) == 2304
    assert picture_cells(pic)[0] == raw
    downgraded, old = encode21(image, inks, False)
    mapped = np.frombuffer(downgraded, dtype="u1").reshape(24, 96)[:, 80:]
    assert mapped.max() == 15 and np.array_equal(mapped, LEGACY[inks.reshape(24, 16) & 63])
    src = next(demo(0))
    date = interval(src, 5, 12)
    assert date["samples"] == 8 and date["max_v"] == volts(src)[5:13].max()
    assert spectrum_report(src, 3)["peaks"][0]["hz"] == 1000
    assert date["delta_s"] == 7 / src["hz"]
    try:
        interval(src, 1, src["cnt"])
    except ValueError:
        pass
    else:
        raise AssertionError
    try:
        validate([item("text", 0, 0, 16, 2, text="ФОН", background="purpleXXX")])
    except ValueError:
        pass
    else:
        raise AssertionError
    inks[:] = 0
    peaks = render(validate(TEMPLATES["Пики спектра"]), src, {}, inks=inks)
    data, preview = encode21(peaks, inks)
    assert len(set(inks.ravel())) >= 10
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "test.cpp"
        path.write_text(code, encoding="utf8")
        exe = path.with_suffix(".exe")
        subprocess.run(
            ["g++", "-std=c++17", "-I", str(root), str(path), "-o", str(exe)], check=True
        )
        for payload, picture in [(raw, pic), (downgraded, old), (data, preview)]:
            actual = (
                subprocess.check_output([str(exe)], input=b"".join(packets(1, payload)))
                .decode()
                .splitlines()
            )
            assert actual[-1] == expected(picture)
    u = Uploader()
    u.handshake(["lcd30"])
    u.offer(raw)
    for i in range(12):
        batch = u.poll()
        assert 0 < len(batch) <= 400
        cmds = [json.loads(line) for line in batch.splitlines()]
        assert [x["p"] for x in cmds] == [22 + 2 * i, 23 + 2 * i]
        for cmd in reversed(cmds):
            assert not u.poll()
            assert u.accept(dict(t="ack", id=cmd["id"], ok=True))
    commit = json.loads(u.poll())
    assert commit["p"] == 46 and not u.completed
    u.accept(dict(t="ack", id=commit["id"], ok=True))
    assert u.completed == 1 and u.tiles == 24 and u.elapsed_ms is not None
    u.offer(downgraded)
    parts = [json.loads(line) for line in u.poll().splitlines()]
    u.accept(dict(t="ack", id=parts[0]["id"], ok=True))
    u.deadline = 0
    assert not u.poll() and u.window == 1 and u.base is None and u.failed == 1
    u.offer(raw)
    assert json.loads(u.poll())["p"] == 22
    u.accept(dict(t="ack", id=parts[-1]["id"], ok=True))
    assert u.poll() is None
    u.accept(dict(t="ack", id=u.waiting, ok=False))
    assert u.failed == 2
    u.handshake(["lcd21"])
    u.offer(downgraded)
    assert json.loads(u.poll())["p"] == 22
    print(
        "PASS 64 RGB565 inks x 4 fills, C++ exact pixels, legacy 16, image, peaks, ACK pairs, loss and recovery"
    )


if __name__ == "__main__":
    run_checks()
