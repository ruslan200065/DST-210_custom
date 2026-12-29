"""LCD21 RGB565 inks and 80 x 8 tiles, in firmware order."""

import numpy as np
from PySide6.QtGui import QImage

NAMES = [
    "white",
    "mint",
    "cyan",
    "blue",
    "indigo",
    "violet",
    "pink",
    "red",
    "orange",
    "yellow",
    "lime",
    "green",
    "silver",
    "steel",
    "sand",
    "ice",
]
HEX = [
    "ffffff",
    "50efd1",
    "41d8ff",
    "599bff",
    "91a0ff",
    "ce93ff",
    "ff82d5",
    "ff6571",
    "ff934e",
    "ffdb54",
    "b6f456",
    "55ed88",
    "c5d5e9",
    "92a9c5",
    "e1b688",
    "80ffef",
]
LABELS = dict(
    zip(
        ["auto"] + NAMES,
        "Авто Белый Мятный Голубой Синий Индиго Фиолетовый Розовый Красный Оранжевый Жёлтый Лайм Зелёный Серебро Стальной Песочный Ледяной".split(),
    )
)
RGB = np.array([list(bytes.fromhex(c)) for c in HEX], dtype="u1")
RGB &= np.array([248, 252, 248], dtype="u1")


def ink(b, values, clip, result):
    k, key = b["kind"], b["metric"]
    name = b.get("color", "auto")
    if name == "auto":
        name = {
            "probe": "yellow",
            "text": "ice",
            "scope": "mint",
            "trend": "blue",
            "fft": "violet",
            "value": {
                "vpp": "yellow",
                "mean": "cyan",
                "rms": "white",
                "peak": "pink",
                "ac": "orange",
                "min": "silver",
                "max": "lime",
            }.get(key, "white"),
        }.get(k, "silver")
        if k in ("bar", "led", "ring", "dial") and key in values:
            t = (values[key] - b["low"]) / (b["high"] - b["low"])
            name = "red" if t < 0 or t > 1 else "yellow" if t <= 0.1 or t >= 0.9 else "green"
        if k == "result" and result:
            name = {"pass": "green", "mixed": "yellow", "fail": "red", "skipped": "steel"}[
                result["result"]
            ]
    if clip and k in ("bar", "value", "seven", "dial", "ring", "led"):
        name = "red"
    return NAMES.index(name)


def encode21(img, inks=None):
    mask = np.frombuffer(img.constBits(), dtype="u1", count=15360).reshape(96, 160) >= 95
    if inks is None:
        inks = np.zeros((12, 32), dtype="u1")
    blocks = np.empty((24, 96), dtype="u1")
    blocks[:, :80] = (
        np.packbits(mask, axis=1).reshape(12, 8, 2, 10).transpose(0, 2, 1, 3).reshape(24, 80)
    )
    blocks[:, 80:] = inks.reshape(24, 16)
    rgb = RGB[inks].repeat(8, 0).repeat(5, 1)
    rgb[~mask] = [8, 16, 24]
    return blocks.tobytes(), QImage(rgb.data, 160, 96, 480, QImage.Format_RGB888).copy()
