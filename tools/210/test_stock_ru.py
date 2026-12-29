"""Run with the original FNIRSI zip and the unpatched PlatformIO binary."""

import struct
import sys
import zlib
from pathlib import Path

from make_update import APP_BASE, build, find_main, read_fnirsi, read_tester
from stock_font import FONTS, glyphs
from stock_ru import LIMIT, encoded, entries, localize


def word(data, at):
    return struct.unpack_from("<I", data, at)[0]


def check(original, tester):
    translated = localize(original)
    restored = bytearray(translated[: len(original)])
    rows = list(entries())
    assert len(rows) == len(dict(rows)) == 97
    assert len(original) < len(translated) <= LIMIT - APP_BASE
    for pos, label in rows:
        at = word(translated, pos) - APP_BASE
        assert at >= len(original) and translated.startswith(encoded(label), at)
        restored[pos : pos + 4] = original[pos : pos + 4]
    counts = {h: 0 for h in FONTS}
    for h, pos, stride in glyphs():
        c = original[pos : pos + 2].decode()
        if not "А" <= c <= "я":
            continue
        counts[h] += 1
        data = translated[pos + 2 : pos + stride]
        assert len(data) == stride - 2
        rows = [y for y in range(h) if any(data[y::h])]
        _, _, ascii_at, top, base, cap = FONTS[h]
        n = 1 if h <= 16 else 2
        for char, start in [("o", top), ("A", cap)]:
            p = ascii_at + (ord(char) - 32) * (h if n == 1 else 48)
            ref = [y for y in range(h) if any(original[p + n * y : p + n * (y + 1)])]
            assert (min(ref), max(ref)) == (start, base)
        if c.isupper():
            assert min(rows) == cap
        elif c in "йбф":
            assert min(rows) < top
        else:
            assert min(rows) == top, (h, c, rows)
        assert base in rows
        assert max(rows) == (h - 1 if c == "ф" else base + 2 if c in "дщц" else base)
        restored[pos + 2 : pos + stride] = original[pos + 2 : pos + stride]
    assert counts == {12: 30, 16: 30, 20: 27, 24: 22}
    assert restored == original
    for invalid in [original[:-1], bytes([original[0] ^ 1]) + original[1:]]:
        try:
            localize(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("Unexpected stock accepted")
    lit, main = find_main(original)
    base, boot, slot, image = read_tester(tester)
    assert base == LIMIT and image is not None
    for app in [original, translated]:
        data, info = build(app, tester)
        assert word(data, lit) == (boot | 1)
        assert data[:lit] + original[lit : lit + 4] + data[lit + 4 : len(app)] == app
        assert data[len(app) : base - APP_BASE] == bytes([255]) * (base - APP_BASE - len(app))
        assert APP_BASE + len(data) <= 0x080FF000
        code = bytearray(data[base - APP_BASE :])
        assert word(code, slot) == main
        assert word(code, image) == len(tester)
        assert word(code, image + 4) == zlib.crc32(tester) == info["crc"]
        code[slot : slot + 4] = b"\xff" * 4
        code[image : image + 8] = b"\xff" * 8
        assert code == tester
    print(
        "PASS 109 glyphs, 97 pointers, exact stock restoration, SHA guard, dual boot, padding, length and CRC32"
    )


if __name__ == "__main__":
    check(read_fnirsi(sys.argv[1])[0], Path(sys.argv[2]).read_bytes())
