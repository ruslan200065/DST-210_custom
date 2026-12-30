"""Compare the actual bitmap tables in the vendor and V3 images. Requires Pillow."""

import sys
from pathlib import Path

from make_update import read_fnirsi
from PIL import Image, ImageDraw, ImageFont
from stock_font import cells
from stock_ru import LOOKALIKES, localize

# The same string is rendered on both sides. No fallback is allowed for missing keys.
ROWS = [
    (10, 5, "USB  12.700 V  DC"),
    (12, 5, "Осциллограф"),
    (16, 4, "Мультиметр"),
    (20, 3, "F = 1.25 kHz"),
    (24, 3, "Русский +"),
    (60, 2, "-03.706"),
    (90, 1, "012.850"),
]


def compare(stock, output):
    new = localize(stock)
    table = {}
    for c in cells(stock):
        table.setdefault((c.height, c.char), c)
    img = Image.new("RGB", (1376, 1052), "#0d1620")
    draw = ImageDraw.Draw(img)

    # UI labels live outside the sample areas. Only BIN data draws the glyph rows.
    def caption(at, text, color, size, bold=False):
        names = (
            ("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "DejaVuSans.ttf")
        )
        for name in names:
            try:
                font = ImageFont.truetype(name, size)
                break
            except OSError:
                continue
        else:
            raise RuntimeError("Segoe UI or DejaVu Sans is needed for the comparison captions")
        draw.text(at, text, font=font, fill=color)

    caption((44, 26), "DST-210    /    FNIRSI V0.2.0", "#9fb3c7", 21, True)
    caption((44, 66), "Шрифт прибора   /   Instrument font", "#f3f6fa", 36, True)
    mint = "#58ebc6"
    for x, label, col in [
        (136, "Оригинал   /   Original", "#b7c8da"),
        (746, "Русский +   /   V3", mint),
    ]:
        draw.rectangle((x, 146, x + 4, 174), fill=col)
        caption((x + 18, 142), label, col, 24, True)
    y = 200
    for h, scale, label in ROWS:
        band = h * scale + 38
        draw.line((44, y, 1330, y), fill="#243745")
        caption((44, y + band // 2 - 13), f"{h} px", "#9fb3c7", 18)
        for data, x in [(stock, 136), (new, 746)]:
            for char in label.translate(LOOKALIKES):
                c = table[h, char]
                for col, row in c.pixels(data):
                    px = x + scale * col
                    py = y + 19 + scale * row
                    draw.rectangle((px, py, px + scale - 1, py + scale - 1), fill="#eef5fc")
                # The numerical font uses a narrower cell for the sign and separator.
                x += scale * (h // 4 if h >= 60 and char in "-." else h // 2)
        y += band
    draw.line((44, y, 1330, y), fill="#243745")
    caption(
        (44, y + 18), "Образцы из BIN   /   Bitmap samples from both firmware images", "#9fb3c7", 18
    )
    img.save(output)


if __name__ == "__main__":
    compare(read_fnirsi(sys.argv[1])[0], Path(sys.argv[2]))
