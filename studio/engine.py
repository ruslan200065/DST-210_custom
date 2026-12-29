from wire import Wire
from lcd_wire import Uploader
import time, json, base64, queue, threading, zlib
import serial
import numpy as np

def decode(m):
    b=base64.b64decode(m['d'],validate=True)
    if len(b)!=m['cnt'] or not 0<len(b)<=65536: raise ValueError('Длина кадра')
    return b

def volts(m):
    a=np.frombuffer(decode(m),np.uint8)
    if not (0<m['hz']<=1e9 and .001<=m['perVolt']<=1e6 and 0<=m['zero']<=255 and len(a)>=8): raise ValueError('Калибровка')
    return (a.astype(float)-m['zero'])/m['perVolt']

def spectrum(y,fs):
    w=np.hanning(len(y))
    a=np.abs(np.fft.rfft((y-y.mean())*w))*2/w.sum()
    if len(y)%2==0: a[-1]*=.5
    a[0]=0
    return np.fft.rfftfreq(len(y),1/fs),a

class Capture:
    def __init__(self,m):
        if not 8<=m['cnt']<=65536: raise ValueError('Размер снимка')
        self.meta=m
        self.buf=bytearray()
    def add(self,m):
        b=decode(m)
        if m['cap']!=self.meta['cap'] or m['at']!=len(self.buf) or len(self.buf)+len(b)>self.meta['cnt'] or zlib.crc32(b)!=m['crc']:
            raise ValueError('Повреждён блок снимка')
        self.buf.extend(b)
        if len(self.buf)==self.meta['cnt']:
            return dict(self.meta,t='wave',src='scope',kind='full',d=base64.b64encode(self.buf).decode())

def trusted(m):
    return m.get('t')=='hello' and m.get('proto')==1 and m.get('dev')=='DST-210' and str(m.get('fw','')).startswith('RusXray ')

class Link(threading.Thread):
    def __init__(self,port):
        super().__init__(daemon=True)
        self.port=port
        self.stop=threading.Event()
        self.rx=queue.Queue(4096)
        self.tx=queue.Queue(64)
        self.error='';self.remote=False
        self.bad=0;self.wire=Wire();self.lcd=Uploader()
    def run(self):
        try:
            with serial.Serial(self.port,115200,timeout=.04,write_timeout=.3) as s:
                buf=b''
                ready=False
                deadline=time.monotonic()+6
                while not self.stop.is_set():
                    if not ready and time.monotonic()>deadline: raise ValueError('Нет приветствия RusXray. Проверьте порт и прошивку.')
                    if ready and not self.tx.empty():
                        cmd=self.tx.get_nowait()
                        s.write((json.dumps(cmd,separators=(',',':'))+'\n').encode())
                        if cmd['do']=='out':self.remote=bool(cmd['hz'])
                    elif ready:
                        line=self.lcd.poll()
                        if line:s.write(line)
                    for m in self.wire.feed(s.read(min(65536,s.in_waiting or 1))):
                        if m.get('t')=='hello':
                            if not trusted(m): raise ValueError('Другой прибор или прошивка')
                            ready=True
                        if ready:
                            if self.lcd.accept(m):continue
                            try: self.rx.put_nowait((time.time(),m))
                            except queue.Full:self.overflow=getattr(self,"overflow",0)+1
                    self.bad=self.wire.bad+self.wire.gaps+getattr(self,'overflow',0)
                if ready and self.remote:
                    s.write(b'{"t":"cmd","id":0,"do":"out","hz":0}\n')
        except Exception as e: self.error=str(e)

def demo(i):
    x=np.arange(1800)*2*np.pi/180+i*.12
    a=np.rint(144+72*np.sin(x)+10*np.sin(3*x+.4)+3*np.sin(11*x)).astype('u1')
    yield dict(t='wave',src='demo',hz=180000,perVolt=50,zero=128,cnt=len(a),d=base64.b64encode(a).decode())
    yield dict(t='meter',pos=1,num=True,count=int(5000+35*np.sin(i*.2)-(570 if i%50==40 else 0)),dp=3,unit='V',ac='DC')
    yield dict(t='bytes',h=f'RX {i:05d}\r\n'.encode().hex())
