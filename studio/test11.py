import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import subprocess
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np
from analysis11 import Trap, logic
from engine import Capture, decode
from PySide6.QtWidgets import QApplication, QFileDialog
from simulator import demo
from wire import Wire

from studio import Studio


def vectors():
    body = (Path(__file__).resolve().parents[1] / "src/app/ScopePacket.inc").read_text(
        encoding="utf8"
    )
    Path("fixture.cpp").write_text(
        r"""
#include <cstdint>
#include <cstdio>
uint32_t rxSeq,g_rate=960000,g_len=64000,g_capId=42;
bool g_dc=true;
uint8_t g_out[3072];
uint8_t at(uint32_t i){return i%256;}
uint32_t millis(){return 9876;}
namespace Frontend {int range(){return 6;}int countsPerVolt(){return 410;}int zeroCounts(){return 2048;}}
namespace Lab {int frequency(){return 1000;}}
FILE *out;
namespace Link {void block(const uint8_t*b,int n){fwrite(b,1,n,out);}}
"""
        + body
        + """
int main(){
 out=fopen("vectors.bin","wb");
 for(int i=0;i<64000;i+=2048)packet(i,i+2048<=64000?2048:64000-i,true);
 g_len=1800;packet(0,1800,false);fclose(out);
}
"""
    )
    subprocess.run(["g++", "-std=c++17", "fixture.cpp", "-o", "fixture.exe"], check=True)
    subprocess.run([str(Path("fixture.exe").resolve())], check=True)


if Path("../src/app/Scope.cpp").exists():
    vectors()
raw = Path("vectors.bin").read_bytes()
w = Wire()
stream = b'{"t":"tick","lost":0}\n' + raw + b'{"t":"tick","lost":1}\n'
capt = Capture(dict(t="capture", cap=42, cnt=64000))
packets = []
for i in range(0, len(stream), 13):
    packets.extend(w.feed(stream[i : i + 13]))
assert len(packets) == 35 and w.bad == w.gaps == 0
for m in packets[1:-2]:
    res = capt.add(m)
assert decode(res) == bytes(range(256)) * 250
assert packets[-2]["gen"] == 1000 and packets[-2]["perVolt"] == 25.625
live = raw[-1840:]
corrupt = bytearray(live)
corrupt[60] ^= 1
w = Wire()
assert list(w.feed(corrupt + live)) == [packets[-2]] and w.bad > 0
start = time.perf_counter()
for _ in range(4000):
    list(w.feed(live))
print("PC parser only MB/s", round(len(live) * 4000 / 1e6 / (time.perf_counter() - start), 2))
bits = [1, 1] + [0] + [int(i) for i in "10100101"] + [1, 1, 1]
assert "0xA5" in logic(np.repeat(bits, 12), 115200 * 12, 0, 115200, False)
assert "HIGH" in logic(np.tile([0, 1], 50), 10000, 2, 0, False)
nec = [(1, 1000), (0, 9000), (1, 4500)]
for b in [4, 251, 0x42, 0xBD]:
    for i in range(8):
        nec.extend([(0, 560), (1, 1690 if b >> i & 1 else 560)])
nec.extend([(0, 560), (1, 500)])
assert "42" in logic(np.concatenate([np.full(d // 10, b) for b, d in nec]), 100000, 1, 0, False)
app = QApplication([])
win = Studio()
win.demo_mode()
win.show()
win.startout(True)
for _ in range(96):
    win.settle = 0
    win.accept(time.time(), win.demo_packets()[0])
assert len(win.curve) == 32 and not win.driving and abs(win.curve[-1][1] + 13.36) < 0.2
win.sync()
win.remember()
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "trigger.jsonl"
    trap = Trap(path, -2, 2)
    for i in range(61):
        trap.step(i, win.demo_packets()[0] if i != 40 else dict(next(demo(i)), zero=0))
    assert len(path.read_text().splitlines()) == 42 and trap.file.closed
    for i in range(9):
        win.tabs.setCurrentIndex(i)
        win.grab()
        if i == 7:
            win.unpack()
        if i == 8:
            for j in (1, 2):
                win.profile.setCurrentIndex(j)
                win.diagnose()
                assert "Проверено" in win.diag.toPlainText()
        with patch.object(
            QFileDialog, "getSaveFileName", return_value=(str(Path(d) / "out.txt"), "")
        ):
            win.export()
win.close()
print(
    "PASS C++ RX17 -> Python, corrupt CRC, mixed JSON, UART 115200, NEC, PWM, Bode, fault window, GUI"
)
