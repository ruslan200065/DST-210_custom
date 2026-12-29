import json
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
if not (root / "src/app").is_dir():
    root = root / "aprecio"
body = (root / "src/app/ScopeControl.inc").read_text(encoding="utf8")
parser = (root / "src/app/CommandFields.inc").read_text(encoding="utf8")
fixture = (
    r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cassert>
namespace Link{
void send(const char *s){puts(s);}
"""
    + parser
    + r"""
}
struct Reg{unsigned IMR,CR1;} registers;
Reg *EXTI=&registers,*TIM7=&registers;
int range18=8;
namespace Frontend {
constexpr int RANGE_MAX=9;
int range(){return range18;}
void setRange(int x){range18=x;}
void setCouplingDC(int){}
int zeroCounts(){return 2048;}
int countsPerVolt(){return 410;}
}
namespace Lab{int frequency(){return 0;}}
enum{RUNNING,SINGLE,STOPPED};
int g_state, g_ap, g_autoOld, g_autoSteps, frames,depth,cursorX[2],g_tb,g_zoom,g_pos,g_level;
constexpr int PW=300, NTB=16, A_OFF=0,A_RANGE=1,TB_AUTO=12;
bool rxPull,g_dc,g_falling,normal18,manual18,refresh18,cursors,g_trust,g_have,g_fresh,g_done,g_autoNone,g_barOn,g_lineOn,g_footOn;
void stopConverter(){} void setLevel(int l){g_level=l;}
void take(bool){} void showStopped(){} void offer(){} void retime(){}
void armSingle(){g_state=SINGLE;}void armRun(){g_state=RUNNING;}
const char* runState(){return g_state==RUNNING?"run":g_state==SINGLE?"single":"stop";}
"""
    + body
    + r"""
int main(){
 char line[200];
 while(fgets(line,sizeof(line),stdin))if(!control18(line))puts("{}");
}"""
)
with tempfile.TemporaryDirectory() as d:
    src = Path(d) / "control.cpp"
    exe = src.with_suffix(".exe")
    src.write_text(fixture)
    subprocess.run(["g++", "-std=c++17", str(src), "-o", str(exe)], check=True)
    setup = dict(
        t="cmd",
        id=2147483647,
        do="ctl",
        op=5,
        tb=15,
        r=9,
        dc=1,
        fall=1,
        level=255,
        man=1,
        norm=1,
        trail=3,
        a=0,
        b=299,
        cur=1,
    )
    commands = (
        [setup]
        + [
            dict(setup, **{k: v})
            for k, v in dict(
                tb=16, r=10, dc=2, fall=-1, level=256, man=-1, norm=2, trail=4, a=-1, b=300, cur=2
            ).items()
        ]
        + [dict(op=i) for i in [0, 2, 3, 1, 4]]
    )
    lines = [json.dumps(m, separators=(",", ":")) for m in commands]
    assert max(map(len, lines)) < 199
    results = [
        json.loads(line)
        for line in subprocess.check_output(
            [str(exe)], input="\n".join(lines) + "\n", text=True
        ).splitlines()
    ]
    assert all(not m for m in results[1:12])
    assert all(results[12][k] == setup[k] for k in list(setup)[4:])
    assert [r["run"] for r in results[12:]] == ["run", "stop", "single", "run", "run"]
    assert results[-1]["tuning"] and not results[-1]["man"] and not results[-1]["norm"]
    print(
        "PASS control18: complete setup, 11 invalid transactions, readback, stop, single, run, autoset"
    )
