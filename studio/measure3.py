"""Calibrated single-channel measurements shared by the LCD and MCP.

Frequency peaks describe one Hann window. A peak is not a classification.
There is no smoothing or rejection based on an assumed noise floor.
"""

import numpy as np

from engine import decode, frame_spectrum, volts


def dominant_bins(y, limit=3):
    """Strongest local FFT maxima, suppressing immediate Hann-window neighbors."""
    candidates = np.flatnonzero((y[1:-1] > y[:-2]) & (y[1:-1] >= y[2:])) + 1
    if len(y) > 1 and y[-1] > y[-2]:
        candidates = np.append(candidates, len(y) - 1)
    result = []
    while len(candidates) and len(result) < limit:
        peak = int(candidates[np.argmax(y[candidates])])
        result.append(peak)
        candidates = candidates[np.abs(candidates - peak) > 2]
    return result


def peak_bins(freq, amplitude, limit):
    """Rank distinct non-DC maxima by peak volts. Preserve weak local maxima."""
    if type(limit) is not int or not 1 <= limit <= 16:
        raise ValueError("От 1 до 16 пиков")
    selected = dominant_bins(amplitude, limit)
    return [dict(bin=k, hz=float(freq[k]), peak_v=float(amplitude[k])) for k in selected]


def spectrum_report(frame, limit):
    f, a = frame_spectrum(frame)
    return dict(
        window="Hann",
        spacing_hz=float(f[1]),
        min_separation_bins=3,
        amplitude="peak volts at bin, DC excluded",
        peaks=peak_bins(f, a, limit),
    )


def interval(frame, start, end):
    """Boundaries are inclusive so that sample counts and time differences are distinct."""
    y = volts(frame)
    if type(end) is int and end == -1:
        end = len(y) - 1
    if type(start) is not int or type(end) is not int or not 0 <= start < end < len(y):
        raise ValueError(f"Нужны два индекса от 0 до {len(y) - 1}, A < B")
    part = y[start : end + 1]
    raw = np.frombuffer(decode(frame), dtype="u1")[start : end + 1]
    low = int(part.argmin())
    high = int(part.argmax())
    return dict(
        first=start,
        last=end,
        samples=len(part),
        delta_s=(end - start) / frame["hz"],
        first_v=float(part[0]),
        last_v=float(part[-1]),
        delta_v=float(part[-1] - part[0]),
        min_v=float(part[low]),
        min_index=low + start,
        max_v=float(part[high]),
        max_index=high + start,
        mean_v=float(part.mean()),
        rms_v=float(np.sqrt(np.mean(part * part))),
        ac_rms_v=float(part.std()),
        vpp=float(np.ptp(part)),
        clipped=bool(raw.min() <= 1 or raw.max() >= 254),
    )


def compare(ref, cur):
    """Compare summary statistics only. Separately captured records need not be phase-aligned."""
    if ref["frame_id"] == cur["frame_id"]:
        raise ValueError("Нужны два разных кадра")
    changed = [k for k in ("sample_hz", "samples", "coupling", "range") if ref[k] != cur[k]]
    keys = ("mean_v", "ac_rms_v", "rms_v", "vpp", "min_v", "max_v")
    deltas = {k: cur[k] - ref[k] for k in keys}
    return dict(
        reference=ref,
        current=cur,
        changed_settings=changed,
        clipped=ref["clipped"] or cur["clipped"],
        current_minus_reference=deltas,
        synchronous=False,
        probe_and_node_unverified=True,
    )
