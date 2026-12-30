"""Declarative layouts. Coordinates are cells of 10x8 pixels. No scripts or file access."""

import math
import textwrap

import numpy as np

from color21 import LABELS, brushes
from engine import decode, frame_spectrum, volts
from measure3 import spectrum_report
from palette3 import BACKGROUNDS
from pixel17 import GLYPHS, bitmap, write
from widgets22 import EXTRA, paint

TYPES = {
    "text": "Подпись",
    "value": "Показание",
    "scope": "Осциллограмма",
    "fft": "Спектр FFT",
    "trend": "История",
    "bar": "Допуск",
    "probe": "Щупы",
    "result": "Итог шага",
}
METRICS = {
    "vpp": "Размах",
    "rms": "СКЗ",
    "mean": "Среднее",
    "ac": "СКЗ AC",
    "peak": "Пик FFT",
    "min": "Минимум",
    "max": "Максимум",
}
TYPES.update(EXTRA)
METRICS["reading"] = "Показание"
FIELDS = dict(
    background="auto", color="auto", x=0, y=0, w=16, h=2, text="", metric="vpp", low=0, high=5
)


def item(kind, x, y, w, h, **kwargs):
    return dict(FIELDS, kind=kind, x=x, y=y, w=w, h=h, **kwargs)


def lines(s, width):
    return textwrap.wrap(s, width=width, break_long_words=False, break_on_hyphens=False)


def validate(items):
    if not isinstance(items, list) or not 1 <= len(items) <= 10:
        raise ValueError("Нужно от 1 до 10 блоков")
    out = []
    used = set()
    for i, raw in enumerate(items, 1):

        def require(ok, msg):
            if not ok:
                raise ValueError(f"Блок {i} • {msg}")

        require(
            isinstance(raw, dict) and set(raw) <= set(FIELDS) | {"kind"}, "Неизвестные параметры"
        )
        b = {**FIELDS, **raw}
        k = b.get("kind")
        require(type(b["background"]) is str and b["background"] in BACKGROUNDS, "Неизвестный фон")
        require(type(b["color"]) is str and b["color"] in LABELS, "Неизвестный цвет")
        require(
            type(k) is str and type(b["metric"]) is str and k in TYPES and b["metric"] in METRICS,
            "Неверный тип или величина",
        )
        x, y, w, h = [b[m] for m in "xywh"]
        require(
            all(type(v) is int for v in (x, y, w, h))
            and min(w, h) > 0
            and x >= 0
            and y >= 0
            and x + w <= 16
            and y + h <= 12,
            "За пределами поля 16 × 12",
        )
        cells = {(u, v) for u in range(x, x + w) for v in range(y, y + h)}
        require(not used.intersection(cells), "Пересечение блоков")
        used.update(cells)
        s = b["text"]
        require(
            type(s) is str and len(s) <= 100 and all(c in GLYPHS for c in s.upper()),
            "Нужны русские или латинские буквы, цифры и простые знаки",
        )
        require(
            all(
                type(b[key]) in (int, float) and abs(b[key]) <= 1e9 and math.isfinite(b[key])
                for key in ("low", "high")
            ),
            "Неверные границы",
        )
        if k in EXTRA:
            require(
                w >= 6
                and h >= 2
                and (h >= 4 or k not in ("dial", "ring", "led", "seven", "component")),
                "Проверьте размер блока",
            )
            if k in ("dial", "ring", "led"):
                require(b["low"] < b["high"], "Нужен диапазон")
            if k == "peaks":
                require(w == 16 and h >= 3, "Пикам FFT нужна полная ширина и не менее 3 строк")
            if k == "component":
                require(s.upper() in ("", "R", "C", "RC"), "Компонент R, C или RC")
            if k == "button":
                require(w >= 12 and not s, "Кнопка OK меняет страницу, ширина от 12")
            if k == "notice":
                require(len(s) * 6 <= w * 10 - 2, "Сократите предупреждение")
        elif k == "probe" and not s:
            require(w == 16 and h >= 2, "Подсказке из журнала нужен блок 16 × 2 или выше")
        elif k in ("text", "probe"):
            rows = lines(s.upper(), (w * 10 - 2) // 6)
            require(
                rows and all(len(r) * 6 <= w * 10 - 2 for r in rows) and 9 * len(rows) - 2 <= 8 * h,
                "Текст не помещается. Сократите его или увеличьте блок",
            )
        elif k in ("scope", "trend", "fft"):
            require(w >= 4 and h >= 2, "Минимум 4 × 2")
        elif k == "result":
            require(w >= 12 and h >= 2, "Минимум 12 × 2")
        else:
            require(w >= 8 and h >= 3, "Минимум 8 × 3")
            require(
                len((s or METRICS[b["metric"]]).upper()) * 6 <= w * 10 - 2,
                "Слишком длинная подпись",
            )
            if k == "bar":
                require(
                    b["low"] < b["high"] and h >= 4,
                    "Нужны высота от 4 и нижняя граница меньше верхней",
                )
        out.append(b)
    return out


def measure(m):
    y = volts(m)
    f, a = frame_spectrum(m)
    k = int(a.argmax())
    raw = decode(m)
    return (
        dict(
            vpp=float(np.ptp(y)),
            mean=float(y.mean()),
            rms=float(np.sqrt(np.mean(y * y))),
            ac=float(y.std()),
            peak=float(f[k]) if a[k] > 1e-8 else 0,
            min=float(y.min()),
            max=float(y.max()),
        ),
        y,
        20 * np.log10(np.maximum(a[1:], 1e-6)),
        min(raw) <= 1 or max(raw) >= 254,
    )


def number(v, key, capacity):
    if key == "peak":
        if not v:
            return "—"
        factor, unit = (1e-6, "МГц") if v >= 1e6 else (1e-3, "кГц") if v >= 1e3 else (1, "Гц")
    else:
        factor, unit = (1000, "мВ") if 0 < abs(v) < 0.1 else (1, "В")
    for digits in [4, 3, 2, 1]:
        t = f"{v * factor:.{digits}g} " + unit
        if len(t) <= capacity:
            return t
    return "—"


def graph(img, z, fft, step=0):
    if not len(z):
        return
    h, w = img.shape
    hi, lo = float(np.max(z)), float(np.min(z))
    if step and hi - lo < 16 * step:
        mid = round((hi + lo) / (2 * step)) * step
        hi, lo = mid + 8 * step, mid - 8 * step
    elif hi - lo < 1e-9:
        hi += 0.5
        lo -= 0.5
    if fft:
        lo = hi - 65
    img[1 :: max(5, h // 3), 2::12] = 255
    pts = np.clip(np.rint(1 + (hi - z) * (h - 3) / (hi - lo)), 1, h - 2).astype(int)
    # Preserve the min and max in every column, even for one-sample spikes.
    idx = np.arange(w) * len(z) // w
    low = np.minimum.reduceat(pts, idx)
    high = np.maximum.reduceat(pts, idx)
    if fft:
        high[:] = h - 2
    else:
        previous = pts[np.maximum(idx[:-1], idx[1:] - 1)]
        low[1:] = np.minimum(low[1:], previous)
        high[1:] = np.maximum(high[1:], previous)
    rows = np.arange(h)[:, None]
    img[(rows >= low) & (rows <= high)] = 255


def render(items, m, history, result=None, probe=None, inks=None, measured=None, ctx=None):
    vals, wave, fft, clip = measured if measured is not None else measure(m)
    ctx = ctx or {}
    if len(wave) and any(b["kind"] == "peaks" for b in items):
        ctx = dict(ctx, peaks=spectrum_report(m, 6)["peaks"], clipped=clip)
    vals = dict(vals)
    if ctx.get("reading") is not None:
        vals["reading"] = ctx["reading"]
    elif "vpp" in vals:
        vals["reading"] = vals["vpp"]
    img = np.zeros((96, 160), dtype="u1")
    for b in items:
        x, y, w, h = b["x"] * 10, b["y"] * 8, b["w"] * 10, b["h"] * 8
        k, key, s = b["kind"], b["metric"], b["text"].upper()
        if inks is not None:
            brushes(inks[y // 8 : (y + h) // 8, x // 5 : (x + w) // 5], b, vals, clip, result, ctx)
        box = img[y : y + h, x + 1 : x + w - 1]
        width = w - 2

        def center(row, txt, scale=1):
            write(box, (width - (len(txt) * 6 - 1) * scale) // 2, row, txt, scale)

        if k in EXTRA:
            unit = ctx.get("unit", "В") if key == "reading" else "Гц" if key == "peak" else "В"
            if clip and k in ("dial", "ring", "led", "seven"):
                center((h - 7) // 2, "ПЕРЕГР.")
            else:
                paint(box, b, vals.get(key), unit, ctx, history, graph)
        elif k in ("scope", "fft", "trend"):
            if k != "trend" and not len(wave):
                center((h - 7) // 2, "—")
                continue
            z = wave if k == "scope" else fft if k == "fft" else np.array(history.get(key, []))
            step = 1 / m["perVolt"] if k == "scope" else 0
            if h >= 40 and w >= 130:
                graph(box[:-11], z, k == "fft", step)
                caption = (
                    f"0 - {m['hz'] / 2000:.4g} кГц"
                    if k == "fft"
                    else f"{len(z)} ТОЧЕК"
                    if k == "trend"
                    else f"{len(wave) * 1000 / m['hz']:.4g} мс"
                )
                center(h - 9, caption)
            else:
                graph(box, z, k == "fft", step)
        elif k in ("probe", "text"):
            if k == "probe" and not s:
                s = probe.upper() if probe else "НЕТ АКТИВНОГО ШАГА"
                parts = lines(s, width // 6)
                if (
                    not all(c in GLYPHS for c in s)
                    or any(len(r) * 6 > width for r in parts)
                    or len(parts) * 9 - 2 > h
                ):
                    s = "СВЕРЬТЕ ТОЧКИ В STUDIO"
            rows = lines(s, width // 6)
            size = 2 if h >= 16 and len(rows) == 1 and len(rows[0]) * 12 <= width else 1
            top = (h - ((len(rows) - 1) * 9 + 7) * size) // 2
            for i, r in enumerate(rows):
                center(top + i * 9, r, size)
            if k == "probe":
                box[:] = 255 - box
        elif k == "result":
            msg = "НЕТ ЗАМЕРА"
            if result:
                tag = {"pass": "ОК", "mixed": "ГРАНИЦА", "fail": "СБОЙ", "skipped": "ПРОПУСК"}[
                    result["result"]
                ]
                msg = f"#{result['step']} {tag}"
                if "value" in result:
                    msg += f" {result['value']:.4g} {result['unit']}"
            if len(msg) * 6 > width:
                parts = msg.split(" ", 2)
                center(0, " ".join(parts[:2]))
                center(h - 7, parts[2] if len(parts) > 2 and len(parts[2]) * 6 <= width else "—")
            else:
                center((h - 7) // 2, msg)
        else:
            if key not in vals:
                center((h - 7) // 2, "—")
                continue
            v = vals[key]

            def fmt(n):
                if key == "reading" and "unit" in ctx:
                    return f"{v:.5g} {ctx['unit']}"
                return number(v, key, n)

            t = fmt(width // 6)
            if clip:
                t = "ПЕРЕГРУЗКА"
            if len(t) * 6 > width:
                t = "ПЕРЕГР."
            if k == "bar":
                lo, hi = b["low"], b["high"]
                center(1, s or METRICS[key].upper())
                center(11, t)
                box[h - 9 : h - 2, :] = 255
                box[h - 8 : h - 3, 1:-1] = 0
                end = round((width - 4) * max(0, min(1, (v - lo) / (hi - lo))))
                box[h - 7 : h - 4, 2 : end + 2] = 255
                if v < lo or v > hi or clip:
                    box[:] = 255 - box
            else:
                scale = min(3, (h - 10) // 7, width // 36)
                capacity = width // (6 * scale)
                t = fmt(capacity + 5)
                if clip:
                    center(1, "ПЕРЕГРУЗКА")
                    t = "АЦП"
                else:
                    value, _, unit = t.partition(" ")
                    name = (s or METRICS[key]).upper()
                    caption = (name + " " + unit).strip()
                    if len(caption) * 6 > width:
                        caption = name
                        scale = 1
                    else:
                        t = value
                    center(1, caption)
                if len(t) * 6 * scale > width:
                    scale = 1
                center(9 + (h - 9 - scale * 7) // 2, t, scale)
    return bitmap(img)


def standard(title, kind, primary, second):
    header = item("text", 0, 0, 16, 2, text=title)
    if kind == "cards":
        return [
            header,
            item("value", 0, 2, 16, 5, metric=primary),
            item("value", 0, 7, 16, 5, metric=second),
        ]
    return [
        header,
        item("value", 0, 2, 8, 3, metric=primary),
        item("value", 8, 2, 8, 3, metric=second),
        item(kind, 0, 5, 16, 7, metric=primary),
    ]


TEMPLATES = {
    "Лента сигнала": [
        item("scope", 0, 0, 16, 5, color="cyan"),
        item("text", 0, 5, 16, 2, text="ИСТОРИЯ", color="silver"),
        item("scroll", 0, 7, 16, 5, color="mint"),
    ],
    "Приборы": [
        item("dial", 0, 0, 8, 5, color="cyan"),
        item("ring", 8, 0, 8, 5, color="yellow"),
        item("seven", 0, 5, 16, 5, text="РАЗМАХ"),
        item("button", 0, 10, 16, 2),
    ],
    "Пики спектра": [
        item("fft", 0, 0, 16, 6),
        item("peaks", 0, 6, 16, 6),
    ],
    "Контроль линии": [
        item("text", 0, 0, 16, 2, text="ЛИНИЯ 3.3 В", color="frost", background="navy"),
        item("bar", 0, 2, 8, 4, metric="mean", low=3.135, high=3.465, background="pine"),
        item("value", 8, 2, 8, 4, metric="ac", color="lemon", background="grape"),
        item("scope", 0, 6, 16, 6, color="sea", background="dark"),
    ],
    "Спектр и водопад": [
        item("fft", 0, 0, 16, 5),
        item("waterfall", 0, 5, 16, 7),
    ],
    "Мультиметр": [
        item("seven", 0, 0, 16, 6, metric="reading"),
        item("scroll", 0, 6, 16, 4, metric="reading", color="mint"),
        item("button", 0, 10, 16, 2),
    ],
    "Цветной сигнал": [
        item("text", 0, 0, 16, 2, text="RX • СИГНАЛ", color="ice"),
        item("value", 0, 2, 8, 4, metric="mean"),
        item("value", 8, 2, 8, 4, metric="vpp"),
        item("scope", 0, 6, 16, 6),
    ],
    "Новый экран": [item("text", 0, 0, 16, 2, text="RUSXRAY")],
    "Сигнал": standard("СИГНАЛ", "scope", "vpp", "rms"),
    "Два графика": [
        item("scope", 0, 0, 16, 4),
        item("value", 0, 4, 8, 4, metric="peak"),
        item("value", 8, 4, 8, 4),
        item("fft", 0, 8, 16, 4),
    ],
    "Питание": [
        item("text", 0, 0, 16, 2, text="ПИТАНИЕ 5 В"),
        item("bar", 0, 2, 8, 4, metric="mean", low=4.75, high=5.25),
        item("value", 8, 2, 8, 4, metric="ac"),
        item("trend", 0, 6, 16, 6, metric="mean"),
    ],
    "Щупы": [
        item("probe", 0, 0, 16, 3),
        item("value", 0, 3, 8, 4, metric="mean"),
        item("value", 8, 3, 8, 4),
        item("scope", 0, 7, 16, 3),
        item("result", 0, 10, 16, 2),
    ],
}
