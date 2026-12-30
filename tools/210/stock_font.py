"""RusXray V3. Integer strokes for all text and numeric cells in FNIRSI V0.2.0.

No font files or font library are required. Character keys, table lengths,
the 20 px row padding and the narrow decimal/minus cells stay in place.
"""

from dataclasses import dataclass

# height: (UTF-8 start, UTF-8 end, ASCII start, x-height top, baseline, cap top)
# The 10 px table has no UTF-8 companion.
FONTS = {
    10: (0, 0, 0x3D363, 4, 8, 2),
    12: (0x4051D, 0x407A1, 0x3D719, 5, 9, 2),
    16: (0x407A1, 0x40ADD, 0x3DB8D, 7, 13, 3),
    20: (0x40ADD, 0x41197, 0x3E17D, 8, 16, 4),
    24: (0x41197, 0x4170F, 0x3F34D, 10, 20, 5),
}
# height: (start, bytes per row, keys in storage order, baseline, cap top)
# The lowercase 'r' key displays an uppercase R in these two tables.
READOUT = {
    60: (0x4170F, 4, ".-0123456789AUTOLCPErS ", 47, 13),
    90: (0x42CB6, 6, "-.0123456789AUTOLCPErS ", 71, 19),
}


@dataclass(frozen=True)
class Cell:
    char: str
    height: int
    pos: int
    planar: bool = False

    @property
    def pitch(self):
        return (self.height + 15) // 16

    @property
    def end(self):
        return self.pos + self.height * self.pitch

    def index(self, x, y):
        return self.pos + (x // 8 * self.height + y if self.planar else y * self.pitch + x // 8)

    def pixels(self, src):
        return {
            (x, y)
            for y in range(self.height)
            for x in range(self.pitch * 8)
            if src[self.index(x, y)] & (128 >> (x % 8))
        }


def cells(stock):
    """Enumerate cells using immutable lookup keys from the exact vendor BIN."""
    for h, (start, end, ascii_at, *_) in FONTS.items():
        # ASCII uses interleaved rows. A 20 px ASCII cell still occupies 48 bytes.
        for n in range(95):
            yield Cell(chr(n + 32), h, ascii_at + n * (h if h <= 16 else 48))
        # UTF-8 uses a separate plane per byte column.
        stride = 2 + h * ((h + 15) // 16)
        for pos in range(start, end, stride):
            c = stock[pos : pos + 2].decode("utf8")
            yield Cell(c, h, pos + 2, True)
    for h, (at, pitch, keys, *_) in READOUT.items():
        for i, key in enumerate(keys):
            p = at + i * (1 + h * pitch)
            if stock[p] != ord(key):
                raise ValueError(f"Bad readout table at {p:#x}")
            yield Cell(key, h, p + 1)


# The smallest cells are only four ink pixels wide. Optical corrections keep
# neighbouring letters separate and counters open in this table.
MICRO = {
    "0": "699b996",
    "1": "2622227",
    "2": "691248f",
    "3": "e11611e",
    "4": "1359f11",
    "5": "f88e11e",
    "6": "688e996",
    "7": "f112244",
    "8": "6996996",
    "9": "6997116",
    "A": "699f999",
    "B": "e99e99e",
    "I": "7222227",
    "D": "e99999e",
    "G": "789b997",
    "H": "999f999",
    "J": "1111196",
    "K": "99ace99",
    "M": "9ff9999",
    "N": "9ddbb99",
    "O": "6999996",
    "P": "e99e888",
    "Q": "69999a5",
    "R": "e99ea99",
    "S": "788611e",
    "U": "9999996",
    "V": "9999966",
    "W": "9999ff9",
    "X": "9996999",
    "Y": "9996222",
    "Z": "f11248f",
    "a": "61797",
    "b": "88e999e",
    "c": "78887",
    "d": "1179997",
    "e": "69f87",
    "f": "348e444",
    "g": "799976",
    "h": "88e9999",
    "k": "889aca9",
    "m": "efd99",
    "n": "e9999",
    "o": "69996",
    "p": "e999e8",
    "q": "799971",
    "r": "bc888",
    "s": "7861e",
    "t": "44e4443",
    "u": "99997",
    "v": "99996",
    "w": "99bf9",
    "x": "99699",
    "y": "999716",
    "z": "f124f",
}

# The few accented Latin and Greek symbols already keyed in the ROM tables.
DIACRITIC = {
    "ó": ("o", "acute"),
    "á": ("a", "acute"),
    "í": ("i", "acute"),
    "ú": ("u", "acute"),
    "é": ("e", "acute"),
    "Í": ("I", "acute"),
    "ã": ("a", "tilde"),
    "ñ": ("n", "tilde"),
    "õ": ("o", "tilde"),
    "ä": ("a", "dia"),
    "Ä": ("A", "dia"),
    "ö": ("o", "dia"),
    "ü": ("u", "dia"),
    "Ü": ("U", "dia"),
    "ê": ("e", "hat"),
    "à": ("a", "grave"),
    "ç": ("c", "cedilla"),
}


def raster(letter, h):
    """Paint one glyph with a reserved blank column between adjacent cells."""
    readout = h in READOUT
    if readout:
        _, _, _, base, cap = READOUT[h]
        xtop = cap
        letter = letter.upper()
    else:
        _, _, _, xtop, base, cap = FONTS[h]
    c, accent = DIACRITIC.get(letter, (letter, ""))
    c = {"П": "п", "Г": "г", "И": "и", "Ш": "ш", "Ж": "ж", "Я": "я", "Л": "л", "Ч": "ч"}.get(c, c)
    weight = {10: 1, 12: 1, 16: 1, 20: 2, 24: 2, 60: 4, 90: 6}[h]
    left = {60: 3, 90: 4}.get(h, 0)
    width = {16: 6, 20: 8, 24: 10, 60: 24, 90: 37}.get(h, h // 2 - 1)
    right = left + width - weight
    middle = (left + right) // 2
    top = xtop if letter.islower() and letter not in "bdfhklt" else cap
    if accent and letter.isupper():
        top = max(3, top)
    bottom = base - weight + 1
    half = (top + bottom) // 2
    # Keep counters open in the 9 px x-height.
    corner = max(1, (right - left + 3) // 6)
    bend = min(corner, max(1, (bottom - top) // 4))
    desc = min(h - weight, bottom + max(2, h // 7))
    pixels = set()
    if h == 10 and c in MICRO:
        template = MICRO[c]
        return {
            (x, top + y)
            for y, row in enumerate(template)
            for x in range(4)
            if int(row, 16) & (8 >> x)
        }
    if readout and c in "-.":
        x0, y0, w, d = {
            (60, "."): (4, 42, 6, 6),
            (90, "."): (7, 64, 8, 8),
            (60, "-"): (2, 29, 11, 3),
            (90, "-"): (3, 42, 16, 6),
        }[h, c]
        return {(x, y) for y in range(y0, y0 + d) for x in range(x0, x0 + w)}

    def segment(x, y, x1, y1):
        steps = max(abs(x1 - x), abs(y1 - y), 1)
        for i in range(steps + 1):
            col = x + ((x1 - x) * i + steps // 2) // steps
            row = y + ((y1 - y) * i + steps // 2) // steps
            for j in range(weight):
                for k in range(weight):
                    pixels.add((col + j, row + k))

    def path(*points):
        for a, b in zip(points, points[1:]):
            segment(*a, *b)

    def dot(x, y):
        segment(x, y, x, y)

    def stem(x):
        segment(x, top, x, bottom)

    def bar(y):
        segment(left, y, right, y)

    def oval(y, z, a=left, b=right):
        r = min(bend, max(1, (b - a) // 2), max(1, (z - y) // 2))
        path(
            (a + r, y),
            (b - r, y),
            (b, y + r),
            (b, z - r),
            (b - r, z),
            (a + r, z),
            (a, z - r),
            (a, y + r),
            (a + r, y),
        )

    def bowl(y, z):
        r = min(bend, max(1, (z - y) // 2))
        path((left, y), (right - r, y), (right, y + r), (right, z - r), (right - r, z), (left, z))

    def mark():
        path(
            (left, top),
            (right - bend, top),
            (right, top + bend),
            (right, half - bend),
            (right - bend, half),
            (middle, half),
            (middle, bottom - weight - 1),
        )
        dot(middle, bottom)

    x = middle
    y = half
    a, b = left, right
    t, d = top, bottom
    r = bend
    span = b - a
    gap = max(1, span // 4)
    if c == " ":
        pass
    elif c in "0Oo":
        oval(t, d)
        if c == "0":
            # A dot distinguishes zero from the open counter of O.
            dot(x, y)
    elif c == "1":
        path((a + gap, t + max(1, span // 3)), (x, t), (x, d))
        segment(a + gap, d, b - gap, d)
    elif c == "2":
        path((a, t + r), (a + r, t), (b - r, t), (b, t + r), (b, y - r), (a, d - r), (a, d), (b, d))
    elif c == "3":
        bar(t)
        path((b, t), (x, y), (b - r, y), (b, y + r), (b, d - r), (b - r, d), (a + r, d), (a, d - r))
    elif c == "4":
        k = d - max(weight + 1, (d - t) // 3)
        path((b - gap, d), (b - gap, t), (a, k), (b, k))
    elif c == "5":
        path(
            (b, t),
            (a, t),
            (a, y),
            (b - r, y),
            (b, y + r),
            (b, d - r),
            (b - r, d),
            (a + r, d),
            (a, d - r),
        )
    elif c == "6":
        path((b - r, t), (a + r, t), (a, t + r), (a, d - r))
        oval(y, d)
    elif c == "7":
        path((a, t), (b, t), (a + gap, d))
    elif c == "8":
        oval(t, y)
        oval(y, d)
    elif c == "9":
        oval(t, y)
        path((b, t + r), (b, d - r), (b - r, d), (a + r, d))
    elif c == "A":
        tip = weight // 2 if readout else 0
        path((a, d), (x - tip, t), (b + a - x + tip, t), (b, d))
        segment(a + gap, d - (d - t) // 3, b - gap, d - (d - t) // 3)
    elif c in "Bв":
        stem(a)
        bowl(t, y)
        bowl(y, d)
    elif c in "Cc":
        path(
            (b, t + r),
            (b - r, t),
            (a + r, t),
            (a, t + r),
            (a, d - r),
            (a + r, d),
            (b - r, d),
            (b, d - r),
        )
    elif c == "D":
        stem(a)
        bowl(t, d)
    elif c in "EF":
        stem(a)
        bar(t)
        segment(a, y, b - gap, y)
        if c == "E":
            bar(d)
    elif c == "G":
        path(
            (b, t + r),
            (b - r, t),
            (a + r, t),
            (a, t + r),
            (a, d - r),
            (a + r, d),
            (b - r, d),
            (b, d - r),
            (b, y),
            (x, y),
        )
    elif c in "Hн":
        stem(a)
        stem(b)
        bar(y)
    elif c == "I":
        stem(x)
        segment(a + gap, t, b - gap, t)
        segment(a + gap, d, b - gap, d)
    elif c == "J":
        path((b, t), (b, d - r), (b - r, d), (a + r, d), (a, d - r))
    elif c in "Kкk":
        stem(a)
        end = xtop if c == "k" else t
        mid = (end + d) // 2
        path((b, end), (a + gap, mid), (a, mid))
        segment(a + gap, mid, b, d)
    elif c == "L":
        stem(a)
        bar(d)
    elif c in "Mм":
        path((a, d), (a, t), (x, y + 1), (b, t), (b, d))
    elif c == "N":
        path((a, d), (a, t), (b, d), (b, t))
    elif c in "PR":
        stem(a)
        bowl(t, y)
        if c == "R":
            segment(x, y, b, d)
    elif c == "Q":
        oval(t, d)
        segment(x, d - gap - weight, b, d + 1)
    elif c in "Ss":
        path(
            (b, t),
            (a + r, t),
            (a, t + r),
            (a, y - r),
            (a + r, y),
            (b - r, y),
            (b, y + r),
            (b, d - r),
            (b - r, d),
            (a, d),
        )
    elif c in "Tт":
        stem(x)
        bar(t)
    elif c in "Uu":
        path((a, t), (a, d - r), (a + r, d), (b - r, d), (b, d - r), (b, t))
        if c == "u":
            dot(b, d)
    elif c in "Vv":
        path((a, t), (x, d), (b, t))
    elif c in "Ww":
        path((a, t), (a + gap, d), (x, y), (b - gap, d), (b, t))
    elif c in "Xx":
        segment(a, t, b, d)
        segment(a, d, b, t)
    elif c == "Y":
        path((a, t), (x, y), (b, t))
        segment(x, y, x, d)
    elif c in "Zz":
        path((a, t), (b, t), (a, d), (b, d))
    elif c == "a":
        path((a + r, t), (b - r, t), (b, t + r), (b, d))
        oval(y, d)
    elif c in "bdpqg":
        oval(xtop, d)
        if c in "bd":
            col = a if c == "b" else b
            segment(col, t, col, d)
        elif c == "g":
            path((b, t), (b, desc - 1), (b - 1, desc), (a + 1, desc))
        else:
            col = a if c == "p" else b
            segment(col, t, col, desc)
    elif c == "e":
        path(
            (b, d),
            (a + r, d),
            (a, d - r),
            (a, t + r),
            (a + r, t),
            (b - r, t),
            (b, t + r),
            (b, y),
            (a, y),
        )
    elif c == "f":
        path((x, d), (x, t + r), (x + r, t), (b, t))
        segment(a + gap, xtop, b - gap, xtop)
    elif c in "hn":
        stem(a)
        path((a, xtop + r), (a + r, xtop), (b - r, xtop), (b, xtop + r), (b, d))
    elif c in "ijl":
        start = t if c != "l" else cap
        path((a + gap, start), (x, start), (x, d))
        if c == "j":
            path((x, d), (x, desc - 1), (x - 1, desc), (a, desc))
        else:
            segment(a + gap, d, b - gap, d)
        if c != "l" and not accent:
            dot(x, t - weight - 1)
    elif c == "m":
        stem(a)
        path(
            (a, t + 1),
            (a + 1, t),
            (x - 1, t),
            (x, t + 1),
            (x + 1, t),
            (b - 1, t),
            (b, t + 1),
            (b, d),
        )
        segment(x, t + 1, x, d)
    elif c == "r":
        stem(a)
        path((a, t + r + 1), (a + r + 1, t), (b, t))
    elif c == "t":
        path((x, t), (x, d - r), (x + r, d), (b, d))
        segment(a + gap, xtop, b, xtop)
    elif c == "y":
        path((a, t), (x, d), (b, t))
        path((x, d), (a + gap, desc), (a, desc))
    elif c in "ий":
        path((a, t), (a, d), (b, t), (b, d))
        if c == "й":
            path((x - gap, t - weight - 2), (x, t - weight - 1), (x + gap, t - weight - 2))
    elif c == "п":
        path((a, d), (a, t), (b, t), (b, d))
    elif c == "г":
        path((a, d), (a, t), (b, t))
    elif c == "л":
        path((a, d), (a + gap, d - r), (a + gap, t), (b, t), (b, d))
    elif c == "я":
        stem(b)
        path((b, t), (a + r, t), (a, t + r), (a, y - r), (a + r, y), (b, y))
        segment(x, y, a, d)
    elif c == "д":
        path((a, d), (a + gap, d - r), (a + gap, t), (b - 1, t), (b - 1, d))
        path((a, desc), (a, d), (b, d), (b, desc))
    elif c in "шщц":
        stem(a)
        stem(b)
        if c != "ц":
            stem(x)
        bar(d)
        if c != "ш":
            segment(b, d, b, desc)
    elif c == "ч":
        stem(b)
        path((a, t), (a, y - r), (a + r, y), (b, y))
    elif c == "ж":
        stem(x)
        for col in (a, b):
            path((col, t), (x, y), (col, d))
    elif c == "з":
        path((a, t), (b - r, t), (b, t + r), (b, y - r), (b - r, y), (x, y))
        path((b - r, y), (b, y + r), (b, d - r), (b - r, d), (a, d))
    elif c == "ь":
        stem(a)
        bowl(y, d)
    elif c == "б":
        path((a, y), (a, cap + r + 1), (a + r, cap + 1), (b - r, cap + 1), (b, cap))
        oval(t, d)
    elif c == "ы":
        stem(a)
        stem(b)
        edge = b - weight - 1
        path((a, y), (edge - 1, y), (edge, y + 1), (edge, d - 1), (edge - 1, d), (a, d))
    elif c == "ю":
        stem(a)
        segment(a, y, a + weight + 1, y)
        oval(t, d, a + weight + 1, b)
    elif c == "ф":
        segment(x, cap, x, desc)
        oval(t, d)
    elif c == "Ω":
        path(
            (a, d),
            (a + gap, d),
            (a + gap, d - gap),
            (a, d - gap - weight),
            (a, t + r),
            (a + r, t),
            (b - r, t),
            (b, t + r),
            (b, d - gap - weight),
            (b - gap, d - gap),
            (b - gap, d),
            (b, d),
        )
    elif c in "!?¿¡":
        if c in "!?":
            if c == "!":
                segment(x, t, x, d - weight - 1)
                dot(x, d)
            else:
                mark()
        else:
            pixels = {
                (b - col + a, t + d + weight - 1 - row)
                for col, row in raster("!" if c == "¡" else "?", h)
            }
    elif c in "-+=":
        bar(y)
        if c == "=":
            pixels.clear()
            bar(y - weight)
            bar(y + 1)
        if c == "+":
            segment(x, y - max(2, span // 2), x, y + max(2, span // 2))
    elif c in ".:,;":
        if c in ":;":
            dot(x, xtop)
        if c in ",;":
            segment(x, d, x - 1, desc)
        else:
            dot(x, d)
    elif c == "_":
        bar(d + 1)
    elif c in "/\\":
        if c == "/":
            segment(a, d, b, t)
        else:
            segment(a, t, b, d)
    elif c in "[](){}<>":
        if c in "<>":
            path((b, t + 1), (a, y), (b, d - 1))
        elif c in "()":
            path((b - gap, t), (a + gap, t + gap), (a + gap, d - gap), (b - gap, d))
        elif c in "[]":
            path((b - gap, t), (a + gap, t), (a + gap, d), (b - gap, d))
        else:
            path((b, t), (x, t + 1), (x, y - 1), (a + gap, y), (x, y + 1), (x, d - 1), (b, d))
        if c in ">])}":
            pixels = {(width - 1 - col, row) for col, row in pixels}
    elif c in "'\"\x60":
        if c == "\x60":
            segment(x - 1, t, x + 1, t + 2)
        elif c == "'":
            segment(x, t, x, t + 2)
        else:
            for col in (a + gap, b - gap):
                segment(col, t, col, t + 2)
    elif c == "|":
        stem(x)
    elif c == "~":
        path((a, y + 1), (a + 1, y), (b - 1, y + 1), (b, y))
    elif c == "^":
        path((a, t + gap + 1), (x, t), (b, t + gap + 1))
    elif c == "*":
        segment(x, t + 1, x, d - 1)
        segment(a, y - gap, b, y + gap)
        segment(a, y + gap, b, y - gap)
    elif c == "#":
        stem(a + gap)
        stem(b - gap)
        bar(y - gap)
        bar(y + gap)
    elif c == "%":
        segment(a, d - 1, b, t + 1)
        if h >= 16:
            oval(t, t + 2, a, a + 2)
            oval(d - 2, d, b - 2, b)
        else:
            dot(a, t)
            dot(b, d)
    elif c == "&":
        path(
            (b, d),
            (a, t + 1),
            (a + 1, t),
            (b - 1, t),
            (b, t + 1),
            (a, d - 1),
            (a + 1, d),
            (b - 1, d),
            (b, y + 1),
        )
    elif c == "$":
        pixels = raster("S", h)
        segment(x, t - 1, x, d + 1)
    elif c == "@":
        path(
            (b, d),
            (a + 1, d),
            (a, d - 1),
            (a, t + 1),
            (a + 1, t),
            (b - 1, t),
            (b, t + 1),
            (b, d - weight - 1),
            (x, d - weight - 1),
            (x, y),
            (b, y),
        )
    else:
        raise ValueError((letter, h))

    z = t - weight - 1
    if accent == "acute":
        segment(x, z, x + 1, z - 1)
    elif accent == "grave":
        segment(x, z, x - 1, z - 1)
    elif accent == "hat":
        path((x - gap, z), (x, z - 1), (x + gap, z))
    elif accent == "tilde":
        path((a, z), (a + 1, z - 1), (b - 1, z), (b, z - 1))
    elif accent == "dia":
        dot(a + gap, z)
        dot(b - gap, z)
    elif accent == "cedilla":
        segment(x, d, x - 1, desc)
    return pixels


def align_font(stock, output):
    for cell in cells(stock):
        h = cell.height
        pts = raster(cell.char, h)
        output[cell.pos : cell.end] = bytes(cell.end - cell.pos)
        for x, y in pts:
            if not (0 <= x < h // 2 - 1 and 0 <= y < h):
                raise ValueError((cell, x, y))
            output[cell.index(x, y)] |= 128 >> (x % 8)
