"""Exercise the actual firmware parser, CRC, pixel renderer and local fallback."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import subprocess
import tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication
from engine import demo
from lcd_panel import raster,encode
from lcd_wire import packets,Uploader

app=QApplication([])
root=Path(__file__).resolve().parents[1]/'src/app'
link=(root/'Link.cpp').read_text(encoding='utf8')
scope=(root/'Scope.cpp').read_text(encoding='utf8')
code=r'''
#include <cstdio>
#include <cstdlib>
#include <cassert>
#include "Screen20.h"
uint32_t clockNow=10;
uint32_t millis(){return clockNow;}
int g_state=1,g_ap=0;
enum{RUNNING=1,A_OFF=0};
bool g_lineOn,g_barOn,g_footOn,g_zeroOn;
int g_lyWas;
namespace Lab { bool active(){return false;} }
struct {unsigned short bg=0,barHi=1,text=2,trace=3,mark=4;} TH;
struct Lcd{
    int cols=0;
    unsigned char data[1920]={};
    void setTextSize(int){}
    void setTextColor(int,int){}
    void setCursor(int,int){}
    void print(const char*){}
    void fillRect(int,int,int,int,int){}
    void pushColumn(int x,int y,int h,uint16_t* p){
        assert(x==cols++ && y==16 && h==192);
        for(int i=0;i<h;i+=2){
            assert(p[i]==p[i+1]);
            if(p[i])data[i/2*20+x/16]|=128>>((x/2)&7);
        }
    }
};
namespace Link {
bool fast(){return true;}
''' + link[link.index('static const char* find('):link.index('#ifdef LINK_UART3',link.index('static const char* find('))]+'}\n'
code+=scope[scope.index('static Screen20::Frame'):scope.index('bool command(const char* what')]
code+=scope[scope.index('static bool paintDesktop('):scope.index('void poll(Lcd& tft, uint8_t ok)')]
code+=r'''
int main(){
    char s[200];Lcd t;bool redraw=false;
    while(fgets(s,sizeof s,stdin)){
        bool ok=lcdCommand(s);
        printf("%d",int(ok));
        paintDesktop(t,redraw);
    }
    if(t.cols){
        assert(t.cols==320);
        clockNow+=3001;
        assert(!paintDesktop(t,redraw) && redraw);
        for(auto c:t.data)printf("%02x",c);
    }
}
'''
with tempfile.TemporaryDirectory() as td:
    src=Path(td)/'test.cpp'
    src.write_text(code,encoding='utf8')
    exe=Path(td)/'test.exe'
    subprocess.run(['g++','-std=c++17','-I',str(root),str(src),'-o',str(exe)],check=True)
    def run(lines):
        return subprocess.check_output([str(exe)],input=b''.join(lines))
    for style in ('scope','trend','fft','cards'):
        data,_=encode(raster('Проверка',style,'peak','mean',next(demo(0)),[1,2,3,4]))
        assert 0<sum(data)<1920*255
        lines=[l for _,l in packets(50000000,data)]
        assert all(len(l)<=200 for l in lines)
        assert run(lines)==b'1'*21+data.hex().encode()
        assert len(run(lines[:8]+lines[9:]))==20
        corrupt=list(lines)
        pos=corrupt[1].index(b'"d":"')+5
        corrupt[1]=corrupt[1][:pos]+(b'A' if corrupt[1][pos]!=65 else b'B')+corrupt[1][pos+1:]
        assert run(corrupt)==b'1'*20+b'0'
        assert run([lines[0],lines[0].replace(b'"d":"',b'"d":"!')])==b'10'
    u=Uploader()
    u.offer(data)
    for i in range(21):
        assert u.poll() and u.poll() is None
        u.accept(dict(t='ack',id=u.waiting,ok=True))
    assert u.completed==1
    u.offer(data)
    u.poll()
    u.deadline=0
    assert u.poll() is None and u.failed==1
    u.offer(None)
    assert b'"p":21' in u.poll()
print('PASS four layouts through C++ LCD, pixels, dropped/corrupt data, timeout, ACK and release')
