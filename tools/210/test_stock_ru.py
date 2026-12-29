"""Run with the original FNIRSI zip and the unpatched PlatformIO binary."""

import struct
import sys
import zlib
from pathlib import Path

from make_update import APP_BASE, build, find_main, read_fnirsi, read_tester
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
        "PASS 97 pointers, exact stock restoration, SHA guard, dual boot, padding, length and CRC32"
    )


if __name__ == "__main__":
    check(read_fnirsi(sys.argv[1])[0], Path(sys.argv[2]).read_bytes())
