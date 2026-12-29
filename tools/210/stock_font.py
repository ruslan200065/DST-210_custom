"""DST-210 V0.2.0 Cyrillic bitmaps. Apply only after the stock SHA check.

Each entry starts with a two-byte UTF-8 key, then one or two planes
of height bytes, most significant pixel first. Keep the keys in place.
"""

# height: (first glyph, end, ASCII table, lowercase top, baseline, cap top)
FONTS = {
    12: (0x4051D, 0x407A1, 0x3D719, 5, 9, 2),
    16: (0x407A1, 0x40ADD, 0x3DB8D, 7, 13, 3),
    20: (0x40ADD, 0x41197, 0x3E17D, 8, 16, 4),
    24: (0x41197, 0x4170F, 0x3F34D, 10, 20, 5),
}


def glyphs():
    for height, (start, end, *_) in FONTS.items():
        stride = 2 + height * (1 if height <= 16 else 2)
        for pos in range(start, end, stride):
            yield height, pos, stride


def raster(letter, h):
    """Integer pixel strokes on the same baseline as the native Latin letters."""
    _, _, _, top, base, cap = FONTS[h]
    if letter.isupper():
        top = cap
    width = h // 2
    weight = 2 if h == 24 else 1
    left = 0 if h == 12 else 1
    right = width - 1 - weight
    middle = (left + right) // 2
    half = (top + base) // 2
    pixels = set()

    def line(x, y, x1, y1):
        steps = max(abs(x1 - x), abs(y1 - y), 1)
        for i in range(steps + 1):
            col = x + ((x1 - x) * i + steps // 2) // steps
            row = y + ((y1 - y) * i + steps // 2) // steps
            for j in range(weight):
                pixels.add((col + j, row))

    def path(*points):
        for a, b in zip(points, points[1:]):
            line(*a, *b)

    def bowl(y, z):
        path((left, y), (right - 1, y), (right, y + 1), (right, z - 1), (right - 1, z), (left, z))

    def stem(x):
        line(x, top, x, base)

    c = letter.lower()
    if c in "ий":
        path((left, top), (left, base), (right, top), (right, base))
        if c == "й":
            path((middle - 1, top - 3), (middle, top - 2), (middle + 1, top - 3))
    elif c == "н":
        stem(left)
        stem(right)
        line(left, half, right, half)
    elif c == "к":
        stem(left)
        path((right, top), (left + 1, half), (left, half))
        line(left + 1, half, right, base)
    elif c == "п":
        path((left, base), (left, top), (right, top), (right, base))
    elif c == "г":
        path((left, base), (left, top), (right, top))
    elif c == "т":
        line(left, top, right, top)
        stem(middle)
    elif c == "м":
        path((left, base), (left, top), (middle, half + 1), (right, top), (right, base))
    elif c == "л":
        path((left, base), (left + 1, base - 1), (left + 2, top), (right, top), (right, base))
    elif c == "я":
        stem(right)
        path(
            (right, top),
            (left + 1, top),
            (left, top + 1),
            (left, half - 1),
            (left + 1, half),
            (right, half),
        )
        line(middle, half, left, base)
    elif c == "д":
        path(
            (left, base), (left + 1, base - 1), (left + 2, top), (right - 1, top), (right - 1, base)
        )
        path((left, base + 2), (left, base), (right, base), (right, base + 2))
    elif c in "шщц":
        stem(left)
        stem(right)
        if c != "ц":
            stem(middle)
        line(left, base, right, base)
        if c != "ш":
            line(right, base, right, base + 2)
    elif c == "ч":
        stem(right)
        path((left, top), (left, half - 1), (left + 1, half), (right, half))
    elif c == "ж":
        stem(middle)
        for x in (left, right):
            path((x, top), (middle, half), (x, base))
    elif c == "з":
        for y, z in [(top, half), (half, base)]:
            path(
                (left, y),
                (right - 1, y),
                (right, y + 1),
                (right, z - 1),
                (right - 1, z),
                (left if z == base else middle, z),
            )
    elif c in "вьб":
        stem(left)
        bowl(half, base)
        if c == "в":
            bowl(top, half)
        if c == "б":
            path(
                (left, half),
                (left, cap + 2),
                (left + 1, cap + 1),
                (right - 1, cap + 1),
                (right, cap),
            )
            bowl(top, base)
            pixels.difference_update((x, half) for x in range(left + weight, right))
    elif c == "ы":
        stem(left)
        stem(right)
        edge = right - weight - 1
        path(
            (left, half),
            (edge - 1, half),
            (edge, half + 1),
            (edge, base - 1),
            (edge - 1, base),
            (left, base),
        )
    elif c == "ю":
        stem(left)
        line(left, half, left + 2, half)
        a = left + 2
        path(
            (a, top + 1),
            (a + 1, top),
            (right - 1, top),
            (right, top + 1),
            (right, base - 1),
            (right - 1, base),
            (a + 1, base),
            (a, base - 1),
            (a, top + 1),
        )
    elif c == "ф":
        line(middle, cap, middle, h - 1)
        bowl(top, base)
        line(left, top + 1, left, base - 1)
    else:
        raise ValueError(letter)
    raw = bytearray(h * (1 if h <= 16 else 2))
    for x, y in pixels:
        if not (0 <= x < width - 1 and 0 <= y < h):
            raise ValueError((letter, h, x, y))
        raw[(x // 8) * h + y] |= 128 >> (x % 8)
    return bytes(raw)


def align_font(stock, output):
    for h, pos, stride in glyphs():
        letter = stock[pos : pos + 2].decode("utf8")
        if "А" <= letter <= "я":
            output[pos + 2 : pos + stride] = raster(letter, h)
