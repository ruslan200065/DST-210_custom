"""Stop-and-wait LCD uploads. Only the serial thread touches the current transaction."""
import base64
import json
import queue
import time
import zlib

def packets(seq,raw):
    if raw is not None and len(raw)!=1920:raise ValueError('LCD size')
    for p in (range(21) if raw is not None else (21,)):
        msg=dict(t='cmd',id=-(seq*32+p),do='lcd',f=seq,p=p)
        if p<20:msg['d']=base64.b64encode(raw[p*96:p*96+96]).decode('ascii')
        if p==20:msg['crc']=zlib.crc32(raw)&0x7fffffff
        line=json.dumps(msg,separators=(',',':')).encode('ascii')+b'\n'
        if len(line)>200:raise ValueError('LCD packet')
        yield msg['id'],line

class Uploader:
    def __init__(self):
        self.mail=queue.Queue(1)
        self.seq=self.completed=self.failed=0
        self.current=self.waiting=None
        self.stop=False
        self.last=0

    def offer(self,raw):
        try:self.mail.get_nowait()
        except queue.Empty:pass
        self.mail.put_nowait(raw)

    def poll(self):
        now=time.monotonic()
        if self.waiting is not None:
            if now<self.deadline:return
            self.failed+=1
            self.waiting=self.current=None
        if not self.current:
            try:raw=self.mail.get_nowait()
            except queue.Empty:return
            self.seq=self.seq%50000000+1
            self.current=packets(self.seq,raw)
            self.stop=raw is None
        self.waiting,line=next(self.current)
        self.deadline=now+.65
        return line

    def accept(self,m):
        if m.get('t')!='ack' or m.get('id',0)>=0:return False
        if self.waiting==m['id']:
            p=-self.waiting%32
            self.waiting=None
            if not m.get('ok'):
                self.failed+=1
                self.current=None
            elif p>=20:
                self.current=None
                if not self.stop:
                    self.completed+=1
                    self.last=time.monotonic()
        return True
