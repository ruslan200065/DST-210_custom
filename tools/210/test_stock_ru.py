"""Run with the original FNIRSI zip and the unpatched PlatformIO binary."""

import struct
import sys
import zlib
from pathlib import Path

from make_update import APP_BASE, build, find_main, read_fnirsi, read_tester
from stock_font import FONTS, READOUT, cells, raster
from stock_ru import LIMIT, encoded, entries, localize


def word(data, at):
    return struct.unpack_from("<I", data, at)[0]


def check_fonts(original, translated, restored):
    """Independently unpack every cell, then restore only permitted bitmap bytes."""
    glyph_count = {}
    seen = {}
    last = 0
    alphabet = set()
    for c in sorted(cells(original), key=lambda cell: cell.pos):
        h = c.height
        letter = c.char
        kind = (h, c.planar)
        glyph_count[kind] = glyph_count.get(kind, 0) + 1
        if letter.isalpha():
            alphabet.add(letter)
        if c.planar:
            assert translated[c.pos - 2 : c.pos] == letter.encode()
        elif h in READOUT:
            assert translated[c.pos - 1] == ord(letter)
        # Interleaved rows (ASCII, large) vs vertical byte planes (UTF-8).
        pitch = {10: 1, 12: 1, 16: 1, 20: 2, 24: 2, 60: 4, 90: 6}[h]
        assert c.end - c.pos == pitch * h and c.pos >= last
        last = c.end
        data = translated[c.pos : c.end]
        unpacked = set()
        for y in range(h):
            row = data[y::h] if c.planar else data[y * pitch : (y + 1) * pitch]
            bits = int.from_bytes(row, "big")
            unpacked.update((x, y) for x in range(pitch * 8) if bits & (1 << (pitch * 8 - 1 - x)))
        assert unpacked == raster(letter, h)
        assert bool(unpacked) == (letter != " ")
        if unpacked:
            xs, ys = zip(*unpacked)
            assert max(xs) < h // 2 - 1
            if h in READOUT:
                _, _, _, base, cap = READOUT[h]
                if letter in ".-":
                    assert unpacked == c.pixels(original)
                else:
                    assert (min(ys), max(ys)) == (cap, base)
                    assert max(xs) < (27 if h == 60 else 41)
            else:
                _, _, _, top, base, cap = FONTS[h]
                if letter in "AOFH0123456789ГИПЧШЯЖЛ":
                    assert (min(ys), max(ys)) == (cap, base), (h, letter, ys)
                elif letter in "acemnorsuxzвигжзклмнптчшыьюя":
                    assert (min(ys), max(ys)) == (top, base), (h, letter, ys)
                if h == 20 and not c.planar:
                    assert not any(translated[c.end : c.end + 8])
        # Every distinct key in each font has a different image, including 0/O and I/1.
        assert seen.setdefault((kind, data), letter) == letter
        restored[c.pos : c.end] = original[c.pos : c.end]
    assert last == 0x45D51
    assert glyph_count == {
        (10, False): 95,
        (12, False): 95,
        (16, False): 95,
        (20, False): 95,
        (24, False): 95,
        (12, True): 46,
        (16, True): 46,
        (20, True): 41,
        (24, True): 28,
        (60, False): 23,
        (90, False): 23,
    }
    assert sum(1 for c in cells(original) if "А" <= c.char <= "я") == 109
    for _, label in entries():
        assert all(not c.isalpha() or c in alphabet for c in encoded(label).decode())
    # Check original Latin reference rows to catch an incorrect base or stride.
    for h, (_, _, at, top, base, cap) in FONTS.items():
        n = 1 if h <= 16 else 2
        for char, start in [("o", top), ("A", cap)]:
            p = at + (ord(char) - 32) * (h if n == 1 else 48)
            ref = [y for y in range(h) if any(original[p + n * y : p + n * (y + 1)])]
            assert (min(ref), max(ref)) == (start, base)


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
    check_fonts(original, translated, restored)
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
        "PASS 682 font cells, 97 pointers, exact stock restoration, SHA guard, dual boot, padding, length and CRC32"
    )


if __name__ == "__main__":
    check(read_fnirsi(sys.argv[1])[0], Path(sys.argv[2]).read_bytes())
