"""PC-rendered scope dashboards. The device only expands bits and adds local status."""
import time
import numpy as np
from PySide6.QtCore import Qt,QRect,QTimer
from PySide6.QtGui import QImage,QPainter,QFont,QPixmap,QColor,QImageReader
from PySide6.QtWidgets import QDialog,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QComboBox,QCheckBox,QFileDialog
from engine import volts,spectrum,decode

LAYOUTS={'scope':'Осциллограмма','fft':'Спектр FFT','trend':'История показаний','cards':'Крупные цифры','image':'Моё изображение'}
METRICS={'vpp':'Размах','rms':'СКЗ','mean':'Среднее','ac':'СКЗ AC','peak':'Пик FFT','min':'Минимум','max':'Максимум'}
DEFAULTS=[('vpp','rms'),('peak','vpp'),('mean','ac'),('rms','peak')]

def font(n,bold=False):
    f=QFont('Segoe UI')
    f.setBold(bold)
    f.setPixelSize(n)
    return f

def raster(title,kind,primary,second,m,history):
    y=volts(m)
    hz=m['hz']
    f,a=spectrum(y,hz)
    k=int(a.argmax())
    values=dict(vpp=np.ptp(y),mean=y.mean(),rms=np.sqrt(np.mean(y*y)),ac=y.std(),
                peak=f[k] if a[k]>1e-8 else 0,min=y.min(),max=y.max())
    def value(key):
        v=values[key]
        if key=='peak':return ('%.4g кГц'%(v/1000) if v>=1000 else '%.4g Гц'%v) if v else '—'
        return ('%.4g мВ'%(v*1000) if abs(v)<.1 else '%.4g В'%v)
    raw=decode(m)
    clipped=min(raw)<=1 or max(raw)>=254
    img=QImage(160,96,QImage.Format_Grayscale8)
    img.fill(0)
    p=QPainter(img)
    try:
        p.setPen(Qt.white)
        def text(x,y,w,h,txt,n):
            while n>8:
                p.setFont(font(n,True))
                if p.fontMetrics().horizontalAdvance(txt)<=w:break
                n-=1
            p.setFont(font(n,True))
            p.drawText(QRect(x,y,w,h),Qt.AlignLeft|Qt.AlignVCenter,p.fontMetrics().elidedText(txt,Qt.ElideRight,w))
        text(3,0,154,16,'ПЕРЕГРУЗКА АЦП' if clipped else title,12)
        text(3,16,154,25,METRICS[primary]+'  '+value(primary),20)
        if kind=='cards':
            text(3,45,154,32,METRICS[second]+'  '+value(second),20)
        else:
            z=y
            if kind=='fft':z=20*np.log10(np.maximum(a[1:],1e-6))
            if kind=='trend':z=np.array(history)
            if len(z):
                lo,hi=float(z.min()),float(z.max())
                if hi-lo<1e-8:hi+=.5;lo-=.5
                if kind=='fft':lo=hi-65
                for x in range(3,158,19):
                    for row in (44,61,78):p.drawPoint(x,row)
                prev=None
                for x in range(154):
                    i=x*len(z)//154
                    b=z[i:max(i+1,(x+1)*len(z)//154)]
                    top=round(78-34*(float(b.max())-lo)/(hi-lo))
                    bot=round(78-34*(float(b.min())-lo)/(hi-lo))
                    if kind=='fft':p.drawLine(x+3,min(78,top),x+3,78)
                    else:
                        p.drawLine(x+3,top,x+3,bot)
                        if prev is not None:p.drawLine(x+2,prev,x+3,top)
                        prev=bot
        tail=f'{len(y)*1000/hz:.3g} мс'
        if kind=='fft':tail=f'{hz/2000:.3g} кГц'
        if kind=='trend':tail=f'{len(history)} точ.'
        if kind=='cards':tail=f'{hz/1000:.4g} квыб/с'
        text(3,81,154,15,(METRICS[second]+' '+value(second)+'   ' if kind!='cards' else '')+tail,11)
    finally:p.end()
    return img

def encode(img):
    pixels=np.frombuffer(img.constBits(),dtype=np.uint8,count=160*96).reshape(96,160)
    raw=np.packbits(pixels>=95,axis=1).tobytes()
    rgb=np.zeros((96,160,3),dtype='u1')
    rgb[:17]=[72,229,194]
    rgb[17:42]=[222,234,247]
    rgb[42:81]=[72,229,194]
    rgb[81:]=[255,188,99]
    rgb[pixels<95]=[8,17,29]
    return raw,QImage(rgb.data,160,96,480,QImage.Format_RGB888).copy()

class Desktop(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.support=False
        self.setWindowTitle('RusXray  /  Экран с ПК')
        self.setFixedWidth(530)
        v=QVBoxLayout(self)
        v.setContentsMargins(22,16,22,18)
        heading=QLabel('Экран с ПК')
        heading.setObjectName('brand')
        v.addWidget(heading)
        self.canvas=QLabel('Жду осциллограмму')
        self.canvas.setFixedSize(480,288)
        self.canvas.setAlignment(Qt.AlignCenter)
        self.canvas.setStyleSheet('background:#08111d')
        v.addWidget(self.canvas)
        self.kind=QComboBox()
        self.kind.addItems(list(LAYOUTS.values()))
        row=QHBoxLayout()
        row.addWidget(self.kind)
        self.fields=[]
        for _ in range(2):
            box=QComboBox()
            box.addItems(list(METRICS.values()))
            self.fields.append(box)
            row.addWidget(box)
        v.addLayout(row)
        self.load=QPushButton('Выбрать PNG или BMP')
        self.load.clicked.connect(self.open_image)
        v.addWidget(self.load)
        self.enabled=QCheckBox('Передавать на DST-210 • осциллограф RUN')
        v.addWidget(self.enabled)
        self.note=QLabel()
        self.note.setWordWrap(True)
        self.note.setMinimumHeight(44)
        v.addWidget(self.note)
        self.title=''
        self.picture=None
        self.history=[]
        self.latest=None
        self.last=0
        self.kind.currentIndexChanged.connect(self.choose)
        for field in self.fields:field.currentIndexChanged.connect(self.change)
        self.enabled.toggled.connect(self.switch)
        self.choose(0)
        self.timer=QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

    def change(self):
        self.title=''
        self.history=[]

    def choose(self,i):
        self.load.setVisible(i==4)
        self.change()
        for k,b in enumerate(self.fields):
            b.setEnabled(i!=4)
            if i<4:b.setCurrentIndex(list(METRICS).index(DEFAULTS[i][k]))

    def open_image(self):
        path=QFileDialog.getOpenFileName(self,'Выберите локальный рисунок','','Изображение (*.png *.bmp)')[0]
        if not path:return
        reader=QImageReader(path)
        size=reader.size()
        if not size.isValid() or size.width()*size.height()>16000000:return self.note.setText('Неверный размер')
        img=reader.read()
        if img.isNull():return self.note.setText('Не удалось прочитать файл')
        self.picture=QImage(160,96,QImage.Format_Grayscale8)
        self.picture.fill(0)
        scaled=img.scaled(160,96,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        p=QPainter(self.picture)
        p.drawImage((160-scaled.width())//2,(96-scaled.height())//2,scaled)
        p.end()

    def switch(self,on):
        if not on and self.w.link and self.support:self.w.link.lcd.offer(None)
        self.w.desktopButton.setText('ПК → экран • ВКЛ' if on else 'ПК → экран')

    def clear(self):
        self.enabled.setChecked(False)
        self.support=False
        self.latest=None
        self.history=[]
        self.picture=None
        self.kind.setCurrentIndex(0)
        self.title=''
        self.canvas.setText('Жду осциллограмму')

    def feed(self,ts,m):
        if m.get('kind')!='full':self.latest=(ts,m)

    def layout_data(self):
        return dict(layout=list(LAYOUTS)[self.kind.currentIndex()],primary=list(METRICS)[self.fields[0].currentIndex()],
                    secondary=list(METRICS)[self.fields[1].currentIndex()],title=self.title)

    def apply_ai(self,layout,primary,secondary,title):
        if not self.w.bridge.control.isChecked() or not self.enabled.isChecked() or not self.support:
            raise ValueError('Оператор должен включить экран с ПК и управление MCP')
        if layout not in ('scope','trend','fft','cards') or primary not in METRICS or secondary not in METRICS:
            raise ValueError('Неверная компоновка')
        if type(title)!=str or len(title)>24 or (title and not title.isprintable()):
            raise ValueError('До 24 печатных символов')
        self.kind.setCurrentIndex(list(LAYOUTS).index(layout))
        for b,key in zip(self.fields,(primary,secondary)):b.setCurrentIndex(list(METRICS).index(key))
        self.title='ИИ • '+title if title else ''
        self.history=[]
        return dict(**self.layout_data(),applied_to_studio=True,device_delivery='check status.lcd_frames')

    def refresh(self):
        w=self.w
        enabled=self.enabled.isChecked()
        if not self.isVisible() and not enabled:return
        allowed=bool(self.support and w.fast and w.ready and w.link and w.panel.scope)
        self.enabled.setEnabled(allowed)
        if enabled and not allowed:
            self.enabled.setChecked(False)
            enabled=False
        if w.mode not in ('demo','usb'):return self.note.setText('Подключите DST-210 или включите демо.')
        if not self.latest or time.time()-self.latest[0]>1.2 or w.driving or w.capture or w.board.busy():
            self.canvas.setText('Передача приостановлена')
            return self.note.setText('Нужны свежие кадры RUN без генерации и активной проверки.')
        ts,m=self.latest
        args=self.layout_data()
        kind=args['layout']
        if kind=='image':
            if self.picture is None:
                self.canvas.setText('Выберите монохромный рисунок')
                return self.note.setText('Светлые области на тёмном фоне • 160 × 96')
            img=self.picture
        else:
            if ts!=self.last:
                self.last=ts
                y=volts(m)
                f,a=spectrum(y,m['hz'])
                self.history.append(dict(vpp=np.ptp(y),mean=y.mean(),rms=np.sqrt(np.mean(y*y)),ac=y.std(),
                    peak=f[a.argmax()],min=y.min(),max=y.max())[args['primary']])
                self.history=self.history[-154:]
            img=raster(self.title or LAYOUTS[kind],kind,args['primary'],args['secondary'],m,self.history)
        raw,preview=encode(img)
        self.canvas.setPixmap(QPixmap.fromImage(preview).scaled(480,288))
        if enabled:
            sender=w.link.lcd
            sender.offer(raw)
            self.note.setText(f'Подтверждено кадров   {sender.completed}     •     Ошибки   {sender.failed}'+
                ('     •     Нет свежего подтверждения' if time.monotonic()-sender.last>3 else ''))
        else:self.note.setText('Предпросмотр • для передачи откройте осциллограф RUN на RusXray 2.0.')
