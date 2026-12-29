"""PC-rendered scope dashboards. The device only expands bits and adds local status."""
from color21 import encode21
import time
import numpy as np
from PySide6.QtCore import Qt,QRect,QTimer
from PySide6.QtGui import QImage,QPainter,QFont,QPixmap,QColor,QImageReader
from PySide6.QtWidgets import QDialog,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QComboBox,QCheckBox,QFileDialog
from dashboard import METRICS,TEMPLATES,measure,render,validate,standard
from designer import Editor
from engine import demo
from pixel17 import GLYPHS

LAYOUTS={'scope':'Осциллограмма','fft':'Спектр FFT','trend':'История показаний','cards':'Крупные цифры','image':'Моё изображение','custom':'Мой экран'}
DEFAULTS=[('vpp','rms'),('peak','vpp'),('mean','ac'),('rms','peak')]

def raster(title,kind,primary,second,m,history):
    return render(validate(standard(title,kind,primary,second)),m,{primary:history})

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
        self.color=False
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
        self.edit=QPushButton('Конструктор экрана')
        self.edit.setObjectName('go')
        self.edit.clicked.connect(self.open_editor)
        v.addWidget(self.edit)
        self.custom=validate(TEMPLATES['Два графика'])
        self.previous=[]
        self.editor=None
        self.enabled=QCheckBox('Передавать на DST-210 • осциллограф RUN')
        v.addWidget(self.enabled)
        self.note=QLabel()
        self.note.setWordWrap(True)
        self.note.setMinimumHeight(44)
        v.addWidget(self.note)
        self.title=''
        self.picture=None
        self.history={k:[] for k in METRICS}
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
        self.history={k:[] for k in METRICS}

    def choose(self,i):
        self.load.setVisible(i==4)
        self.change()
        for k,b in enumerate(self.fields):
            b.setEnabled(i<4)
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
        self.color=False
        self.support=False
        self.latest=None
        self.history={k:[] for k in METRICS}
        self.picture=None
        self.previous.clear()
        self.custom=validate(TEMPLATES['Два графика'])
        if self.editor:
            self.editor.close()
            self.editor.deleteLater()
            self.editor=None
        self.kind.setCurrentIndex(0)
        self.title=''
        self.canvas.setText('Жду осциллограмму')

    def feed(self,ts,m):
        if m.get('kind')!='full':self.latest=(ts,m)

    def open_editor(self):
        if self.editor is None:self.editor=Editor(self)
        self.editor.show()
        self.editor.raise_()
        self.editor.draw()

    def current_widgets(self):
        if self.kind.currentIndex()==5:return self.custom
        if self.kind.currentIndex()==4:return TEMPLATES['Сигнал']
        args=self.layout_data()
        title=self.title or self.kind.currentText()
        return validate(standard(title,args['layout'],args['primary'],args['secondary']))

    def result(self):
        j=self.w.board.j
        if j and self.w.board.owner==self.w.bridge.session and j.steps:return j.steps[-1]
        return None

    def probe(self):
        j=self.w.board.j
        if j and self.w.board.owner==self.w.bridge.session and j.stage in ('waiting','retry'):
            lead='V' if j.current['mode']=='dmm' else 'ЩУП'
            return f"GND: {j.info['ground']}  {lead}: {j.current['point']}"

    def preview_data(self,widgets):
        source='ДЕМО'
        if self.latest:
            ts,m=self.latest
            if self.w.mode=='usb':source=f'USB  •  {max(0,time.time()-ts):.1f} с назад'
            elif self.w.mode=='file':source='АРХИВ'
        else:m=next(demo(0))
        color=self.color or self.w.mode!='usb'
        inks=np.zeros((12,32),dtype='u1') if color else None
        img=render(validate(widgets),m,self.history,self.result(),self.probe(),inks)
        return (encode21(img,inks) if color else encode(img))[1],source

    def check_remote(self):
        if not (self.w.bridge.control.isChecked() and self.enabled.isChecked() and self.support
                and self.w.mode=='usb' and self.w.fast and self.w.panel.scope):
            raise ValueError('Нужны осциллограф RUN, передача экрана и разрешение управления')
        if self.w.board.busy() or self.w.driving or self.w.capture:
            raise ValueError('Измерение занято')

    def publish(self,widgets,remote=False):
        if remote:self.check_remote()
        draft=validate(widgets)
        self.previous=(self.previous+[(self.layout_data(),self.picture)])[-10:]
        self.custom=draft
        self.kind.setCurrentIndex(5)
        self.refresh()
        return dict(applied_to_studio=True,widgets=draft,device_delivery='check status.lcd_frames and device_screen')

    def undo(self,remote=False):
        if remote:self.check_remote()
        if not self.previous:raise ValueError('Нет предыдущего экрана')
        args,self.picture=self.previous.pop()
        self.kind.setCurrentIndex(list(LAYOUTS).index(args['layout']))
        if args['layout']=='custom':self.custom=args['widgets']
        else:
            for field,key in zip(self.fields,['primary','secondary']):
                field.setCurrentIndex(list(METRICS).index(args[key]))
        self.title=args.get('title','')
        self.refresh()
        return self.layout_data()

    def layout_data(self):
        if self.kind.currentIndex()==5:return dict(layout='custom',widgets=self.custom)
        return dict(layout=list(LAYOUTS)[self.kind.currentIndex()],primary=list(METRICS)[self.fields[0].currentIndex()],
                    secondary=list(METRICS)[self.fields[1].currentIndex()],title=self.title)

    def apply_ai(self,layout,primary,secondary,title):
        if not self.w.bridge.control.isChecked() or not self.enabled.isChecked() or not self.support:
            raise ValueError('Оператор должен включить экран с ПК и управление MCP')
        if layout not in ('scope','trend','fft','cards') or primary not in METRICS or secondary not in METRICS:
            raise ValueError('Неверная компоновка')
        if type(title)!=str or len(title)>24 or (title and not title.isprintable()):
            raise ValueError('До 24 печатных символов')
        self.previous=(self.previous+[(self.layout_data(),self.picture)])[-10:]
        self.kind.setCurrentIndex(list(LAYOUTS).index(layout))
        for b,key in zip(self.fields,(primary,secondary)):b.setCurrentIndex(list(METRICS).index(key))
        cleaned=''.join(c if c in GLYPHS else '?' for c in title.upper())
        self.title='ИИ '+cleaned[:23] if title else ''
        self.history={k:[] for k in METRICS}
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
        color=self.color or w.mode=='demo'
        inks=None
        if kind=='image':
            if self.picture is None:
                self.canvas.setText('Выберите монохромный рисунок')
                return self.note.setText('Светлые области на тёмном фоне • 160 × 96')
            img=self.picture
        else:
            measured=measure(m)
            if ts!=self.last:
                self.last=ts
                values=measured[0]
                for key,val in values.items():
                    self.history[key].append(val)
                    self.history[key]=self.history[key][-154:]
            if color:inks=np.zeros((12,32),dtype='u1')
            img=render(self.current_widgets(),m,self.history,self.result(),self.probe(),inks,measured)
        raw,preview=encode21(img,inks) if color else encode(img)
        self.canvas.setPixmap(QPixmap.fromImage(preview).scaled(480,288))
        if enabled:
            sender=w.link.lcd
            sender.offer(raw)
            self.note.setText(('16 цветов • ' if color else 'LCD20 • ')+f'Подтверждено кадров   {sender.completed}     •     Ошибки   {sender.failed}'+
                ('     •     Нет свежего подтверждения' if time.monotonic()-sender.last>3 else ''))
        else:self.note.setText('Предпросмотр • для передачи откройте осциллограф RUN на RusXray 2.0 или 2.1.')
