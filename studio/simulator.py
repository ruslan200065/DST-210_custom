import base64

import numpy as np


def demo(i):
    x = np.arange(1800) * 2 * np.pi / 180 + i * 0.12
    a = np.rint(144 + 72 * np.sin(x) + 10 * np.sin(3 * x + 0.4) + 3 * np.sin(11 * x)).astype("u1")
    yield dict(
        t="wave",
        src="demo",
        hz=180000,
        perVolt=50,
        zero=128,
        cnt=len(a),
        d=base64.b64encode(a).decode(),
    )
    yield dict(
        t="meter",
        pos=1,
        num=True,
        count=int(5000 + 35 * np.sin(i * 0.2) - (570 if i % 50 == 40 else 0)),
        dp=3,
        unit="V",
        ac="DC",
    )
    yield dict(t="bytes", h=f"RX {i:05d}\r\n".encode().hex())
