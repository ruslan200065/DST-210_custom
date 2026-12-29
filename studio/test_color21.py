"""Run Studio's actual delta packets through the firmware LCD code on the host."""

import numpy as np
from color21 import NAMES, encode21, ink
from dashboard import TEMPLATES, item, render, validate
from lcd_wire import tiles
from pixel17 import bitmap
from test_lcd import Path, Uploader, code, demo, root, subprocess, tempfile

code = code.replace("unsigned char data[1920]={};", "uint16_t pixels[192][320]={};")
code = (
    code[: code.index("        assert(x==cols")]
    + r"""
        assert(x>=0 && x<320 && y>=16 && h>0 && y+h<=208);
        cols+=h;
        for(int j=0;j<h;j++)pixels[y-16+j][x]=p[j];
"""
    + code[code.index("    }\n};\nnamespace Link") :]
)
code = (
    code[: code.index("int main()")]
    + r"""
int main(){
    static Lcd t;
    char s[200];bool redraw=false;
    while(fgets(s,sizeof s,stdin)){
        t.cols=0;
        bool ok=lcdCommand(s);
        paintDesktop(t,redraw);
        printf("%d %d\n",ok,t.cols);
        if(t.cols){
            for(auto& row:t.pixels)for(auto px:row)printf("%04x",px);
            puts("");
        }
    }
    clockNow+=3001;
    assert(!paintDesktop(t,redraw));
}
"""
)


def packets(seq, data, prev=None):
    lines = [line for _, line in tiles(seq, data, prev)]
    assert max(map(len, lines)) <= 200
    return lines


def expected(image):
    rgb = np.frombuffer(image.constBits(), dtype="u1").reshape(96, 160, 3).astype("u2")
    r, g, b = rgb.transpose(2, 0, 1)
    return (
        ((r >> 3) << 11 | (g >> 2) << 5 | (b >> 3))
        .repeat(2, 0)
        .repeat(2, 1)
        .astype(">u2")
        .tobytes()
        .hex()
    )


with tempfile.TemporaryDirectory() as td:
    src = Path(td) / "c.cpp"
    src.write_text(code, encoding="utf8")
    exe = Path(td) / "c.exe"
    subprocess.run(["g++", "-std=c++17", "-I", str(root), str(src), "-o", str(exe)], check=True)

    def run(lines):
        return subprocess.check_output([str(exe)], input=b"".join(lines)).decode().splitlines()

    m = next(demo(0))
    inks = np.zeros((12, 32), dtype="u1")
    im = render(validate(TEMPLATES["Цветной сигнал"]), m, {}, inks=inks)
    raw, preview = encode21(im, inks)
    full = packets(25000000, raw)
    assert run(full) == ["1 0"] * 24 + ["1 61440", expected(preview)]
    assert run(full[1:])[-1] == "0 0"
    corrupt = full.copy()
    pos = corrupt[3].index(b'"d":"') + 5
    corrupt[3] = (
        corrupt[3][:pos] + (b"A" if corrupt[3][pos] != 65 else b"B") + corrupt[3][pos + 1 :]
    )
    assert run(corrupt)[-1] == "0 0"
    mask = np.full((96, 160), 255, dtype="u1")
    palette = np.tile(np.arange(32, dtype="u1") % 16, (12, 1))
    first, pic = encode21(bitmap(mask), palette)
    mask[-1, -1] = 0
    second, pic2 = encode21(bitmap(mask), palette)
    diff = packets(2, second, first)
    assert len(diff) == 2
    assert run(packets(1, first) + diff + packets(3, second, second)) == ["1 0"] * 24 + [
        "1 61440",
        expected(pic),
        "1 0",
        "1 2560",
        expected(pic2),
        "1 0",
    ]
    assert run(packets(1, first) + diff[1:] + packets(3, second))[-1] == expected(pic2)
    u = Uploader()

    def send(data, ok=True):
        u.offer(data)
        n = 0
        while u.poll():
            n += 1
            u.accept(dict(t="ack", id=u.waiting, ok=ok))
            assert n <= 25
        return n

    assert send(first) == 25 and send(first) == 0 and send(second) == 2
    assert send(first, False) == 1 and send(first) == 25
    assert u.completed == 3 and u.failed == 1 and u.tiles == 49
    bar = item("bar", 0, 0, 8, 4, low=0, high=10)
    for v, name in [(-1, "red"), (1, "yellow"), (5, "green"), (9.5, "yellow"), (11, "red")]:
        assert NAMES[ink(bar, dict(vpp=v), False, None)] == name
print("PASS LCD21 all 16 inks, 61440 pixels, CRC recovery, heartbeat, ACK, 1/24 update, limits")
