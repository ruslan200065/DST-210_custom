"""Execute the firmware's event loop with a synthetic physical key and timer."""

from lcd_wire import tiles
from test_lcd import Path, code, root, subprocess, tempfile

src = code[: code.index("int main()")].replace(
    "int cols=0;", "int cols=0;bool rxDirty=false,pcMute=false;void setTextWrap(bool){}"
)
src += r"""
#define DMM_APP
#define SCOPE_VIEW
#include "Applications.h"
int app=8,confirmed=0,restored=0;
namespace Keys {enum{OK,MODE,RUN};bool down[3];bool physical(int i){return down[i];}void sync(){}}
namespace Link {int room(){return 1000;}void send(const char *s){if(strstr(s,"panelkey"))confirmed++;}}
namespace Dmm {bool danger;bool hazard(){return danger;}}
namespace Diagnostics {void reportPC(){}void restorePC(Lcd&){}bool recording(){return false;}}
namespace Lab {void reportPC(){}void restorePC(Lcd&){}}
namespace Transient {void reportPC(){}void restorePC(Lcd&){}bool measuring(){return false;}}
namespace Logger {void restorePC(Lcd&){}}
namespace MeterView {void restorePC(Lcd&){restored++;}}
namespace Bus19 {void restorePC(Lcd&){}}
void redrawAll(){}
"""
src += r"""
#include "PanelRuntime.h"
Lcd tft;
PanelRuntime panel;
bool panelPoll(){return panel.poll(tft,app,redrawAll);}
int main(){
    assert(Applications::lookup("scope")==9&&Applications::lookup("gen")==24);
    assert(Applications::lookup("capstep")==22&&Applications::lookup("rctest")==23);
    assert(Applications::lookup("bogus")==255&&!Applications::supported(255));
    panel.reset(tft);
    char s[200];
    while(fgets(s,sizeof s,stdin)){
        if(strstr(s,"\"p\":46"))assert(!lcdCommand(s,9));
        assert(lcdCommand(s,8));
    }
    assert(token()==8001);
    Keys::down[0]=true;
    assert(panelPoll());
    clockNow+=200;panelPoll();
    Keys::down[0]=false;panelPoll();
    assert(confirmed==0);
    clockNow+=110;panelPoll();
    Keys::down[0]=true;panelPoll();
    clockNow+=100;Keys::down[0]=false;panelPoll();
    assert(confirmed==1);
    clockNow+=110;panelPoll();Keys::down[0]=true;panelPoll();
    token()=8002;clockNow+=100;Keys::down[0]=false;panelPoll();
    assert(confirmed==1);
    Dmm::danger=true;
    assert(!panelPoll()&&restored==1&&panel.local);
}
"""
with tempfile.TemporaryDirectory() as td:
    path = Path(td) / "keys.cpp"
    path.write_text(src, encoding="utf8")
    exe = path.with_suffix(".exe")
    subprocess.run(["g++", "-std=c++17", "-I", str(root), str(path), "-o", str(exe)], check=True)
    subprocess.run(
        [str(exe)],
        input=b"".join(line for _, line in tiles(123, bytes(2304), None, 8, 8001)),
        check=True,
    )
print("PASS firmware keys, wrong mode, pre-held and stale press, DMM fallback")
