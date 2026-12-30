"""Source-bound LCD pages and read-only device telemetry."""

import time

import numpy as np

from dashboard import item, validate
from smart22 import inspect_input
from widgets22 import clean

MODES = {
    1: "UART",
    6: "РЕГИСТРАТОР",
    8: "МУЛЬТИМЕТР",
    9: "СИГНАЛ",
    22: "ЁМКОСТЬ",
    23: "RC ТЕСТ",
    24: "ГЕНЕРАТОР",
    25: "СПЕКТР",
    28: "ПИТАНИЕ",
    29: "СБОИ",
    31: "СОБЫТИЯ",
    32: "CAN",
    33: "ДЕКОДЕР",
}
EVENTS = [
    "СТАРТ",
    "НИЖЕ",
    "ВЫШЕ",
    "НОРМА",
    "НЕТ DC",
    "ТИШИНА",
    "СИГНАЛ",
    "ЧАСТОТА",
    "АМПЛИТУДА",
    "ЗАПОЛНЕНИЕ",
    "КАДР",
    "ПРОПУСК",
    "ПЕРЕГРУЗКА",
    "СТАБИЛЬНО",
    "ПАУЗА",
]
FORMS = ["СИНУС", "ИМПУЛЬС", "ТРЕУГОЛЬНИК", "ПИЛА +", "ПИЛА -", "ПСП"]


def block(k, y, h, **kw):
    return item(k, 0, y, 16, h, **kw)


def text(y, s, c="ice"):
    return block("text", y, 2, text=clean(s), color=c)


def table(y, h):
    return block("table", y, h, color="silver")


def button():
    return block("button", 10, 2, color="cyan")


class Live:
    def __init__(self, mode=9):
        self.mode = mode
        self.page = 0
        self.last = 0
        self.data = {}
        self.samples = []
        self.rows = []
        self.series = None
        self.size = 0
        self.falls = []
        self.key = None
        self.roll = []

    def accept(self, ts, m):
        t = m["t"]
        a = self.mode
        if t == "meter" and a in (6, 8) and "num" in m:
            key = m["pos"], m["unit"], m.get("ac", "")
            if key != self.series or not m["num"]:
                self.samples = []
            self.series = key
            if m["num"]:
                self.samples = (self.samples + [m["count"] / 10 ** int(m["dp"])])[-500:]
        elif t == "frame" and a in (32, 33) and m.get("src") == "bus19":
            self.rows = ([m["title"] + " " + m["hex"]] + self.rows)[:5]
        elif t == "bytes" and a == 1:
            raw = bytes.fromhex(m["h"])
            self.size += len(raw)
            self.rows = (
                [raw[i : i + 8].hex(" ") for i in range(0, len(raw), 8)][::-1] + self.rows
            )[:6]
        elif (
            t == "panel"
            and m.get("mode")
            == {22: "rc", 23: "rc", 24: "generator", 28: "power", 29: "events", 31: "events"}.get(a)
            and "mode" in m
        ):
            if a == 28 and m["dc"] != -9999999 and m["run"]:
                self.samples = (self.samples + [m["dc"] / 1000])[-500:]
        else:
            return
        self.last, self.data = ts, m

    def info(self):
        return dict(
            panel=self.mode,
            page=self.page,
            name=MODES.get(self.mode, "—"),
            age_s=round(time.time() - self.last, 3) if self.last else None,
            telemetry={k: v for k, v in self.data.items() if k not in ("trace", "d")},
        )

    def context(self, latest, measured):
        a = self.mode
        title = MODES.get(a, "USB")
        ctx = dict(lines=[], unit="", label=title, falls=self.falls)
        lines = ctx["lines"]
        m = self.data
        fresh = self.last and 0 <= time.time() - self.last < 1.6
        if a in (9, 25) and measured is not None:
            vals, y, db, clip = measured
            ts, frame = latest
            key = (
                frame["hz"],
                len(y),
                frame["perVolt"],
                frame.get("coupling"),
                frame.get("zero"),
                frame.get("range"),
            )
            if key != self.series:
                self.falls = []
                self.roll = []
                self.series = key
            if self.key != ts:
                self.key = ts
                breaks = np.linspace(0, len(y), min(20, len(y)) + 1, dtype=int)[:-1]
                self.roll = (
                    self.roll
                    + np.column_stack(
                        (np.minimum.reduceat(y, breaks), np.maximum.reduceat(y, breaks))
                    )
                    .ravel()
                    .tolist()
                )[-320:]
                # Pool maxima so a narrow spectral line survives downsampling.
                edges = np.linspace(0, len(db), min(160, len(db)) + 1, dtype=int)
                self.falls = (self.falls + [np.maximum.reduceat(db, edges[:-1])])[-96:]
            ctx.update(
                falls=self.falls, trace=self.roll, reading=vals["vpp"], unit="В", label="РАЗМАХ"
            )
            lines.extend(
                [
                    f"РАЗМАХ {vals['vpp']:.5g} В",
                    f"СКЗ {vals['rms']:.5g} В",
                    f"СРЕДНЕЕ {vals['mean']:.5g} В",
                    f"ШАГ {frame['hz'] / len(y):.4g} ГЦ",
                ]
            )
            hint = inspect_input(frame)[0]
            if hint["pickup_possible"]:
                ctx["note"] = f"ВОЗМОЖНЫ {hint['line_hz']} ГЦ"
            if clip:
                ctx["note"] = "ПЕРЕГРУЗКА"
                ctx["lines"] = ["ПЕРЕГРУЗКА"]
        elif not fresh:
            lines.append("ЖДУ ДАННЫЕ" if not m else "НЕТ СВЕЖИХ ДАННЫХ")
        elif a in (6, 8):
            if self.samples:
                v = self.samples
                unit = m["unit"]
                unit = {
                    "mV": "мВ",
                    "V": "В",
                    "mA": "мА",
                    "A": "А",
                    "uA": "мкА",
                    "kOhm": "кОМ",
                    "Ohm": "ОМ",
                    "mF": "мФ",
                    "nF": "нФ",
                    "uF": "мкФ",
                }.get(unit, unit)
                ctx.update(reading=v[-1], unit=unit, label=m.get("ac", "") or title)
                lines.extend(
                    [
                        f"МИН {min(v):.5g} {unit}",
                        f"МАКС {max(v):.5g} {unit}",
                        f"СРЕД {np.mean(v):.5g} {unit}",
                        f"ОТСЧЁТОВ {len(v)}",
                    ]
                )
            else:
                lines.append("НЕТ ЧИСЛА / OL")
        elif a == 1:
            lines.extend([f"БАЙТ {self.size}"] + self.rows)
        elif a in (32, 33):
            lines.extend(
                [
                    f"{m['proto']} {m['baud']} БОД",
                    f"КАДР {m['count']}",
                    m["title"],
                    m["hex"],
                    m["info"],
                ]
                + self.rows[1:3]
            )
        elif a == 24:
            if m["blocked"]:
                lines.append("ВЫХОД ЗАНЯТ")
            else:
                q = m["shape"]
                x = np.arange(128) / 64 % 1
                y = [
                    np.sin(x * 2 * np.pi),
                    np.where(x < m["duty"] / 100, 1, -1),
                    1 - 4 * np.abs(x - 0.5),
                    2 * x - 1,
                    1 - 2 * x,
                    None,
                ][q]
                ctx.update(
                    reading=m["hz"], unit="Гц", label="OUT ВКЛ" if m["on"] else "OUT ВЫКЛ", trace=y
                )
                lines.extend(
                    [
                        FORMS[q] + f"  {m['mv']} мВ",
                        f"ЗАПОЛНЕНИЕ {m['duty']}%" if q == 1 else "ФОРМА • НАСТРОЙКА",
                    ]
                )
        elif a in (22, 23):
            if m["ok"]:
                ctx.update(
                    reading=m["nf100"] / 100,
                    unit="НФ",
                    label="ЁМКОСТЬ",
                    trace=list(bytes.fromhex(m["trace"])),
                )
                lines.extend([f"R {m['ohm']} ОМ", f"ТАУ {m['us']} МКС"])
            else:
                lines.append(
                    "ОШИБКА RC"
                    if m["error"]
                    else "ИЗМЕРЕНИЕ"
                    if m["busy"]
                    else "ШАГ " + str(1 + m["step"]) + " • RUN НА ПРИБОРЕ"
                )
        elif a == 28:
            if m["dc"] != -9999999 and m["run"]:
                ctx.update(reading=m["dc"] / 1000, unit="В", label="DC")
            lines.extend(
                [
                    "ЗАХВАТ" if m["run"] else "ПАУЗА",
                    f"ЦЕЛЬ {m['target']} мВ {m['tol']}%",
                    "ПЕРЕГРУЗКА"
                    if m["clip"]
                    else "ЖДУ ЗАМЕР"
                    if m["pp"] < 0
                    else f"РАЗМАХ {m['pp']} мВ",
                    f"ЛИМИТ {m['limit']} мВ",
                ]
            )
            if m["clip"] or m["pp"] > m["limit"]:
                ctx["note"] = "ПРОВЕРЬТЕ ПУЛЬСАЦИИ"
            if m["dc"] != -9999999 and abs(m["dc"] - m["target"]) * 100 > m["tol"] * m["target"]:
                ctx["note"] = "DC ВНЕ ДОПУСКА"
        elif a in (29, 31):
            if not m["count"]:
                self.rows = []
            if m["count"] and (not self.rows or not self.rows[0].startswith(f"#{m['count']} ")):
                self.rows = (
                    [f"#{m['count']} {EVENTS[m['kind']]} {m['stamp'] / 1000:.1f} С"] + self.rows
                )[:6]
            lines.extend(["ЗАПИСЬ" if m["run"] else "ПРОСМОТР", f"СОБЫТИЙ {m['count']}"])
            if m["count"]:
                lines.extend(
                    [EVENTS[m["kind"]], f"T {m['stamp'] / 1000:.2f} С", f"КОД {m['value']}"]
                )
        return ctx

    def layout(self, c):
        a = self.mode
        head = text(0, MODES.get(a, "USB"))
        val = block("seven", 0, 4, metric="reading", color="cyan")
        if self.page:
            body = [head, table(2, 8)]
            if a == 28 and c.get("reading") is not None:
                body = [head, block("scroll", 2, 8, metric="reading", color="cyan")]
            if a in (29, 31):
                body = [text(0, "СОБЫТИЯ"), table(2, 8)]
            if a == 24:
                body = [head, table(2, 5), block("scroll", 7, 3, color="yellow")]
            if a in (9, 25):
                body = [block("fft", 0, 5), block("waterfall", 5, 5)]
            if a in (22, 23):
                body = [block("component", 0, 4, text="RC"), table(4, 6)]
            if a in (32, 33, 1):
                body = [text(0, "ИСТОРИЯ"), table(2, 8)]
        elif a == 9:
            body = [
                block("notice", 0, 2, text=c["note"], color="orange") if c.get("note") else head,
                item("value", 0, 2, 8, 3, metric="vpp"),
                item("value", 8, 2, 8, 3, metric="rms", color="cyan"),
                block("scope", 5, 5),
            ]
        elif a == 25:
            body = [head, block("value", 2, 3, metric="peak"), block("fft", 5, 5)]
        elif c.get("reading") is None:
            body = [head, table(2, 8)]
        elif a in (6, 8):
            body = [val, table(4, 3), block("scroll", 7, 3, metric="reading", color="mint")]
        elif a == 28:
            body = [val, table(4, 6)]
            if c.get("note"):
                body = [val, table(4, 4), block("notice", 8, 2, text=c["note"], color="red")]
        else:
            body = [val, table(4, 3), block("scroll", 7, 3, metric="reading", color="mint")]
        return validate(body + [button()])
