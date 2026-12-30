"""Small raster widgets. All values are supplied by the active source."""

import numpy as np

from pixel17 import GLYPHS, write

EXTRA = dict(
    dial="Стрелка",
    ring="Кольцо",
    led="Светодиод",
    table="Таблица",
    waterfall="Водопад",
    peaks="Пики FFT",
    component="Компонент",
    button="Кнопка OK",
    seven="Семь сегментов",
    notice="Предупреждение",
    scroll="Лента",
)


def clean(s):
    return "".join(c if c in "мкц" else c.upper() if c.upper() in GLYPHS else "?" for c in str(s))


def digits(box, text):
    h, w = box.shape
    scale = min((h - 2) // 9, w // max(1, len(text) * 6))
    if scale < 1 or any(c not in "0123456789.-" for c in text):
        return False
    x = (w - (len(text) * 6 - 1) * scale) // 2
    y = (h - 9 * scale) // 2
    for c in text:
        seg = {
            "0": "abcdef",
            "1": "bc",
            "2": "abdeg",
            "3": "abcdg",
            "4": "bcfg",
            "5": "acdfg",
            "6": "acdefg",
            "7": "abc",
            "8": "abcdefg",
            "9": "abcdfg",
            "-": "g",
            ".": "p",
        }[c]
        for k, u, v, a, b in [
            ("a", 1, 0, 3, 1),
            ("g", 1, 4, 3, 1),
            ("d", 1, 8, 3, 1),
            ("b", 4, 1, 1, 3),
            ("c", 4, 5, 1, 3),
            ("f", 0, 1, 1, 3),
            ("e", 0, 5, 1, 3),
            ("p", 2, 8, 1, 1),
        ]:
            if k in seg:
                box[y + v * scale : y + (v + b) * scale, x + u * scale : x + (u + a) * scale] = 255
        x += 6 * scale
    return True


def paint(box, b, v, unit, ctx, history, graph):
    h, w = box.shape
    k = b["kind"]

    def label(y, s):
        s = clean(s)
        if len(s) * 6 > w:
            s = s[: max(0, w // 6 - 1)] + "?"
        write(box, (w - len(s) * 6 + 1) // 2, y, s)

    def line(x, y, u, r):
        n = int(max(abs(x - u), abs(y - r))) + 1
        box[
            np.clip(np.rint(np.linspace(y, r, n)).astype(int), 0, h - 1),
            np.clip(np.rint(np.linspace(x, u, n)).astype(int), 0, w - 1),
        ] = 255

    if k == "table":
        for i, s in enumerate(ctx.get("lines") or ["НЕТ ДАННЫХ"]):
            if i * 10 + 8 > h:
                break
            label(i * 10 + 1, s)
    elif k in ("notice", "button"):
        label(
            (h - 7) // 2,
            (
                "OK • СМЕНА СТРАНИЦЫ"
                if k == "button"
                else b["text"] or ctx.get("note") or "НЕТ ДАННЫХ"
            ),
        )
        if k == "button":
            box[[0, -1]] = 255
            box[:, [0, -1]] = 255
        else:
            box[:] = 255 - box
    elif k == "component":
        x, y = w // 2, h // 2
        line(1, y, x - 17, y)
        line(x + 17, y, w - 2, y)
        if b["text"].upper() != "C":
            for j in (-5, 5):
                line(x - 17, y + j, x + 1, y + j)
            for i in (-17, 1):
                line(x + i, y - 5, x + i, y + 5)
            line(x + 1, y, x + 6, y)
        else:
            line(x - 17, y, x + 6, y)
        if b["text"].upper() != "R":
            for i in (6, 11):
                line(x + i, y - 7, x + i, y + 7)
            line(x + 11, y, x + 17, y)
        else:
            line(x + 6, y, x + 17, y)
    elif k == "peaks":
        peaks = ctx.get("peaks")
        if ctx.get("clipped"):
            return label((h - 7) // 2, "ПЕРЕГРУЗКА АЦП")
        if not peaks:
            return label((h - 7) // 2, "НЕТ ПИКОВ FFT")
        label(0, "ПИКИ FFT   ГЦ  /  В")
        for i, p in enumerate(peaks[: h // 8 - 1]):
            label(8 * (i + 1), f"{i + 1} {p['hz']:9.5g}   {p['peak_v']:8.4g}")
    elif k == "waterfall":
        data = ctx.get("falls")
        if not data:
            return label((h - 7) // 2, "НЕТ FFT")
        a = np.array(data[-h:])
        z = np.maximum.reduceat(a, np.arange(w) * a.shape[1] // w, axis=1)
        # Ordered dither keeps weak bands visible without moving diagonal stripes.
        yy, xx = np.indices(z.shape)
        pattern = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
        box[-len(a) :] = 255 * (z > -80 + pattern[(yy - len(a)) % 4, xx % 4] * 4)
    elif k == "scroll":
        z = ctx.get("trace")
        if z is None:
            z = history.get(b["metric"], [])
        if len(z):
            graph(box, np.asarray(z), False)
        else:
            label((h - 7) // 2, "НЕТ ДАННЫХ")
    elif v is None:
        label((h - 7) // 2, "—")
    elif k == "seven":
        label(0, (b["text"] or ctx.get("label", "")) + " " + unit)
        if not digits(box[9:], f"{v:.5g}"):
            label((h + 2) // 2, f"{v:.5g}")
    else:
        t = np.clip((v - b["low"]) / (b["high"] - b["low"]), 0, 1)
        x = w // 2
        y = (h - 9) // 2
        r = min(x - 2, y - 1)
        if k == "led":
            yy, xx = np.indices((h - 9, w))
            box[: h - 9][(xx - x) ** 2 + (yy - y) ** 2 <= r * r] = 255
        elif k == "ring":
            a = np.linspace(0, 2 * np.pi * t, 150) - np.pi / 2
            for radius in (r, r - 1):
                box[
                    np.rint(y + radius * np.sin(a)).astype(int),
                    np.rint(x + radius * np.cos(a)).astype(int),
                ] = 255
        else:
            y = h - 11
            r = min(x - 2, y - 1)
            for a in np.linspace(0, np.pi, 13):
                line(
                    x + r * np.cos(a),
                    y - r * np.sin(a),
                    x + (r - 2) * np.cos(a),
                    y - (r - 2) * np.sin(a),
                )
            line(x, y, x - r * np.cos(np.pi * t), y - r * np.sin(np.pi * t))
        label(h - 8, f"{v:.4g} {unit}")
