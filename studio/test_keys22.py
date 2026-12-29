"""Execute the firmware's event loop with a synthetic physical key and timer."""
from test_lcd import code,root,Path,tempfile,subprocess
from lcd_wire import tiles
main=(root/'main.cpp').read_text(encoding='utf8')
src=code[:code.index('int main()')].replace('int cols=0;', 'int cols=0;bool rxDirty=false;void setTextWrap(bool){}')
src+=r'''
#define DMM_APP
enum{APP_DMM=8,APP_LOG=6,APP_SCOPE=9,APP_TESTER=1};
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
'''
src+=main[main.index('static bool pcLocal='):main.index('namespace Diagnostics {void enter')]
src+=main[main.index('static bool pcRun;'):main.index('void loop() {')]
src+=r'''
int main(){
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
    assert(!panelPoll()&&restored==1&&pcLocal);
}
'''
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/'keys.cpp'
    path.write_text(src,encoding='utf8')
    exe=path.with_suffix('.exe')
    subprocess.run(['g++','-std=c++17','-I',str(root),str(path),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],input=b''.join(line for _,line in tiles(123,bytes(2304),None,8,8001)),check=True)
print('PASS firmware keys, wrong mode, pre-held and stale press, DMM fallback')
