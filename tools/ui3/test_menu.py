"""Compile and exercise the real menu. Pass --render for optional PNG previews."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
HERE = Path(__file__).resolve().parent


def menu():
    with tempfile.TemporaryDirectory() as work:
        d = Path(work)
        nav = (SRC / "hw/Lcd.cpp").read_text(encoding="utf-8")
        (d / "navigation.inc").write_text(nav[nav.index("void Lcd::rxBar") :], encoding="utf-8")
        exe = d / "test.exe"
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-DBOARD_210",
                "-DNO_USB_SENDER",
                "-DSCOPE_VIEW",
                "-DRAM_RUN",
                "-I",
                str(HERE),
                "-I",
                str(SRC / "app"),
                "-I",
                str(d),
                str(HERE / "menu_test.cpp"),
                "-o",
                str(exe),
            ],
            check=True,
        )
        return subprocess.check_output([str(exe)]).decode("cp1251").splitlines()


def rgb(c):
    return (255 * (c >> 11) // 31, 255 * ((c >> 5) & 63) // 63, 255 * (c & 31) // 31)


def render(trace):
    from PIL import Image, ImageDraw

    # Native 5x7 Cyrillic data and the ASCII font from this PlatformIO build.
    ru = (SRC / "hw/Lcd.h").read_text(encoding="utf-8").split("ru[32][7] = {")[1].split("};")[0]
    ru = list(map(int, re.findall(r"\d+", ru)))
    font = (ROOT / ".pio/libdeps/flash_210/Adafruit GFX Library/glcdfont.c").read_text(
        encoding="utf-8"
    )
    latin = [int(v, 16) for v in re.findall(r"0x[0-9A-Fa-f]{2}", font.split("PROGMEM = {")[1])]
    out = ROOT / "docs/images"
    frames = {}
    for line in trace:
        if line.startswith("PASS"):
            continue
        if line.startswith("FILE "):
            name = line.split()[1]
        elif line.startswith("S "):
            im = Image.new("RGB", (320, 240), rgb(int(line.split()[1])))
            draw = ImageDraw.Draw(im)
            frames[name] = im
        elif line.startswith("T "):
            _, x, y, k, color, text = line.split(" ", 5)
            x, y, k, color = map(int, (x, y, k, color))
            for n in text.encode("cp1251"):
                for i in range(5):
                    for j in range(7):
                        bit = (
                            ru[(n - 192) * 7 + j] & (16 >> i)
                            if n >= 192
                            else latin[5 * n + i] & (1 << j)
                        )
                        if bit:
                            px = x + i * k
                            py = y + j * k
                            draw.rectangle((px, py, px + k - 1, py + k - 1), rgb(color))
                x += 6 * k
        else:
            *points, r, c = map(int, line.split()[1:])
            if line[0] == "R":
                draw.rounded_rectangle(points, r, rgb(c))
            if line[0] == "L":
                draw.line(points, rgb(c))
            if line[0] == "O":
                draw.ellipse(points, rgb(c))
            if line[0] == "B":
                draw.rectangle(points, outline=rgb(c))
    for name, im in frames.items():
        im.save(out / f"ui3-{name}.png")


if __name__ == "__main__":
    trace = menu()
    print(*[line for line in trace if line.startswith("PASS")], sep="\n")
    if "--render" in sys.argv:
        render(trace)
