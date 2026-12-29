import base64
import json
import queue
import sys
import time
from collections import deque

import numpy as np
import protocols
from analysis11 import Trap, fit, report, waterfall
from assistant_bridge import Bridge
from board_panel import BoardPanel
from chart import Chart, gold, mint
from engine import Capture, decode, frame_spectrum, volts
from lcd_panel import Desktop
from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtGui import (
    QFontDatabase,
    QImage,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QWidget,
)
from remote import Panel
from serial.tools.list_ports import comports
from simulator import demo
from smart22 import inspect_input, learn
from transport import Link, trusted
from version import STUDIO_VERSION


def button(name, fn):
    b = QPushButton(name)
    b.clicked.connect(lambda: fn())
    return b


class Studio(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"RusXray Studio   /   {STUDIO_VERSION}   •   DST-210")
        self.resize(1260, 790)
        self.setStyleSheet("""
        QWidget{background:#08111d;color:#dce8f7;font:10pt 'Segoe UI'}
        QPushButton,QComboBox,QLineEdit{background:#162638;border:1px solid #243a51;border-radius:6px;padding:7px 12px}
        QPushButton:hover{border-color:#48e5c2}
        QPushButton:disabled{color:#657689}
        #go{background:#48e5c2;color:#071822;font-weight:bold}
        #brand{font: bold 16pt 'Segoe UI';color:#48e5c2}
        #stat{background:#132234;border-radius:7px;padding:12px}
        QTabBar::tab{padding:10px 11px;color:#91a7bd;border-bottom:2px solid #243448}
        QTabBar::tab:selected{color:#48e5c2;border-bottom-color:#48e5c2}
        QPlainTextEdit{font:11pt Consolas;background:#0c1623;padding:12px;border:0}
        QSlider::groove:horizontal{background:#263d53;height:5px}
        QSlider::handle:horizontal{background:#48e5c2;width:13px;margin:-4px 0;border-radius:6px}
        """)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 12, 18, 10)
        v.setSpacing(6)

        def row(*widgets):
            h = QHBoxLayout()
            v.addLayout(h)
            for w in widgets:
                if w is None:
                    h.addStretch()
                else:
                    h.addWidget(w, 1 if w is getattr(self, "note", None) else 0)

        self.link = self.file = self.capture = None
        self.mode = ""
        self.ready = False
        self.seq = 0
        brand = QLabel("RusXray  /  Studio")
        brand.setObjectName("brand")
        self.status = QLabel("Автономно")
        self.port = QComboBox()
        self.refresh()
        self.go = button("Подключить", self.connect_port)
        self.go.setObjectName("go")
        self.rec = button("●  Запись", self.record)
        row(
            brand,
            None,
            self.status,
            self.port,
            button("Обновить", self.refresh),
            self.go,
            button("Демо", self.demo_mode),
            self.rec,
            button("Открыть", self.load),
        )
        self.target = QComboBox()
        self.target.setMinimumWidth(166)
        for label, t in zip(
            [
                "Осциллограф",
                "Мультиметр",
                "Инспектор",
                "Тестер UART",
                "Меню",
                "Настройки",
                "Регистратор",
                "Питание",
                "Сбои",
                "Снимки",
                "Генератор",
                "FFT",
                "CAN",
                "Декодер",
                "Ёмкость RC",
                "Тестер RC",
            ],
            [
                "scope",
                "dmm",
                "insp",
                "tester",
                "menu",
                "set",
                "logger",
                "power",
                "fault",
                "events",
                "gen",
                "fft",
                "can",
                "decode",
                "capstep",
                "rctest",
            ],
        ):
            self.target.addItem(label, t)
        self.apply = button(
            "Открыть на приборе", lambda: self.panel.openapp(self.target.currentData())
        )
        self.full = button("Загрузить STOP", self.pull)
        self.note = QLabel()
        self.note.setMinimumWidth(60)
        self.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.bridge = Bridge(self)
        self.bridge.button.raise_()
        self.board = BoardPanel(self)
        self.desktop = Desktop(self)
        self.desktopButton = button(
            "ПК → экран",
            lambda: (self.desktop.show(), self.desktop.raise_(), self.desktop.refresh()),
        )
        self.board_button = button("Проверка платы", self.board.open_panel)
        row(
            QLabel("DST-210"),
            self.target,
            self.apply,
            self.full,
            self.note,
            self.desktopButton,
            self.board_button,
            self.bridge.button,
        )
        self.tabs = QTabBar()
        self.tabs.setUsesScrollButtons(True)
        for t in [
            "Осциллограф",
            "Спектр FFT",
            "Мультиметр",
            "UART",
            "События",
            "Спектрограмма",
            "Генератор и АЧХ",
            "Декодер",
            "Диагностика",
            "Пульт",
        ]:
            self.tabs.addTab(t)
        v.addWidget(self.tabs)
        self.cards = [QLabel() for _ in range(4)]
        for w in self.cards:
            w.setObjectName("stat")
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        row(*self.cards)
        self.watch = QCheckBox("Контроль диапазона")
        self.low, self.high = QDoubleSpinBox(), QDoubleSpinBox()
        for w, val in zip((self.low, self.high), (4.75, 5.25)):
            w.setDecimals(4)
            w.setRange(-1e8, 1e8)
            w.setValue(val)
        self.low.valueChanged.connect(self.high.setMinimum)
        self.high.valueChanged.connect(self.low.setMaximum)
        self.low.setMaximum(5.25)
        self.high.setMinimum(4.75)
        self.limits = [
            self.watch,
            QLabel("От"),
            self.low,
            QLabel("до"),
            self.high,
            QLabel("В единицах дисплея   •   Переходы в журнале «События»"),
        ]
        row(*self.limits, None)
        self.chart = Chart()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.chart)
        self.logs = []
        for _ in range(2):
            t = QPlainTextEdit()
            t.setReadOnly(True)
            t.setMaximumBlockCount(10000)
            self.logs.append(t)
            self.stack.addWidget(t)
        self.setup_analysis(row)
        self.panel = Panel(self)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.panel)
        self.stack.addWidget(self.scroll)
        self.quick = []
        for name, op in [("RUN", 1), ("STOP", 2), ("Один кадр", 3), ("Автошкала", 4)]:
            self.quick.append(button(name, lambda n=op: self.panel.control(n)))
        self.remoteButton = button("Пульт DST-210", lambda: self.tabs.setCurrentIndex(9))
        self.quicklabel = QLabel()
        self.inputMode = QComboBox()
        self.inputMode.addItems(["RAW • исходный", "RAW + сглаживание", "RAW + без фона"])
        self.inputMode.setToolTip(
            "Бирюзовый — исходный сигнал. Золотой — обработанная копия. Реальные 50/60 Гц тоже могут ослабнуть в копии."
        )
        self.inputMode.currentIndexChanged.connect(self.draw)
        self.train = button("Запомнить фон", self.learn_input)
        self.inputInfo = QLabel()
        row(self.inputMode, self.train, self.inputInfo, None)
        row(self.remoteButton, *self.quick, self.quicklabel, None)
        v.addWidget(self.stack, 1)
        self.slider = QSlider(Qt.Horizontal)
        self.pause = QCheckBox("Стоп-кадр")
        self.index = QLabel()
        self.zoomclear = button("Сброс масштаба", self.chart.reset)
        self.exportbutton = button("Экспорт", self.export)
        row(
            self.pause,
            self.slider,
            self.index,
            self.zoomclear,
            self.exportbutton,
            button("PNG", self.png),
        )
        self.footer = QLabel()
        v.addWidget(self.footer)
        self.tabs.currentChanged.connect(self.draw)
        self.tabs.currentChanged.connect(lambda _: QTimer.singleShot(0, self.sync))
        self.slider.sliderMoved.connect(lambda _: self.pause.setChecked(True))
        self.slider.valueChanged.connect(self.seek)
        self.pause.toggled.connect(self.follow)
        self.reset()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)

    def setup_analysis(self, row):
        self.ref = None
        self.fast = False
        self.driving = False
        self.trap = None
        self.pending = {}
        self.falls = deque(maxlen=240)
        self.curve = []
        self.sweep = []
        self.rate = ""
        self.runmode = ""
        self.chart.overlay = None
        self.water = QLabel()
        self.water.setAlignment(Qt.AlignCenter)
        self.water.setMinimumSize(400, 200)
        self.water.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.stack.addWidget(self.water)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.stack.addWidget(self.text)
        self.diag = QPlainTextEdit()
        self.diag.setReadOnly(True)
        self.stack.addWidget(self.diag)

        def combo(s):
            c = QComboBox()
            c.addItems(s.split("|"))
            return c

        def num(a, b, v):
            w = QSpinBox()
            w.setRange(a, b)
            w.setValue(v)
            return w

        def dec(v):
            w = QDoubleSpinBox()
            w.setDecimals(3)
            w.setRange(-1000, 1000)
            w.setValue(v)
            return w

        self.controls = {}

        def group(j, *ws):
            self.controls[j] = ws
            row(*ws, None)

        self.over = QCheckBox("Показать эталон")
        self.over.toggled.connect(self.draw)
        self.triglo = dec(-1.5)
        self.trighi = dec(2)
        self.catch = button("Ловить сбой", self.armtrap)
        self.stable = QCheckBox("Стаб. Y")
        self.stable.setToolTip(
            "Минимальная высота шкалы — 16 шагов USB. Снимите галочку для растяжки слабых сигналов."
        )
        self.stable.setChecked(True)
        self.stable.toggled.connect(self.draw)
        group(
            0,
            button("Запомнить эталон", self.remember),
            self.over,
            self.stable,
            QLabel("Сбой вне"),
            self.triglo,
            self.trighi,
            QLabel("В"),
            self.catch,
        )
        self.shape = combo("Синус|Меандр|Треугольник|Пила ↑|Пила ↓")
        self.hz = num(1, 10000, 1000)
        self.mv = num(100, 2800, 1000)
        self.duty = num(5, 95, 50)
        self.startgen = button("Включить", lambda: self.startout(False))
        self.scan = button("Снять АЧХ", lambda: self.startout(True))
        self.off = button("Выкл. OUT", self.shutdown)
        self.abort = QShortcut(QKeySequence("Esc"), self)
        self.abort.activated.connect(lambda: self.shutdown() if self.driving else None)
        group(
            6,
            self.shape,
            QLabel("Гц"),
            self.hz,
            QLabel("мВ п-п"),
            self.mv,
            QLabel("%"),
            self.duty,
            self.startgen,
            self.scan,
            self.off,
        )
        self.protocol = combo("|".join(protocols.NAMES))
        self.baud = num(50, 3000000, 115200)
        self.invert = QCheckBox("Инверсия")
        self.protocol.currentIndexChanged.connect(self.change_protocol)
        self.change_protocol(0)
        self.text.setMaximumBlockCount(2000)
        group(
            7,
            self.protocol,
            QLabel("Бод"),
            self.baud,
            self.invert,
            button("Разобрать кадр", self.unpack),
            button("Поиск CAN", lambda: self.unpack(True)),
            button("Пример CAN", self.samplecan),
        )
        self.profile = combo(
            "Питание • границы мультиметра|Эталон • СКО разности|Сигнал • перегрузка и пропадание"
        )
        self.tol = dec(0.10)
        self.tol.setMinimum(0)
        group(
            8,
            self.profile,
            QLabel("Порог сигнала, В"),
            self.tol,
            button("Выполнить проверку", self.diagnose),
            button("Отчёт TXT", self.export),
        )
        self.text.setPlainText("Выберите кадр на шкале и нажмите «Разобрать кадр».")

    def clear_analysis(self):
        self.falls.clear()
        self.curve = []
        self.sweep = []
        self.pending.clear()
        self.runmode = ""
        self.rate = ""
        self.count11 = 0
        self.clock11 = time.monotonic()
        self.bytes11 = 0
        self.diag.clear()
        self.text.setPlainText("Выберите кадр и нажмите «Разобрать кадр».")
        self.water.clear()
        self.fast = False

    def armtrap(self):
        if self.trap:
            self.trap.file.close()
            self.trap = None
            self.catch.setText("Ловить сбой")
            return
        if self.triglo.value() >= self.trighi.value():
            return self.note.setText("Проверьте границы")
        path = QFileDialog.getSaveFileName(
            self,
            "Новый файл для события",
            time.strftime("fault-%Y%m%d-%H%M%S.jsonl"),
            "JSON Lines (*.jsonl)",
        )[0]
        if path:
            try:
                self.trap = Trap(path, self.triglo.value(), self.trighi.value())
                self.catch.setText("Отменить захват")
            except OSError as e:
                self.note.setText("Нужен новый файл. " + str(e))

    def remember(self):
        if self.frozen:
            self.ref = self.frozen[1]
            self.over.setChecked(True)
            self.draw()

    def change_protocol(self, idx):
        speed = protocols.SPEEDS[idx]
        self.baud.setEnabled(bool(speed))
        if speed:
            self.baud.setValue(speed)
        self.invert.setChecked(idx == 6)
        self.invert.setText("CAN-H" if idx == 0 else "Инверсия")

    def samplecan(self):
        self.protocol.setCurrentIndex(0)
        self.baud.setValue(500000)
        self.invert.setChecked(False)
        raw = protocols.example()
        self.text.setPlainText(
            "ДЕМО    •    Classic CAN    500 кбит/с    •    RX    •    синтетический кадр\n\n"
            + protocols.describe(raw, 6000000, 0, 500000, False)
        )

    def unpack(self, auto=False):
        if not self.frames:
            return self.text.setPlainText(
                "Сначала получите осциллограмму. Для длинной записи используйте «Загрузить STOP»."
            )
        stamp, m = self.frames[min(len(self.frames) - 1, self.slider.value())]
        raw = decode(m)
        rate = m["hz"]
        if auto:
            match = protocols.scan_can(raw, rate)
            if not match:
                return self.text.setPlainText(
                    "Не найден целый кадр Classic CAN с верной CRC. Увеличьте длину захвата или частоту дискретизации."
                )
            self.protocol.setCurrentIndex(0)
            self.baud.setValue(match[0])
            self.invert.setChecked(match[1])
        mode = self.protocol.currentIndex()
        speed = self.baud.value()
        desc = protocols.describe(raw, rate, mode, speed, self.invert.isChecked())
        label = f"{speed} бод" if mode < 10 else ""
        self.text.setPlainText(
            f"{stamp}    {self.protocol.currentText()}   {label}   •   {len(raw)} точек   •   {rate:g} Гц\n\n"
            + desc
        )

    def diagnose(self):
        self.diag.setPlainText(
            ("ДЕМО\n" if self.mode == "demo" else "")
            + report(
                list(self.frames),
                list(self.points),
                self.unit,
                self.profile.currentText(),
                self.low.value(),
                self.high.value(),
                self.ref,
                self.tol.value(),
            )
            + "\n"
            + self.footer.text()
        )

    def startout(self, scan):
        if self.board.busy():
            return self.note.setText("Сначала завершите шаг проверки")
        if self.driving:
            return
        if self.mode != "demo":
            if not self.fast:
                return self.note.setText("Требуется RusXray 1.7")
            if (
                QMessageBox.question(
                    self,
                    "Включение OUT",
                    "Осциллограф должен быть в RUN. Проверьте подключение OUT. Центр 1,55 В, размах "
                    + str(self.mv.value())
                    + " мВ. "
                    + (
                        "Синус 50–10 000 Гц. Настроятся развёртка и диапазон R6."
                        if scan
                        else self.shape.currentText() + " " + str(self.hz.value()) + " Гц."
                    )
                    + " Включить?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
        self.sweep = list(map(int, np.rint(np.geomspace(50, 10000, 32)))) if scan else []
        self.curve = []
        self.driving = True
        self.acktime = self.lastkeep = time.monotonic()
        self.stepout()

    def stepout(self):
        self.want = self.sweep[0] if self.sweep else self.hz.value()
        self.settle = time.monotonic() + 0.14
        self.expire = time.monotonic() + 5
        self.samples = []
        self.sentmv = self.mv.value()
        self.send(
            "out",
            hz=self.want,
            shape=0 if self.sweep else self.shape.currentIndex(),
            span=self.sentmv,
            duty=self.duty.value(),
            adapt=int(bool(self.sweep)),
        )
        self.note.setText(f"OUT   {self.want} Гц")
        self.draw()

    def shutdown(self, msg="OUT • остановка"):
        if self.driving:
            self.send("out", hz=0)
        self.driving = False
        self.sweep = []
        self.note.setText(msg)
        self.draw()

    def service(self):
        now = time.monotonic()
        if self.driving:
            if self.link and now - self.acktime > 2.2:
                self.shutdown("OUT • нет подтверждения от прибора")
            elif self.sweep and now > self.expire:
                self.shutdown("Нет пригодного сигнала. Проверьте диапазон.")
            elif now - self.lastkeep > 0.65:
                self.send("keep")
                self.lastkeep = now
        if now - self.clock11 >= 1:
            amount = self.link.wire.count if self.link else 0
            dt = now - self.clock11
            self.rate = (
                f"{self.count11 / dt:.1f} кадр/с   {(amount - self.bytes11) / dt / 1000:.1f} кБ/с"
            )
            self.bytes11 = amount
            self.clock11 = now
            self.count11 = 0

    def onframe(self, ts, m):
        self.desktop.feed(ts, m)
        self.bridge.frame(ts, m)
        self.count11 += 1
        if self.trap:
            try:
                if self.trap.step(ts, m):
                    self.armtrap()
                    self.note.setText("Событие сохранено")
                elif self.trap.post is not None:
                    self.catch.setText(f"Осталось {self.trap.post}")
            except OSError as e:
                self.armtrap()
                self.note.setText(str(e))
        key = (m["hz"], m["cnt"])
        if key != getattr(self, "bins", None):
            self.falls.clear()
            self.bins = key
        if (
            self.tabs.currentIndex() == 5
            or self.mode == "file"
            or time.monotonic() - getattr(self, "lastfall", 0) > 0.04
        ):
            self.falls.append(waterfall(m))
            self.lastfall = time.monotonic()
        if not self.sweep or time.monotonic() < self.settle:
            return
        hz = m.get("gen", 0)
        if abs(hz - self.want) > max(1, 0.012 * self.want):
            return
        try:
            v = fit(m, hz)
        except ValueError as e:
            self.note.setText(str(e))
            return
        self.samples.append(v)
        if len(self.samples) < 3:
            return
        db = 20 * np.log10(np.median(self.samples) * 1000 / self.sentmv)
        self.curve.append((hz, db))
        self.sweep.pop(0)
        if self.sweep:
            self.stepout()
        else:
            self.shutdown("АЧХ готова • 32 точки")

    def demo_packets(self):
        m, meter, uart = demo(self.i // 4)
        if self.driving:
            hz = self.want
            fs = hz * 90
            x = np.arange(1800) * 2 * np.pi / 90
            shape = 0 if self.sweep else self.shape.currentIndex()
            sig = [
                np.sin(x),
                np.where(x % (2 * np.pi) < self.duty.value() * 0.02 * np.pi, 1.0, -1.0),
                2 / np.pi * np.arcsin(np.sin(x)),
                x / np.pi % 2 - 1,
                1 - x / np.pi % 2,
            ][shape]
            v = sig * self.sentmv / 2000 / np.hypot(1, hz / 2200)
            pv = 100 / max(abs(v).max(), 0.01)
            m.update(
                gen=hz,
                hz=fs,
                perVolt=pv,
                d=base64.b64encode(np.rint(128 + pv * v).astype("u1")).decode(),
            )
        elif self.i // 4 % 50 == 40:
            data = bytearray(decode(m))
            data[200:205] = 250
            m["d"] = base64.b64encode(data).decode()
        self.board.training_data(m, meter)
        return m, meter, uart

    def update_analysis(self, j):
        for tab, controls in self.controls.items():
            for w in controls:
                w.setVisible(tab == j)
        for w in (self.startgen, self.scan):
            w.setEnabled((self.fast or self.mode == "demo") and not self.driving)
        for w in (self.hz, self.shape, self.mv, self.duty):
            w.setEnabled(not self.driving)
        self.off.setEnabled(self.driving)
        self.catch.setEnabled(self.ready or self.mode == "demo")
        self.chart.overlay = None
        self.chart.step = 0
        for widget in (self.inputMode, self.train, self.inputInfo):
            widget.setVisible(j == 0)
        self.inputInfo.clear()
        self.chart.setVisible(j in (0, 1, 2, 6))

    def heat(self):
        if not self.falls:
            return
        z = np.array(self.falls)
        pal = np.array(
            [
                [8, 17, 31],
                [22, 42, 91],
                [44, 92, 167],
                [27, 204, 202],
                [255, 210, 84],
                [255, 72, 69],
            ],
            float,
        )
        rgb = np.stack(
            [np.interp(z, [-90, -65, -45, -30, -15, 10], c) for c in pal.T], axis=-1
        ).astype("u1")
        h, w = z.shape
        img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self.water.setPixmap(
            QPixmap.fromImage(img).scaled(
                self.water.size(), Qt.IgnoreAspectRatio, Qt.FastTransformation
            )
        )
        self.exportdata = (
            "Hz," + ",".join("frame_" + str(i) for i in range(h)),
            (np.arange(w) * (self.bins[1] // 2 + 1) // w) * self.bins[0] / self.bins[1],
            z.T,
        )

    def refresh(self):
        self.port.clear()
        self.port.addItems([p.device for p in comports() if p.vid is not None])
        self.port.setEditable(True)
        self.port.setCurrentIndex(-1)
        self.port.lineEdit().setPlaceholderText("Порт USB")
        self.port.setFixedWidth(102)

    def reset(self):
        self.background = None
        self.analysisCache = None
        self.train.setText("Запомнить фон")
        self.clear_analysis()
        self.frames = deque(maxlen=2000)
        self.points = deque(maxlen=100000)
        self.total = self.lost = self.bad = self.i = self.nbytes = 0
        self.series = None
        self.alarm = False
        self.last_rx = time.monotonic()
        self.unit = ""
        self.first = None
        self.frozen = None
        for t in self.logs:
            t.clear()
        self.pause.setChecked(False)
        self.slider.setRange(0, 0)
        self.chart.reset()
        self.note.clear()
        self.draw()

    def learn_input(self):
        if self.background:
            self.background = None
            self.train.setText("Запомнить фон")
        elif self.frozen:
            try:
                self.background = learn(self.frozen[1])
            except ValueError as e:
                self.note.setText(str(e))
                return
            self.train.setText("Забыть фон")
        self.draw()

    def seek(self, i):
        if self.frames:
            self.frozen = self.frames[min(i, len(self.frames) - 1)]
        self.draw()

    def follow(self, checked):
        if not checked:
            self.slider.setValue(self.slider.maximum())
            self.draw()

    def end(self):
        self.desktop.clear()
        if self.driving:
            self.shutdown()
        if self.trap:
            self.armtrap()
        self.fast = False
        if self.file:
            self.record()
        if self.link:
            self.link.stop.set()
            self.link.join(0.6)
        self.link = None
        self.ready = False
        self.mode = ""
        self.capture = None
        self.panel.clear()
        self.board.interrupt("Источник отключён или сменился")
        self.bridge.clear_source()
        self.go.setText("Подключить")
        self.status.setText("Автономно")
        self.draw()

    def closeEvent(self, e):
        self.end()
        e.accept()

    def connect_port(self):
        if self.link:
            return self.end()
        if not self.port.currentText():
            return self.note.setText("Выберите порт USB")
        self.end()
        self.reset()
        self.link = Link(self.port.currentText())
        self.link.start()
        self.status.setText("Ожидание USB")
        self.go.setText("Отключить")

    def demo_mode(self):
        if self.mode == "demo":
            return self.end()
        self.end()
        self.reset()
        self.mode = "demo"
        self.bridge.refresh()
        self.status.setText("ДЕМО  •  1 кГц")

    def send(self, action, **kw):
        if self.board.busy() and action not in ("get", "rx17") and not self.board.issuing:
            self.note.setText("Сначала прервите активный замер")
            return False
        if self.link and self.ready:
            self.seq += 1
            if action in ("rx17", "out", "keep", "bulk"):
                self.pending[self.seq] = action
            if len(self.pending) > 100:
                self.pending.pop(min(self.pending))
            try:
                self.link.tx.put_nowait(dict(t="cmd", id=self.seq, do=action, **kw))
            except queue.Full:
                self.pending.pop(self.seq, None)
                self.note.setText("Очередь занята")
                return False
            return True

    def pull(self):
        if self.board.busy():
            return
        self.capture = True
        self.deadline = time.monotonic() + 4
        self.send("bulk" if self.fast else "capture")
        self.note.setText("Запрос остановленного кадра…")

    def record(self):
        if self.file:
            try:
                self.file.close()
            except OSError as e:
                self.note.setText(str(e))
            self.file = None
            self.rec.setText("●  Запись")
            return
        path = QFileDialog.getSaveFileName(
            self, "Запись сеанса", "session.jsonl", "JSON Lines (*.jsonl)"
        )[0]
        if path:
            try:
                self.file = open(path, "w", encoding="utf8", buffering=1)
            except OSError as e:
                return self.note.setText(str(e))
            self.rec.setText("■  Завершить")

    def load(self):
        path = QFileDialog.getOpenFileName(self, "Открыть сеанс", "", "JSON Lines (*.jsonl)")[0]
        if not path:
            return
        self.end()
        self.reset()
        self.mode = "file"
        self.status.setText("АРХИВ")
        try:
            with open(path, "rb") as f:
                for i, line in enumerate(f):
                    try:
                        ts, m = json.loads(line)
                        self.accept(float(ts), m)
                    except Exception:
                        self.bad += 1
                    if i % 2000 == 0:
                        self.note.setText(f"Прочитано {i} пакетов")
                        QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
        except OSError as e:
            self.note.setText(str(e))
            return
        self.note.setText("Архив загружен")
        self.capture = None
        self.sync()
        self.bridge.refresh()

    def _handshake(self, ts, stamp, m):
        self.desktop.multi = "panel22" in m.get("caps", [])
        if self.desktop.multi:
            self.desktop.kind.setCurrentIndex(6)
        self.desktop.color = "lcd21" in m.get("caps", [])
        self.desktop.support = "lcd20" in m.get("caps", [])
        self.firmware = m["fw"]
        self.fast = False
        self.ready = True
        self.status.setText(m["fw"])
        self.mode = "usb"
        self.bridge.refresh()
        if "rx17" in m.get("caps", []):
            self.send("rx17", enable=1)

    def _capture_block(self, ts, stamp, m):
        frame = self.capture.add(m)
        if frame:
            self.capture = None
            volts(frame)
            self.frames.append((stamp, frame))
            self.onframe(ts, frame)
            self.note.setText("Снимок проверен • CRC32")
            if self.link:
                self.pause.setChecked(False)
                self.sync()
                self.pause.setChecked(True)
        elif self.link:
            self.deadline = time.monotonic() + 4
            if not self.fast:
                self.send("capture", **{"from": len(self.capture.buf)})
            self.note.setText(f"Получено {len(self.capture.buf)} отсчётов")

    def _meter_sample(self, ts, stamp, m):
        unit = f"{m['unit']} {m.get('ac', '')}".strip()
        if (unit, m["pos"]) != getattr(self, "series", None):
            self.alarm = False
            self.points.clear()
            self.series = (unit, m["pos"])
            self.unit = unit
        if m["num"]:
            y = m["count"] / 10 ** int(m["dp"])
            if not self.points:
                self.first = ts
            self.points.append((ts - self.first, y))
            if self.watch.isChecked():
                lo, hi = self.low.value(), self.high.value()
                alarm = y < lo or y > hi
                if alarm != self.alarm:
                    msg = "ВНЕ ДОПУСКА" if alarm else "Норма"
                    self.logs[1].appendPlainText(
                        f"{stamp}   {msg}   {y:g} {unit}   [{lo:g}, {hi:g}]"
                    )
                self.alarm = alarm
            else:
                self.alarm = False
        else:
            self.logs[1].appendPlainText(stamp + "   " + str(m.get("lcd", "—")))

    def accept(self, ts, m):
        t = m["t"]
        stamp = time.strftime("%H:%M:%S", time.localtime(ts)) + f".{int(ts * 1000) % 1000:03d}"
        self.last_rx = time.monotonic()
        if hasattr(self, "desktop"):
            self.desktop.receive(ts, m)
        if t == "hello" and self.ready:
            self.board.interrupt("Повторная инициализация USB")
        if self.link and t in ("hello", "screen", "ctl", "state", "ack"):
            internal = t == "ack" and m.get("id") in self.panel.req
            self.panel.accept(m)
            self.bridge.observe(ts, m)
            if internal:
                return
        else:
            self.bridge.observe(ts, m)
        if t in ("screen", "ctl"):
            return
        if self.file:
            try:
                self.file.write(json.dumps([ts, m], ensure_ascii=False) + "\n")
            except OSError as e:
                self.record()
                self.note.setText(str(e))
        self.total += 1
        if t == "hello" and self.link and trusted(m):
            self._handshake(ts, stamp, m)
        elif t == "tick":
            self.lost = m["lost"]
        elif t == "capture" and (self.capture is True or self.mode == "file"):
            self.capture = Capture(m)
            if self.link and not self.fast:
                self.send("capture", **{"from": 0})
        elif t == "capdata" and isinstance(self.capture, Capture):
            self._capture_block(ts, stamp, m)
        elif t == "wave":
            volts(m)
            self.frames.append((stamp, m))
            self.onframe(ts, m)
        elif t == "meter" and "num" not in m:
            self.logs[1].appendPlainText(stamp + "   " + str(m))
        elif t == "meter":
            self._meter_sample(ts, stamp, m)
        elif t == "bytes":
            b = bytes.fromhex(m["h"])
            self.nbytes += len(b)
            self.logs[0].appendPlainText(
                stamp
                + "   "
                + b.hex(" ").upper()
                + "   │   "
                + "".join(chr(c) if 32 <= c < 127 else "·" for c in b)
            )
        elif t == "frame" and m.get("src") == "bus19":
            self.text.appendPlainText(
                f"{stamp}  {m['proto']:<12} #{m['count']:<6} {m['title']:<15} {m['hex']:<24} {m['info']}"
            )
        elif t in ("ack", "insp", "state", "hello", "frame", "trigger"):
            if t == "ack" and self.link:
                action = self.pending.pop(m.get("id"), None)
                if action == "rx17":
                    self.fast = bool(m.get("ok"))
                    if self.fast:
                        self.status.setText(
                            "USB • " + (self.firmware.split()[-1] if self.panel.support else "RX17")
                        )
                        self.send("get", what="state")
                if action in ("keep", "out"):
                    if m.get("ok"):
                        self.acktime = time.monotonic()
                    elif self.driving:
                        self.shutdown("OUT отклонён. Нужен RUN, местный генератор выкл.")
                    return
            self.logs[1].appendPlainText(stamp + "   " + json.dumps(m, ensure_ascii=False))
            if t == "ack" and not m.get("ok") and self.capture:
                self.capture = None
                self.note.setText("Отказ прибора. Для снимка нажмите STOP.")

    def tick(self):
        self.service()
        if not self.board.busy():
            self.panel.service()
        changed = False
        if self.mode == "demo":
            self.i += 1
            if self.i % 4 == 1 or self.driving:
                for m in self.demo_packets():
                    self.accept(time.time(), m)
                changed = True
        if self.link:
            for _ in range(500):
                try:
                    ts, m = self.link.rx.get_nowait()
                except queue.Empty:
                    break
                try:
                    self.accept(ts, m)
                except Exception as e:
                    self.bad += 1
                    self.note.setText(str(e))
                    self.capture = None
                changed = True
            if self.ready and time.monotonic() - self.last_rx > 8:
                self.end()
                self.note.setText("Нет данных USB более 8 с")
                return
            if self.link.error:
                msg = self.link.error
                self.end()
                self.note.setText(msg[:72])
                self.note.setToolTip(msg)
            elif self.capture and time.monotonic() > self.deadline:
                self.capture = None
                self.note.setText("Нет ответа. Повторите после STOP.")
        if changed and (
            self.tabs.currentIndex() != 9 or time.monotonic() - getattr(self, "last_ui", 0) > 0.18
        ):
            self.last_ui = time.monotonic()
            self.sync()

    def sync(self):
        self.slider.blockSignals(True)
        self.slider.setMaximum(max(0, len(self.frames) - 1))
        if not self.pause.isChecked():
            self.slider.setValue(self.slider.maximum())
        elif self.frozen and self.frames:
            self.slider.setValue(
                next((i for i, f in enumerate(self.frames) if f is self.frozen), 0)
            )
        self.slider.blockSignals(False)
        self.draw()

    def draw(self, *args):
        j = self.tabs.currentIndex()
        for w in self.limits:
            w.setVisible(j == 2)
        self.apply.setEnabled(self.ready)
        self.full.setEnabled(self.ready and not self.capture)
        self.rec.setEnabled(self.ready or self.mode == "demo")
        self.stack.setCurrentIndex([0, 0, 0, 1, 2, 3, 0, 4, 5, 6][j])
        for w in [
            *self.cards,
            self.pause,
            self.slider,
            self.index,
            self.zoomclear,
            self.exportbutton,
        ]:
            w.setVisible(j != 9)
        self.remoteButton.setVisible(j in (0, 1, 2))
        for b in self.quick:
            b.setVisible(j in (0, 1))
            b.setEnabled(
                self.panel.scope
                and self.panel.support
                and self.fast
                and not self.panel.dirty
                and not self.capture
                and not self.sweep
            )
        self.quicklabel.setVisible(j in (0, 1))
        self.quicklabel.setText(self.panel.summary.text() if self.ready else "")
        if j == 9:
            self.panel.refresh()
        self.update_analysis(j)
        self.slider.setEnabled(j in (0, 1, 7))
        self.pause.setEnabled(j in (0, 1, 7))
        self.index.setText(
            f"{self.slider.value() + 1 if self.frames else 0} / {len(self.frames)}"
            if j in (0, 1, 7)
            else ""
        )
        info = ["Пакеты", "Кадры", "Показания", "Байты UART"]
        vals = [self.total, len(self.frames), len(self.points), self.nbytes]
        foot = "Ожидание данных выбранного режима"
        self.exportdata = None
        if j < 2 and self.frames:
            if not self.pause.isChecked() or not self.frozen or self.sender() is self.slider:
                self.frozen = self.frames[min(self.slider.value(), len(self.frames) - 1)]
            stamp, m = self.frozen
            y = volts(m)
            fs = m["hz"]
            f, a = frame_spectrum(m)
            k = int(a.argmax())
            peak = f[k]
            if 0 < k < len(a) - 1:
                l, c, r = a[k - 1 : k + 2]
                if l + r < 2 * c:
                    peak += 0.5 * (l - r) / (l + r - 2 * c) * f[1]
            info = ["Пик FFT", "Размах", "СКЗ", "Среднее"]
            vals = [
                f"{peak:.6g} Гц" if k else "—",
                f"{np.ptp(y):.5g} В",
                f"{np.sqrt(np.mean(y * y)):.5g} В",
                f"{y.mean():.5g} В",
            ]
            foot = f"{stamp}    •    {m.get('src', '')}    •    {len(y)} точек    •    {fs:g} отсч./с    •    {m.get('coupling', '').upper()}"
            if j == 0:
                x = np.arange(len(y)) * 1e6 / fs
                if self.stable.isChecked():
                    self.chart.step = 1 / m["perVolt"]
                if np.ptp(y) * m["perVolt"] < 1.01:
                    info[0] = "Размах ≤ 1 шага USB"
                    vals[0] = f"{1000 / m['perVolt']:.4g} мВ/шаг"
                if self.over.isChecked() and self.ref:
                    if (
                        self.ref["hz"] == fs
                        and self.ref["cnt"] == len(y)
                        and self.ref.get("coupling") == m.get("coupling")
                    ):
                        self.chart.overlay = volts(self.ref)
                        info[3] = "СКО разности"
                        vals[3] = f"{np.sqrt(np.mean((y - self.chart.overlay) ** 2)):.5g} В"
                    else:
                        foot = "Эталон • несовместимая развёртка или связь"
                color = mint
                if not self.over.isChecked():
                    mode = self.inputMode.currentIndex()
                    prior = getattr(self, "analysisCache", None)
                    if prior is None or prior[0] is not m or prior[1:3] != (mode, self.background):
                        self.analysisCache = (
                            m,
                            mode,
                            self.background,
                            inspect_input(m, self.background, mode == 2),
                        )
                    hint, filtered = self.analysisCache[3]
                    label = "RAW"
                    if hint["pickup_possible"]:
                        color = "#72baa9"
                        label = f"Возможна наводка {hint['line_hz']} Гц • " + (
                            "фон совпал" if hint["background_match"] else "проверьте щуп"
                        )
                    if mode:
                        self.chart.overlay = filtered
                        label += " • золото — " + (
                            "без фона" if mode == 2 and hint["background_match"] else "сглаживание"
                        )
                    self.inputInfo.setText(label)
                self.chart.data(x, y, "мкс", "В", color)
                self.exportdata = ("time_us,voltage_V", x, y)
            else:
                z = 20 * np.log10(np.maximum(a, 1e-6))
                self.chart.data(f, z, "Гц", "дБ / 1 В", gold)
                self.exportdata = ("Hz,peak_V", f, a)
                info[1:] = ["Амплитуда пика", "Шаг FFT", "Окно"]
                vals[1:] = [f"{a[k]:.5g} В", f"{f[1]:.5g} Гц", "Ханна"]
        elif j == 2 and self.points:
            x, y = np.array(self.points).T
            self.chart.data(x, y, "с", self.unit, mint)
            info = ["Последнее", "Минимум", "Максимум", "Среднее"]
            vals = [f"{v:.6g} {self.unit}" for v in (y[-1], min(y), max(y), y.mean())]
            self.exportdata = ("time_s,value_" + self.unit, x, y)
            if self.watch.isChecked() and self.alarm:
                info[0] = "ВНЕ ДОПУСКА"
            foot = f"Тренд   •   {len(x)} измерений"
        elif j == 5 and self.falls:
            self.heat()
            info = ["Частоты", "Кадры", "Цветовая шкала", "Новые кадры"]
            vals = [f"0 … {self.bins[0] / 2:g} Гц", len(self.falls), "−90 … +10 дБ", "Снизу"]
            foot = "По горизонтали • частота     По вертикали • последовательность кадров"
        elif j == 6:
            info = ["Выход", "Частота задания", "Точек АЧХ", "Последнее усиление"]
            vals = [
                "Запрошен" if self.driving else "Нет запроса",
                f"{self.want} Гц" if self.driving else "—",
                len(self.curve),
                f"{self.curve[-1][1]:+.2f} дБ" if self.curve else "—",
            ]
            foot = "АЧХ • синус 50–10 000 Гц, опора — заданный размах. Центр OUT 1,55 В."
            if self.curve:
                x, y = np.array(self.curve).T
                self.chart.data(x, y, "Гц", "дБ", gold)
                self.exportdata = ("Hz,gain_dB", x, y)
            elif self.frames:
                m = self.frames[-1][1]
                y = volts(m)
                x = np.arange(len(y)) * 1e6 / m["hz"]
                self.chart.data(x, y, "мкс", "В", mint)
                self.exportdata = ("time_us,voltage_V", x, y)
            else:
                self.chart.x = []
                self.chart.update()
        elif j == 9:
            foot = "Пульт USB     •     Автообновление экрана работает только на этой вкладке"
        elif j == 7:
            foot = "Кадр осциллографа или последние пакеты с прибора    •    экспорт TXT"
        elif j == 8:
            foot = "Результат последнего запуска • «Экспорт» сохраняет текст"
        elif j < 3:
            self.chart.x = []
            self.chart.update()
        else:
            foot = "В окне сохраняются последние 10 000 строк"
        for card, key, value in zip(self.cards, info, vals):
            card.setText(
                f'<span style="color:#9cb2ca">{key}</span><br><span style="font-size:17pt;font-weight:600">{value}</span>'
            )
        if self.driving:
            foot = "OUT • " + str(self.want) + " Гц • Esc выкл.    " + foot
        self.footer.setText(
            foot
            + "    "
            + self.rate
            + f"      |      Потери прибора  {self.lost}     •     Ошибки ПК  {self.bad + (self.link.bad if self.link else 0)}"
        )

    def export(self):
        j = self.tabs.currentIndex()
        data = self.exportdata
        if j == 9:
            return
        graph = j in (0, 1, 2, 5, 6)
        if graph and data is None:
            return
        path = QFileDialog.getSaveFileName(self, "Экспорт", "data.csv" if graph else "log.txt")[0]
        if path:
            try:
                if graph:
                    np.savetxt(
                        path,
                        np.column_stack(data[1:]),
                        delimiter=",",
                        header=data[0],
                        comments="",
                        encoding="utf8",
                    )
                else:
                    with open(path, "w", encoding="utf8") as f:
                        f.write(self.stack.currentWidget().toPlainText())
            except OSError as e:
                self.note.setText(str(e))

    def png(self):
        img = self.grab()
        path = QFileDialog.getSaveFileName(self, "Снимок окна", "RusXray.png", "PNG (*.png)")[0]
        if path and not img.save(path):
            self.note.setText("Ошибка записи PNG")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    if "--smoke" in sys.argv:
        for font in ["segoeui", "segoeuib", "consola"]:
            QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + font + ".ttf")
    win = Studio()
    win.show()
    if "--smoke" in sys.argv:
        win.demo_mode()

        def smoke():
            win.tabs.setCurrentIndex(0)
            win.sync()
            app.processEvents()
            win.grab().save(sys.argv[-1])
            for i in range(10):
                win.tabs.setCurrentIndex(i)
                win.grab()
            win.close()

        QTimer.singleShot(650, smoke)
    sys.exit(app.exec())
