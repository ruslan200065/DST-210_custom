"""Capture assembly and calibrated data. Cached arrays are shared read-only."""

import base64
import zlib
from functools import lru_cache

import numpy as np


def _key(m):
    return m["d"], m["cnt"], m["hz"], m["perVolt"], m["zero"]


def volts(m):
    return _samples(*_key(m))


@lru_cache(maxsize=3)
def _samples(data, count, hz, scale, zero):
    if not (0 < hz <= 1e9 and 0.001 <= scale <= 1e6 and 0 <= zero <= 255 and 8 <= count <= 65536):
        raise ValueError("Калибровка")
    a = np.frombuffer(decode(dict(d=data, cnt=count)), np.uint8)
    y = (a.astype(float) - zero) / scale
    y.flags.writeable = False
    return y


def frame_spectrum(m):
    return _fft(*_key(m))


@lru_cache(maxsize=3)
def _fft(data, count, hz, scale, zero):
    f, a = spectrum(_samples(data, count, hz, scale, zero), hz)
    f.flags.writeable = a.flags.writeable = False
    return f, a


def decode(m):
    b = base64.b64decode(m["d"], validate=True)
    if len(b) != m["cnt"] or not 0 < len(b) <= 65536:
        raise ValueError("Длина кадра")
    return b


def spectrum(y, fs):
    w = np.hanning(len(y))
    a = np.abs(np.fft.rfft((y - y.mean()) * w)) * 2 / w.sum()
    if len(y) % 2 == 0:
        a[-1] *= 0.5
    a[0] = 0
    return np.fft.rfftfreq(len(y), 1 / fs), a


class Capture:
    def __init__(self, m):
        if not 8 <= m["cnt"] <= 65536:
            raise ValueError("Размер снимка")
        self.meta = m
        self.buf = bytearray()

    def add(self, m):
        b = decode(m)
        if (
            m["cap"] != self.meta["cap"]
            or m["at"] != len(self.buf)
            or len(self.buf) + len(b) > self.meta["cnt"]
            or zlib.crc32(b) != m["crc"]
        ):
            raise ValueError("Повреждён блок снимка")
        self.buf.extend(b)
        if len(self.buf) == self.meta["cnt"]:
            return dict(
                self.meta, t="wave", src="scope", kind="full", d=base64.b64encode(self.buf).decode()
            )
