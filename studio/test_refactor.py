"""Check shared resources without hardware or a running Qt event loop."""

import json
from pathlib import Path

import numpy as np
from engine import decode, frame_spectrum, spectrum, volts
from live22 import MODES as panels
from mcp_api import MODES
from simulator import demo
from transport import Link


def registry():
    source = (Path(__file__).resolve().parents[1] / "src/app/Applications.def").read_text()
    rows = [line[7:-1].split(", ") for line in source.splitlines() if line.startswith("RX_APP(")]
    assert [int(r[0]) for r in rows] == list(range(34))
    assert {int(r[0]) for r in rows if r[-1] == "true"} == set(panels)
    commands = [r[3].strip('"') for r in rows if r[3] != "nullptr"]
    assert len(commands) == len(set(commands))
    assert set(commands) == set(MODES) | {"gen", "set"}


def analysis():
    m = next(demo(0))
    y = volts(m)
    f, a = frame_spectrum(m)
    assert volts(dict(m)) is y and frame_spectrum(dict(m))[1] is a
    assert not any(v.flags.writeable for v in (f, a, y))
    for k, v in [("hz", m["hz"] * 2), ("perVolt", 35), ("zero", 129), ("d", next(demo(3))["d"])]:
        other = dict(m, **{k: v})
        assert frame_spectrum(other)[1] is not a
        expected = (np.frombuffer(decode(other), np.uint8).astype(float) - other["zero"]) / other[
            "perVolt"
        ]
        np.testing.assert_array_equal(expected, volts(other))
        np.testing.assert_array_equal(spectrum(expected, other["hz"]), frame_spectrum(other))
    try:
        frame_spectrum(dict(m, cnt=20))
    except ValueError:
        pass
    else:
        raise AssertionError("Stale frame")


class Port:
    is_open = True
    in_waiting = 100

    def __init__(self):
        self.writes = []
        self.reads = 0

    def read(self, n):
        self.reads += 1
        if self.reads > 1:
            raise OSError("fault")
        return b'{"t":"hello","dev":"DST-210","proto":1,"fw":"RusXray test"}\n'

    def write(self, line):
        self.writes.append(json.loads(line))


def disconnect():
    port = Port()
    link = Link("mock")
    link.tx.put(dict(t="cmd", id=1, do="out", hz=100))
    try:
        link._serve(port)
    except OSError as e:
        assert str(e) == "fault"
    assert [cmd["hz"] for cmd in port.writes] == [100, 0]


if __name__ == "__main__":
    registry()
    analysis()
    disconnect()
    print("PASS firmware/Studio/MCP modes, calibration, FFT cache, shutdown on read fault")
