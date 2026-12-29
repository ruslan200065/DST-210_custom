import json
import time

import numpy as np
from engine import decode, frame_spectrum, volts
from version import STUDIO_VERSION


def logic(y, fs, mode, baud, invert):
    if np.ptp(y) < 0.02:
        return "Недостаточный перепад уровней"
    bits = (y > (y.min() + y.max()) / 2) ^ invert
    edges = np.flatnonzero(bits[1:] != bits[:-1]) + 1
    falling = edges[~bits[edges]]
    out = []
    if mode == 0:
        r = fs / baud
        if r < 6:
            return "Мало отсчётов. Для UART нужно минимум 6 отсчётов на бит."
        limit = -1
        for i in falling:
            if i < limit:
                continue
            ix = i + np.floor((np.arange(10) + 0.5) * r).astype(int)
            if ix[-1] >= len(bits):
                break
            frame = bits[ix]
            if frame[0] or not frame[-1]:
                continue
            b = int(np.packbits(frame[1:9], bitorder="little")[0])
            limit = i + 9.5 * r
            out.append(
                f"{i * 1e6 / fs:11.2f} мкс     0x{b:02X}      {chr(b) if 32 <= b < 127 else '·'}"
            )
    elif mode == 1:
        if fs < 30000:
            return "Нужно не менее 30 кГц"
        d = np.diff(edges) * 1e6 / fs
        for j in range(len(d) - 65):
            if bits[edges[j]] or not (8000 < d[j] < 10000 and 3800 < d[j + 1] < 5200):
                continue
            p = d[j + 2 : j + 66].reshape(32, 2)
            if not np.all(
                (p[:, 0] > 320)
                & (p[:, 0] < 850)
                & (((p[:, 1] > 320) & (p[:, 1] < 850)) | ((p[:, 1] > 1300) & (p[:, 1] < 2050)))
            ):
                continue
            a, b, c, k = map(int, np.packbits(p[:, 1] > 1000, bitorder="little"))
            if c ^ k == 255:
                out.append(
                    f"NEC   адрес {a if a ^ b == 255 else a + 256 * b:04X}   команда {c:02X}"
                )
    else:
        for j, i in enumerate(edges[:-2]):
            if bits[i]:
                h = edges[j + 1] - i
                n = edges[j + 2] - i
                out.append(
                    f"{i * 1e6 / fs:10.2f} мкс     {fs / n:10.2f} Гц     {100 * h / n:6.2f} %     HIGH {h * 1e6 / fs:.3f} мкс"
                )
                if len(out) >= 1000:
                    break
    return "\n".join(out) or "Полных кадров нет. Проверьте длительность, полярность и скорость."


def fit(m, hz):
    y = volts(m)
    fs = m["hz"]
    if fs < 10 * hz or len(y) * hz / fs < 3:
        raise ValueError("Недостаточно периодов или отсчётов")
    raw = decode(m)
    if min(raw) <= 1 or max(raw) >= 254:
        raise ValueError("Перегрузка входа")
    t = np.arange(len(y)) * 2 * np.pi * hz / fs
    basis = np.stack((np.sin(t), np.cos(t), np.ones(len(t))), axis=1)
    v = np.linalg.lstsq(basis, y, rcond=None)[0]
    amp = np.hypot(*v[:2])
    if amp * m["perVolt"] < 3 or np.std(y - basis @ v) > amp * 0.4:
        raise ValueError("Слабый сигнал или высокая погрешность")
    return amp * 2


def waterfall(m):
    _, a = frame_spectrum(m)
    bins = min(len(a), 512)
    a = np.maximum.reduceat(a, np.arange(bins) * len(a) // bins)
    return np.clip(20 * np.log10(np.maximum(a, 1e-6)), -90, 10)


def report(frames, points, unit, profile, lo, hi, ref, tol):
    rows = [
        f"RusXray Studio {STUDIO_VERSION}    /    " + time.strftime("%Y-%m-%d %H:%M:%S"),
        profile,
        "",
    ]
    if profile.startswith("Питание"):
        if not points:
            return "Нет показаний мультиметра"
        v = np.array(points)[:, 1]
        mask = (v < lo) | (v > hi)
        n = int(mask[0]) + np.count_nonzero(mask[1:] & ~mask[:-1])
        rows.extend(
            [
                f"Диапазон {lo:g} … {hi:g} {unit}",
                f"Измерений {len(v)}    min {min(v):.6g}    max {max(v):.6g}    среднее {v.mean():.6g}",
                f"Выходов за границы {n}    •    вне допуска {mask.sum()} показаний",
            ]
        )
        rows.extend(f"{t:.3f} с    {v:.6g} {unit}" for t, v in np.array(points)[mask][:100])
    else:
        if not frames:
            return "Нет осциллограмм"
        if ref is None and profile.startswith("Эталон"):
            return "Сначала сохраните эталон на вкладке осциллографа"
        bad = 0
        for stamp, m in frames:
            y = volts(m)
            if profile.startswith("Эталон"):
                if (
                    m["hz"] != ref["hz"]
                    or len(y) != ref["cnt"]
                    or m.get("coupling") != ref.get("coupling")
                ):
                    msg = "Несовместимая развёртка или связь"
                else:
                    err = np.sqrt(np.mean((y - volts(ref)) ** 2))
                    if err <= tol:
                        continue
                    msg = f"СКО разности {err:.5g} В > {tol:g} В"
            else:
                raw = decode(m)
                if min(raw) > 1 and max(raw) < 254 and np.ptp(y) >= tol:
                    continue
                msg = f"Граница АЦП или малый размах    {np.ptp(y):.5g} В"
            bad += 1
            if bad <= 100:
                rows.append(f"{stamp}    {msg}")
        rows.insert(
            3, f"Проверено {len(frames)} кадров    •    замечаний {bad}    •    порог {tol:g} В"
        )
    return "\n".join(
        rows + ["", "Показаны первые 100 отклонений. Между пакетами возможны пропуски."]
    )


class Trap:
    def __init__(self, path, low, high):
        self.file = open(path, "x", encoding="utf8")
        self.low = low
        self.high = high
        self.pre = deque(maxlen=20)
        self.post = None

    def step(self, ts, m):
        row = json.dumps([ts, m]) + "\n"
        if self.post is None:
            y = volts(m)
            if self.low <= y.min() and y.max() <= self.high:
                self.pre.append(row)
                return False
            self.file.writelines(self.pre)
            self.file.write(
                json.dumps([ts, dict(t="trigger", low=self.low, high=self.high)]) + "\n"
            )
            self.post = 21
        self.file.write(row)
        self.file.flush()
        self.post -= 1
        if self.post == 0:
            self.file.close()
            return True
        return False


from collections import deque
