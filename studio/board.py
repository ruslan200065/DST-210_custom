"""Board inspection journal. No Qt, serial I/O, model calls or filesystem access."""

import math
import secrets
from datetime import datetime
from statistics import median

from mcp_api import TIMES
from version import STUDIO_VERSION

METRICS = {
    "dc_v": ("Напряжение DC", "В", "dmm"),
    "mean_v": ("Среднее DC", "В", "scope"),
    "ripple_vpp": ("Пульсации AC", "В п-п", "scope"),
    "amplitude_vpp": ("Размах DC", "В п-п", "scope"),
    "peak_hz": ("Пик спектра", "Гц", "scope"),
}
RESULT = {
    "pass": "В норме",
    "fail": "Отклонение",
    "mixed": "Пересечение границы",
    "skipped": "Пропуск",
}
STAGE = {
    "ready": "Готов к следующему шагу",
    "waiting": "Жду подтверждения щупов",
    "mode": "Переключаю прибор",
    "setup": "Настраиваю осциллограф",
    "sampling": "Измеряю",
    "retry": "Повторите измерение",
    "complete": "Отчёт готов",
    "interrupted": "Сеанс прерван",
}
BUSY = ("mode", "setup", "sampling")
FINAL = ("complete", "interrupted")


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def label(value, limit):
    check(
        type(value) is str and 0 < len(value.strip()) <= limit and value.isprintable(),
        f"Требуется текст без управляющих символов до {limit} знаков",
    )
    return value.strip()


def numeric(value):
    check(
        type(value) in (float, int) and math.isfinite(value) and abs(value) <= 1e9,
        "Проверьте границы",
    )
    return float(value)


def band(lo, hi):
    return f"{lo:.6g} … {hi:.6g}"


def meter_v(m, demo=False):
    check(
        m.get("pos") == 2 or (demo and m.get("pos") == 1), "Установите переключатель в положение V"
    )
    check(m.get("num") is True, "Нет численного показания • проверьте OL и контакт")
    check(m.get("unit") in ("V", "mV") and m.get("ac") == "DC", "Нужен режим V DC")
    check(type(m.get("dp")) is int and 0 <= m["dp"] <= 6, "Неизвестный формат показания")
    return numeric(m.get("count")) / (10 ** m["dp"]) / (1000 if m["unit"] == "mV" else 1)


class Journal:
    def __init__(self, source, board, symptom, ground, firmware):
        self.info = dict(
            session=secrets.token_hex(6),
            source=source,
            board=label(board, 80),
            symptom=label(symptom, 180),
            ground=label(ground, 70),
            started=stamp(),
            firmware=firmware,
        )
        self.steps = []
        self.current = None
        self.stage = "ready"
        self.note = ""
        self.causes = []

    def snapshot(self):
        return dict(
            **self.info,
            phase=self.stage,
            note=self.note,
            current=self.current,
            history=self.steps,
            hypotheses=self.causes,
        )

    def plan(
        self,
        point,
        reason,
        metric,
        low,
        high,
        reference=0,
        delta_min=None,
        delta_max=None,
        time_us_div=100,
        range_index=7,
    ):
        check(
            self.stage == "ready" and len(self.steps) < 32,
            "Сначала завершите текущую проверку. Предел 32 шага",
        )
        check(metric in METRICS, "Неизвестная величина")
        title, unit, mode = METRICS[metric]
        low, high = numeric(low), numeric(high)
        check(low < high and (metric in ("dc_v", "mean_v") or low >= 0), "Проверьте допуск")
        check(
            type(reference) is int and 0 <= reference <= len(self.steps), "Нет такого опорного шага"
        )
        if reference:
            other = self.steps[reference - 1]
            check(other["metric"] == metric and "value" in other, "Нужен замер той же величины")
        if delta_min is not None or delta_max is not None:
            delta_min, delta_max = numeric(delta_min), numeric(delta_max)
            check(
                reference and delta_min <= delta_max,
                "Для допуска разности нужен опорный шаг и обе границы",
            )
        setup = None
        if mode == "scope":
            check(
                type(time_us_div) is int
                and time_us_div in TIMES
                and type(range_index) is int
                and 0 <= range_index <= 9,
                "Неверный диапазон или развёртка",
            )
            setup = dict(
                tb=TIMES.index(time_us_div),
                r=range_index,
                dc=int(metric != "ripple_vpp"),
                fall=0,
                man=0,
                level=128,
                norm=0,
                trail=0,
                a=75,
                b=225,
                cur=0,
            )
        self.current = dict(
            step=len(self.steps) + 1,
            point=label(point, 80),
            reason=label(reason, 180),
            metric=metric,
            mode=mode,
            unit=unit,
            low=low,
            high=high,
            reference=reference,
            delta_min=delta_min,
            delta_max=delta_max,
            setup=setup,
        )
        self.stage = "waiting"
        self.note = ""

    def fail(self, reason):
        self.note = reason
        self.stage = "retry"

    def skip(self):
        check(self.stage in ("waiting", "retry"), "Нельзя пропустить во время захвата")
        self.steps.append(
            dict(
                **self.current,
                result="skipped",
                timestamp=stamp(),
                reason_skipped=self.note or "Оператор",
            )
        )
        self.current = None
        self.stage = "ready"
        self.note = ""

    def record(self, values, ids):
        check(self.stage == "sampling" and len(values) == 5, "Нужна серия из пяти замеров")
        s = self.current
        values = [numeric(x) for x in values]
        v = median(values)
        mark = "pass"
        if v < s["low"] or v > s["high"]:
            mark = "fail"
        elif min(values) < s["low"] or max(values) > s["high"]:
            mark = "mixed"
        row = dict(
            **s,
            value=v,
            minimum=min(values),
            maximum=max(values),
            samples=values,
            timestamp=stamp(),
        )
        if ids:
            row["frame_id"] = ids[values.index(v)]
        if s["reference"]:
            delta = v - self.steps[s["reference"] - 1]["value"]
            row["delta"] = delta
            if s["delta_min"] is not None:
                row["delta_ok"] = s["delta_min"] - 1e-12 <= delta <= s["delta_max"] + 1e-12
                if not row["delta_ok"]:
                    mark = "fail"
        row["result"] = mark
        self.steps.append(row)
        self.current = None
        self.stage = "ready"
        self.note = ""

    def finish(self, hypotheses):
        check(self.stage == "ready" and self.steps, "Нужен хотя бы один завершённый шаг")
        check(type(hypotheses) is list and len(hypotheses) <= 5, "До пяти гипотез")
        causes = []
        for h in hypotheses:
            refs = h["steps"]
            check(
                type(refs) is list
                and 1 <= len(refs) <= 8
                and all(
                    type(n) is int and 1 <= n <= len(self.steps) and "value" in self.steps[n - 1]
                    for n in refs
                ),
                "Гипотезе нужны номера выполненных измерений",
            )
            causes.append(
                dict(steps=refs, cause=label(h["cause"], 180), verify=label(h["verify"], 180))
            )
        self.causes = causes
        self.info["finished"] = stamp()
        self.stage = "complete"

    def interrupt(self, reason):
        if self.stage not in FINAL:
            self.info["finished"] = stamp()
            self.stage = "interrupted"
            self.note = reason

    def report(self):
        i = self.info
        src = "ДЕМО • СИНТЕТИЧЕСКИЕ ДАННЫЕ" if i["source"] == "demo" else f"USB • {i['firmware']}"
        header = [
            f"RusXray Studio {STUDIO_VERSION}   /   Проверка платы",
            src,
            STAGE[self.stage],
            self.note,
            f"{i['board']}  •  {i['symptom']}",
            f"Общая точка — {i['ground']}",
            i["started"] + "  →  " + i.get("finished", "…"),
            "",
        ]
        lines = ["ИЗМЕРЕНИЯ"]
        for s in self.steps:
            u = s["unit"]
            lines.extend(
                [
                    f"#{s['step']}  {s['point']}   /   {METRICS[s['metric']][0]}   /   {RESULT[s['result']]}",
                    s["reason"],
                    s["timestamp"],
                ]
            )
            if "value" not in s:
                lines.append(s["reason_skipped"] + "\n")
                continue
            if s["setup"]:
                a = s["setup"]
                lines.append(f"×1   R{a['r']}   {TIMES[a['tb']]} мкс/дел   Кадр {s['frame_id']}")
            lines.extend(
                [
                    f"Медиана {s['value']:.6g} {u}   •   Допуск {band(s['low'], s['high'])} {u}",
                    "Серия   " + "   ".join(f"{v:.6g}" for v in s["samples"]) + " " + u,
                ]
            )
            if "delta" in s:
                lines.append(f"Разность с #{s['reference']}   {s['delta']:+.6g} {u}")
                if "delta_ok" in s:
                    lines.append(
                        "Допуск разности " + band(s["delta_min"], s["delta_max"]) + " " + u
                    )
            lines.append("")
        k = len(lines)
        lines.append("ВОЗМОЖНЫЕ ПРИЧИНЫ И ПРОВЕРКИ")
        for h in self.causes:
            lines.extend(
                [
                    "По шагам " + ", ".join(map(str, h["steps"])) + " — " + h["cause"],
                    "Проверка — " + h["verify"],
                    "",
                ]
            )
        if not self.causes:
            for s in self.steps:
                if s["result"] in ("pass", "skipped"):
                    continue
                advice = "Повторите при неизменной нагрузке. Проверьте контакт, входное питание и падение вдоль цепи."
                if s["metric"] == "ripple_vpp":
                    advice = "Возможны пульсации питания или наводка на щуп. Повторите с короткой землёй и сравните с входом."
                if s["metric"] == "peak_hz":
                    advice = "Пик может быть гармоникой. Сравните с осциллограммой и проверьте частоту выборки."
                if s["metric"] == "amplitude_vpp":
                    advice = "Проверьте нагрузку и сравните размах до и после буфера."
                lines.append(f"#{s['step']}  {s['point']} — {advice}")
            if not any(s["result"] in ("fail", "mixed") for s in self.steps):
                lines.append("По имеющимся измерениям причина неисправности не установлена.")
        lines.extend(
            [
                "",
                "Допуски заданы при планировании. Между кадрами возможны пропуски.",
                "Гипотезы требуют проверки. Пропущенные точки не оценивались.",
            ]
        )
        return "\n".join(header + lines[k:-3] + [""] + lines[:k] + lines[-3:])
