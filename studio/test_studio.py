import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import base64
import json
import tempfile
import time
import zlib
from unittest.mock import patch

from engine import Capture, decode, spectrum, volts
from PySide6.QtWidgets import QApplication, QFileDialog
from simulator import demo
from transport import trusted

from studio import Studio

hello = dict(t="hello", proto=1, dev="DST-210", fw="RusXray 1.6b1")
wave, meter, uart = demo(0)
f, a = spectrum(volts(wave), wave["hz"])
assert f[a.argmax()] == 1000 and abs(a.max() - 1.44) < 0.01
assert not trusted(dict(hello, dev="DSO-510"))


class Port:
    def __init__(self):
        self.raw = b"bad\n" + b"".join(
            json.dumps(m).encode() + b"\r\n" for m in (wave, hello, wave, meter, uart)
        )
        self.out = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    @property
    def in_waiting(self):
        return 13

    def read(self, n):
        b, self.raw = self.raw[:n], self.raw[n:]
        if not b:
            time.sleep(0.002)
        return b

    def write(self, b):
        self.out.append(json.loads(b))


app = QApplication([])
win = Studio()
port = Port()
with patch("serial.Serial", return_value=port):
    win.port.setCurrentText("SIM")
    win.connect_port()
    time.sleep(0.15)
    win.tick()
    assert win.ready and len(win.frames) == 1 and win.link.bad == 1 and win.nbytes > 0
    win.pull()
    time.sleep(0.08)
    assert port.out[-1]["do"] == "capture"
    raw = bytes(range(256)) * 250
    meta = dict(wave, t="capture", cap=8, cnt=len(raw))
    del meta["d"]
    win.accept(time.time(), meta)
    for at in range(0, len(raw), 1536):
        b = raw[at : at + 1536]
        m = dict(
            t="capdata", cap=8, at=at, d=base64.b64encode(b).decode(), cnt=len(b), crc=zlib.crc32(b)
        )
        win.accept(time.time(), m)
    assert decode(win.frames[-1][1]) == raw
    try:
        Capture(meta).add(dict(m, at=0, crc=0))
    except ValueError:
        pass
    else:
        raise AssertionError()
    win.end()
win.demo_mode()
win.watch.setChecked(True)
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "demo.jsonl")
    with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "")):
        win.record()
        for i in range(60):
            for m in demo(i):
                win.accept(time.time(), m)
        win.record()
    with patch.object(QFileDialog, "getOpenFileName", return_value=(path, "")):
        win.load()
    assert len(win.frames) == len(win.points) == 60 and win.bad == 0
    assert "ВНЕ ДОПУСКА" in win.logs[1].toPlainText() and "Норма" in win.logs[1].toPlainText()
    win.pause.setChecked(True)
    win.slider.setValue(2)
    assert win.frozen is win.frames[2]
    for i in range(5):
        win.tabs.setCurrentIndex(i)
        with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "")):
            win.export()
        assert os.path.getsize(path) > 0
win.close()
print(
    "PASS USB fragmentation, handshake, CRC, 64000 samples, FFT, recording, alarms, history and 5 exports"
)
