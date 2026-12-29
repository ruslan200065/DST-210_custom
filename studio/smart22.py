"""Advisory pickup analysis. Never overwrite the acquisition or source metrics."""

import numpy as np
from engine import volts


def signature(m):
    return tuple(m.get(k) for k in ("src", "range", "perVolt", "coupling", "hz", "cnt", "zero"))


def inspect_input(m, background=None, subtract=False):
    y = volts(m)
    fs = m["hz"]
    z = y - y.mean()
    level = float(np.sqrt(np.mean(z * z)))
    info = dict(
        rms_ac=level,
        line_hz=None,
        harmonics_v=[],
        background_match=False,
        pickup_possible=False,
        cycles_ok=len(y) / fs >= 0.08 and fs >= 500,
        pulse_samples=0,
        raw_preserved=True,
    )
    filtered = y.copy()
    if info["cycles_ok"] and level > 0:
        t = np.arange(len(y)) * (2 * np.pi / fs)
        best = 0
        for hz in (50, 60):
            phase = t[:, None] * (hz * np.arange(1, 4))
            model = np.column_stack((np.sin(phase), np.cos(phase)))
            model -= model.mean(0)
            coef = np.linalg.lstsq(model, z, rcond=None)[0]
            amplitudes = np.hypot(coef[:3], coef[3:])
            fitted = (model * coef).sum(1)
            score = float(1 - np.mean((z - fitted) ** 2) / level**2)
            if score > best and amplitudes[0] > 0.25 * level:
                best = score
                info.update(line_hz=hz, harmonics_v=amplitudes.tolist(), line_fraction=score)
                tone = fitted
        if best > 0.65:
            info["pickup_possible"] = True
            if background and background[0] == signature(m) and background[1] == info["line_hz"]:
                info["background_match"] = bool(abs(level - background[2]) < 0.25 * level)
                if subtract and info["background_match"]:
                    filtered -= tone
    # Keep steep edges and their neighbours, blend only on quiet stretches.
    delta = np.abs(np.diff(y))
    noise = float(np.median(delta))
    edges = delta > max(3 * noise, 0.5 / m["perVolt"])
    protect = np.r_[edges, False] | np.r_[False, edges]
    protect = np.convolve(protect.astype(int), np.ones(3), mode="same") > 0
    info["pulse_samples"] = int(protect.sum())
    avg = (filtered[:-2] + 2 * filtered[1:-1] + filtered[2:]) * 0.25
    filtered[1:-1] = np.where(protect[1:-1], filtered[1:-1], avg)
    return info, filtered


def learn(m):
    a, _ = inspect_input(m)
    if not a["pickup_possible"]:
        raise ValueError("Нужны выраженные 50/60 Гц и кадр от 80 мс при частоте выборки от 500 Гц")
    return signature(m), a["line_hz"], a["rms_ac"]
