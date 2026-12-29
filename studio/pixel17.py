"""Hand-drawn 5x7 glyphs for the one-bit LCD. One clear column per character."""

import numpy as np
from PySide6.QtGui import QImage

# Seven rows, each represented by five bits.
ROWS = """
А 0e11111f111111
Б 1f10101e11111e
В 1e11111e11111e
Г 1f101010101010
Д 060a0a0a0a1f11
Е 1f10101e10101f
Ё 0a001f101e101f
Ж 1515150e151515
З 1e01010e01011e
И 11111315191111
Й 0a041113151911
К 11121418141211
Л 0f090909090911
М 111b1515111111
Н 1111111f111111
О 0e11111111110e
П 1f111111111111
Р 1e11111e101010
С 0f10101010100f
Т 1f040404040404
У 1111110f01010e
Ф 040e1515150e04
Х 11110a040a1111
Ц 12121212121f01
Ч 1111110f010101
Ш 1515151515151f
Щ 15151515151f01
Ъ 1808080e09090e
Ы 1111111d15151d
Ь 1010101e11111e
Э 1e01010f01011e
Ю 1215151d151512
Я 0f11110f050911
D 1e11111111111e
F 1f10101e101010
G 0e11101711110e
I 0e04040404040e
J 0702020212120c
L 1010101010101f
N 11191915131311
Q 0e11111115120d
R 1e11111e141211
S 0f10100e01011e
U 1111111111110e
V 11111111110a04
W 1111111515150a
Y 11110a04040404
Z 1f01020408101f
0 0e11131519110e
м 0000111b151111
к 00001214181412
с 00000f1010100f
ц 00001212121f01
1 040c040404040e
2 0e11010204081f
3 1e01010601011e
4 02060a121f0202
5 1f10101e01011e
6 0e10101e11110e
7 1f010204080808
8 0e11110e11110e
9 0e11110f01010e
. 00000000000606
, 00000000000604
: 00040400040400
; 00040400040408
- 0000001f000000
+ 0004041f040400
/ 01010204081010
= 00001f001f0000
! 04040404040004
? 0e110102040004
# 0a0a1f0a1f0a0a
% 19190204081313
( 02040808080402
) 08040202020408
< 01020408040201
> 10080402040810
_ 0000000000001f
→ 0004021f020400
• 0000040e040000
± 00040e04000e00
* 00150e1f0e1500
| 04040404040404
"""
GLYPHS = {
    k: np.unpackbits(np.frombuffer(bytes.fromhex(v), dtype="u1")).reshape(7, 8)[:, 3:] * 255
    for k, v in (line.split() for line in ROWS.strip().splitlines())
}
GLYPHS[" "] = np.zeros((7, 5), dtype="u1")
for c, v in zip("ABCEHKMOPTX", "АВСЕНКМОРТХ"):
    GLYPHS[c] = GLYPHS[v]
for c, v in [("—", "-"), ("–", "-"), ("×", "X"), ("·", "•"), ("Δ", "Д")]:
    GLYPHS[c] = GLYPHS[v]
assert set("ABCDEFGHIJKLMNOPQRSTUVWXYZ") <= GLYPHS.keys()


def write(img, x, y, text, scale=1):
    for c in text:
        glyph = GLYPHS.get(c, GLYPHS.get(c.upper(), GLYPHS["?"]))
        if scale > 1:
            glyph = glyph.repeat(scale, 0).repeat(scale, 1)
        img[y : y + 7 * scale, x : x + 5 * scale] = glyph
        x += 6 * scale


def bitmap(buf):
    return QImage(buf.data, 160, 96, 160, QImage.Format_Grayscale8).copy()
