"""LCD21 RGB565 inks and 80 x 8 tiles, in firmware order."""

import numpy as np
from PySide6.QtGui import QImage

from palette3 import BACKGROUNDS, FILLS, HEX, NAMES
from palette3 import LABELS as LABELS


def palette(hexes):
    return np.array([list(bytes.fromhex(c)) for c in hexes], dtype="u1") & np.array(
        [248, 252, 248], dtype="u1"
    )


RGB = palette(HEX)
PAPER = palette(c for _, _, c in FILLS)


# Perceptual distance in RGB565 for legacy devices.
def nearest(colors, table):
    delta = colors.astype(np.float32)[..., None, :] - table
    return (
        ((delta * delta) * np.array([0.3, 0.55, 0.15], dtype=np.float32))
        .sum(-1)
        .argmin(-1)
        .astype("u1")
    )


LEGACY = nearest(RGB, RGB[:16])
HEAT = np.array(
    [
        NAMES.index(n)
        for n in (
            "indigo",
            "blue",
            "pool",
            "laser",
            "emerald",
            "spring",
            "lemon",
            "honey",
            "orange",
            "flame",
            "red",
            "white",
        )
    ],
    dtype="u1",
)


def brushes(cells, b, values, clip, result, ctx):
    """Fill a widget's 5x8 attribute cells. The mask remains one bit per pixel."""
    fg = ink(b, values, clip, result)
    name = b.get("background", "auto")
    k = b["kind"]
    if name == "auto":
        name = {
            "text": "navy",
            "button": "pine",
            "result": "grape",
            "table": "navy",
            "seven": "navy",
            "component": "pine",
            "peaks": "navy",
        }.get(k, "dark")
        if k in ("value", "bar", "dial", "ring"):
            name = "grape" if b["x"] else "navy"
    bg = (list(BACKGROUNDS).index(name) - 1) * 64
    cells[:] = bg + fg
    if b.get("color", "auto") != "auto":
        return
    rows, cols = cells.shape
    if k == "fft":
        # A low frequency at the left, Nyquist at the right. Only amplitude controls colour.
        top = np.linspace(len(HEAT) - 2, 1, rows, dtype=int)
        cells[:] = HEAT[top, None] + bg
        if rows >= 5 and cols >= 26:
            cells[-1] = NAMES.index("silver") + bg
    elif k == "waterfall" and ctx.get("falls"):
        data = np.asarray(ctx["falls"][-rows * 8 :])
        spec = np.full((rows * 8, cols * 5), -120.0, dtype=np.float32)
        width = cols * 5 - 2
        spec[-len(data) :, 1:-1] = np.maximum.reduceat(
            data, np.arange(width) * data.shape[1] // width, axis=1
        )
        peaks = spec.reshape(rows, 8, cols, 5).max(axis=(1, 3))
        cells[:] = bg + HEAT[np.clip((peaks + 82) / 7, 0, len(HEAT) - 1).astype(int)]
    elif k == "peaks" and not clip and ctx.get("peaks"):
        for i, col in enumerate(("lemon", "ice", "sky", "lilac", "rose", "lime")[: rows - 1]):
            cells[i + 1] = bg + NAMES.index(col)


def picture_cells(img, extended=True):
    """Quantize a 160x96 RGB image to one brush and one mask per cell."""
    rgb = img.convertToFormat(QImage.Format_RGB888)
    if rgb.width() != 160 or rgb.height() != 96:
        raise ValueError("Размер изображения")
    pixels = (
        np.frombuffer(rgb.constBits(), dtype="u1")
        .reshape(12, 8, 32, 5, 3)
        .transpose(0, 2, 1, 3, 4)
        .reshape(12, 32, 40, 3)
        .astype(np.float32)
    )
    weights = np.array([0.3, 0.55, 0.15], dtype=np.float32)
    light = (pixels * weights).sum(-1)
    bright = light >= np.maximum(50, light.mean(-1, keepdims=True))

    def centroid(mask):
        return (pixels * mask[..., None]).sum(2) / np.maximum(mask.sum(2, keepdims=True), 1)

    i = nearest(centroid(bright), RGB if extended else RGB[:16])
    j = nearest(centroid(~bright), PAPER if extended else PAPER[:1])
    fore = RGB[i][:, :, None, :]
    back = PAPER[j][:, :, None, :]
    mask = (((pixels - fore) ** 2 - (pixels - back) ** 2) * weights).sum(-1) < 0
    mask = mask.reshape(12, 32, 8, 5).transpose(0, 2, 1, 3).reshape(96, 160)
    return encode_mask(mask, i + (j << 6), extended)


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


def encode21(img, inks=None, extended=True):
    mask = np.frombuffer(img.constBits(), dtype="u1", count=15360).reshape(96, 160) >= 95
    if inks is None:
        inks = np.zeros((12, 32), dtype="u1")
    return encode_mask(mask, inks, extended)


def encode_mask(mask, inks, extended):
    if not extended:
        inks = LEGACY[inks & 63]
    blocks = np.empty((24, 96), dtype="u1")
    blocks[:, :80] = (
        np.packbits(mask, axis=1).reshape(12, 8, 2, 10).transpose(0, 2, 1, 3).reshape(24, 80)
    )
    blocks[:, 80:] = inks.reshape(24, 16)
    attributes = inks.repeat(8, 0).repeat(5, 1)
    rgb = RGB[attributes & 63]
    rgb[~mask] = PAPER[attributes[~mask] >> 6]
    return blocks.tobytes(), QImage(rgb.data, 160, 96, 480, QImage.Format_RGB888).copy()
