"""PC-rendered scope dashboards. The device only expands bits and adds local status."""

import secrets
import textwrap
import time

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QImageReader, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from color21 import encode21, picture_cells
from dashboard import METRICS, TEMPLATES, item, measure, render, standard, validate
from designer import Editor
from live22 import MODES, Live, block, text
from pixel17 import GLYPHS
from simulator import demo

LAYOUTS = {
    "scope": "Осциллограмма",
    "fft": "Спектр FFT",
    "trend": "История показаний",
    "cards": "Крупные цифры",
    "image": "Моё изображение",
    "custom": "Мой экран",
    "auto": "Авто • режим прибора",
}
DEFAULTS = [("vpp", "rms"), ("peak", "vpp"), ("mean", "ac"), ("rms", "peak")]


def raster(title, kind, primary, second, m, history):
    return render(validate(standard(title, kind, primary, second)), m, {primary: history})


def encode(img):
    pixels = np.frombuffer(img.constBits(), dtype=np.uint8, count=160 * 96).reshape(96, 160)
    raw = np.packbits(pixels >= 95, axis=1).tobytes()
    rgb = np.zeros((96, 160, 3), dtype="u1")
    rgb[:17] = [72, 229, 194]
    rgb[17:42] = [222, 234, 247]
    rgb[42:81] = [72, 229, 194]
    rgb[81:] = [255, 188, 99]
    rgb[pixels < 95] = [8, 17, 29]
    return raw, QImage(rgb.data, 160, 96, 480, QImage.Format_RGB888).copy()


class Desktop(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.multi = False
        self.live = Live()
        self.ticket = 0
        self.waiting = None
        self.reportPage = 0
        self.extended = False
        self.color = False
        self.support = False
        self.setWindowTitle("RusXray  /  Экран с ПК")
        self.setFixedWidth(530)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 16, 22, 18)
        heading = QLabel("Экран с ПК")
        heading.setObjectName("brand")
        v.addWidget(heading)
        self.canvas = QLabel("Жду осциллограмму")
        self.canvas.setFixedSize(480, 288)
        self.canvas.setAlignment(Qt.AlignCenter)
        self.canvas.setStyleSheet("background:#08111d")
        v.addWidget(self.canvas)
        self.kind = QComboBox()
        self.kind.addItems(list(LAYOUTS.values()))
        row = QHBoxLayout()
        row.addWidget(self.kind)
        self.fields = []
        for _ in range(2):
            box = QComboBox()
            box.addItems(list(METRICS.values()))
            self.fields.append(box)
            row.addWidget(box)
        v.addLayout(row)
        self.load = QPushButton("Выбрать PNG или BMP")
        self.load.clicked.connect(self.open_image)
        v.addWidget(self.load)
        self.edit = QPushButton("Конструктор экрана")
        self.edit.setObjectName("go")
        self.edit.clicked.connect(self.open_editor)
        v.addWidget(self.edit)
        self.custom = validate(TEMPLATES["Два графика"])
        self.previous = []
        self.editor = None
        self.confirmKey = QCheckBox("Разрешить физическую OK для шага проверки")
        v.addWidget(self.confirmKey)
        self.enabled = QCheckBox("Передавать на DST-210 • MODE возвращает локальный экран")
        v.addWidget(self.enabled)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setMinimumHeight(44)
        v.addWidget(self.note)
        self.title = ""
        self.picture = None
        self.history = {k: [] for k in METRICS}
        self.latest = None
        self.last = 0
        self.kind.currentIndexChanged.connect(self.choose)
        for field in self.fields:
            field.currentIndexChanged.connect(self.change)
        self.enabled.toggled.connect(self.switch)
        self.choose(0)
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()

    def change(self):
        self.title = ""
        self.history = {k: [] for k in METRICS}

    def choose(self, i):
        self.live.page = 0
        self.load.setVisible(i == 4)
        self.change()
        for k, b in enumerate(self.fields):
            b.setEnabled(i < 4)
            if i < 4:
                b.setCurrentIndex(list(METRICS).index(DEFAULTS[i][k]))

    def open_image(self):
        path = QFileDialog.getOpenFileName(
            self, "Выберите локальный рисунок", "", "Изображение (*.png *.bmp)"
        )[0]
        if not path:
            return
        reader = QImageReader(path)
        size = reader.size()
        if not size.isValid() or size.width() * size.height() > 16000000:
            return self.note.setText("Неверный размер")
        img = reader.read()
        if img.isNull():
            return self.note.setText("Не удалось прочитать файл")
        self.picture = QImage(160, 96, QImage.Format_RGB888)
        self.picture.fill(0)
        scaled = img.scaled(160, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p = QPainter(self.picture)
        p.drawImage((160 - scaled.width()) // 2, (96 - scaled.height()) // 2, scaled)
        p.end()

    def switch(self, on):
        if not on:
            self.ticket = 0
            self.waiting = None
            if self.w.link and self.support:
                self.w.link.lcd.offer(None)
        self.w.desktopButton.setText("ПК → экран • ВКЛ" if on else "ПК → экран")

    def receive(self, ts, m):
        t = m["t"]
        if t == "hello":
            self.extended = "lcd30" in m.get("caps", [])
            self.timer.setInterval(125 if self.extended else 200)
        if not self.multi:
            return
        if t == "state":
            a = m.get("panel", 9 if m.get("view") == "scope" else 0)
            if a != self.live.mode:
                self.live = Live(a)
                self.history = {k: [] for k in METRICS}
                self.latest = None
                self.ticket = 0
                self.waiting = None
                if a in MODES:
                    self.kind.setCurrentIndex(6)
        elif t == "panellocal":
            self.enabled.setChecked(False)
        elif t == "panelkey":
            if not self.enabled.isChecked() or m.get("a") != self.live.mode or self.w.mode != "usb":
                return
            if time.time() - ts > 0.6:
                return
            if m.get("k") == -2 and self.ticket == -2:
                self.reportPage += 1
                self.refresh()
            elif m.get("k") == -1 and self.ticket == -1:
                self.live.page ^= 1
                self.refresh()
            elif self.ticket > 0 and m.get("k") == self.ticket and self.confirmKey.isChecked():
                j = self.w.board.j
                if (
                    j
                    and j.stage in ("waiting", "retry")
                    and self.waiting == (j.info["session"], j.current["step"], j.stage)
                    and self.w.board.owner == self.w.bridge.session
                ):
                    self.ticket = 0
                    self.waiting = None
                    self.w.board.begin()
        else:
            self.live.accept(ts, m)

    def supported(self):
        if not self.multi:
            return self.w.panel.scope
        return self.live.mode in MODES and (
            self.live.mode != 9 or self.w.bridge.state.get("run", "run") == "run"
        )

    def guidance(self):
        board = self.w.board
        j = board.j
        if (
            not self.multi
            or not j
            or board.owner != self.w.bridge.session
            or self.live.mode not in (8, 9)
        ):
            return None
        if j.stage in ("waiting", "retry"):
            self.reportPage = 0
            step = j.current
            mode = step["mode"]
            title = f"ШАГ {step['step']} " + ("V DC" if mode == "dmm" else "ЩУП X1")
            hint = self.probe()
            ok = bool(
                self.confirmKey.isChecked()
                and hint
                and len(hint) <= 50
                and all(c in GLYPHS for c in hint.upper())
                and self.w.bridge.control.isChecked()
            )
            try:
                probe = validate([block("probe", 3, 5, text=hint, color="yellow")])[0]
            except ValueError:
                ok = False
                probe = block("probe", 3, 5, text="СВЕРЬТЕ ТОЧКИ В STUDIO")
            token = (j.info["session"], step["step"], j.stage)
            if ok and (self.waiting != token or self.ticket <= 0):
                self.waiting = token
                self.ticket = secrets.randbelow(2000000000) + 1
            if not ok:
                self.ticket = 0
            return [text(0, title), probe, text(9, "OK • ЗАМЕР" if ok else "СМ. STUDIO", "green")]
        if board.busy():
            self.ticket = 0
            return [text(2, "ИЗМЕРЕНИЕ"), text(6, "ЖДИТЕ", "yellow")]
        if j.stage == "complete" and j.causes:
            from widgets22 import clean

            pages = []
            for i, h in enumerate(j.causes, 1):
                for title, body in [("ВЕРСИЯ", h["cause"]), ("ПРОВЕРКА", h["verify"])]:
                    rows = textwrap.wrap(clean(body), 24)
                    for n in range(0, len(rows), 5):
                        pages.append((f"{title} {i}", rows[n : n + 5]))
            title, rows = pages[self.reportPage % len(pages)]
            self.ticket = -2
            return (
                [text(0, title, "yellow")]
                + [item("text", 0, 3 + i, 16, 1, text=row) for i, row in enumerate(rows)]
                + [block("button", 10, 2, color="cyan")]
            )
        if j.stage in ("ready", "complete") and j.steps:
            self.ticket = 0
            return [
                text(0, "ИТОГ" if j.stage == "complete" else "РЕЗУЛЬТАТ"),
                block("result", 3, 4),
                text(8, "СМ. STUDIO"),
            ]
        return None

    def clear(self):
        self.confirmKey.setChecked(False)
        self.enabled.setChecked(False)
        self.multi = False
        self.live = Live()
        self.ticket = 0
        self.waiting = None
        self.reportPage = 0
        self.extended = False
        self.color = False
        self.support = False
        self.latest = None
        self.history = {k: [] for k in METRICS}
        self.image_key = None
        self.encoded_image = None
        self.picture = None
        self.previous.clear()
        self.custom = validate(TEMPLATES["Два графика"])
        if self.editor:
            self.editor.close()
            self.editor.deleteLater()
            self.editor = None
        self.kind.setCurrentIndex(0)
        self.title = ""
        self.canvas.setText("Жду осциллограмму")

    def feed(self, ts, m):
        if m.get("kind") != "full":
            self.latest = (ts, m)

    def open_editor(self):
        if self.editor is None:
            self.editor = Editor(self)
        self.editor.show()
        self.editor.raise_()
        self.editor.draw()

    def current_widgets(self):
        if self.kind.currentIndex() == 6:
            return self.live.layout(self.live.context(self.latest, None))
        if self.kind.currentIndex() == 5:
            return self.custom
        if self.kind.currentIndex() == 4:
            return TEMPLATES["Сигнал"]
        args = self.layout_data()
        title = self.title or self.kind.currentText()
        return validate(standard(title, args["layout"], args["primary"], args["secondary"]))

    def result(self):
        j = self.w.board.j
        if j and self.w.board.owner == self.w.bridge.session and j.steps:
            return j.steps[-1]
        return None

    def probe(self):
        j = self.w.board.j
        if j and self.w.board.owner == self.w.bridge.session and j.stage in ("waiting", "retry"):
            lead = "V" if j.current["mode"] == "dmm" else "ЩУП"
            return f"GND: {j.info['ground']}  {lead}: {j.current['point']}"

    def preview_data(self, widgets):
        source = "ДЕМО"
        if self.latest:
            ts, m = self.latest
            if self.w.mode == "usb":
                source = f"USB  •  {max(0, time.time() - ts):.1f} с назад"
            elif self.w.mode == "file":
                source = "АРХИВ"
        else:
            m = next(demo(0))
        color = self.color or self.w.mode != "usb"
        inks = np.zeros((12, 32), dtype="u1") if color else None
        if (
            self.multi
            and self.w.mode == "usb"
            and (
                not self.latest
                or time.time() - self.latest[0] > 1.2
                or self.live.mode not in (9, 25)
            )
        ):
            m = None
            source = "USB • " + MODES.get(self.live.mode, "—")
        measured = measure(m) if m else None
        ctx = self.live.context(self.latest or (0, m), measured)
        if measured is None:
            measured = ({}, [], [], False)
        img = render(
            validate(widgets),
            m or {},
            dict(self.history, reading=self.live.samples),
            self.result(),
            self.probe(),
            inks,
            measured,
            ctx,
        )
        return (
            encode21(img, inks, self.extended or self.w.mode != "usb") if color else encode(img)
        )[1], source

    def check_remote(self):
        if not (
            self.w.bridge.control.isChecked()
            and self.enabled.isChecked()
            and self.support
            and self.w.mode == "usb"
            and self.w.fast
            and self.supported()
        ):
            raise ValueError(
                "Включите поддерживаемый режим, передачу экрана и управление MCP. Для осциллографа нужен RUN."
            )
        if self.w.board.busy() or self.w.driving or self.w.capture:
            raise ValueError("Измерение занято")

    def publish(self, widgets, remote=False):
        if remote:
            self.check_remote()
        draft = validate(widgets)
        self.previous = (self.previous + [(self.layout_data(), self.picture)])[-10:]
        self.live.page = 0
        self.custom = draft
        self.kind.setCurrentIndex(5)
        self.refresh()
        return dict(
            applied_to_studio=True,
            widgets=draft,
            device_delivery="check status.lcd_frames and device_screen",
        )

    def undo(self, remote=False):
        if remote:
            self.check_remote()
        if not self.previous:
            raise ValueError("Нет предыдущего экрана")
        args, self.picture = self.previous.pop()
        self.kind.setCurrentIndex(list(LAYOUTS).index(args["layout"]))
        if args["layout"] == "custom":
            self.custom = args["widgets"]
        else:
            for field, key in zip(self.fields, ["primary", "secondary"]):
                field.setCurrentIndex(list(METRICS).index(args[key]))
        self.title = args.get("title", "")
        self.refresh()
        return self.layout_data()

    def layout_data(self):
        if self.kind.currentIndex() == 5:
            return dict(layout="custom", widgets=self.custom)
        return dict(
            layout=list(LAYOUTS)[self.kind.currentIndex()],
            primary=list(METRICS)[self.fields[0].currentIndex()],
            secondary=list(METRICS)[self.fields[1].currentIndex()],
            title=self.title,
        )

    def apply_ai(self, layout, primary, secondary, title):
        if (
            not self.w.bridge.control.isChecked()
            or not self.enabled.isChecked()
            or not self.support
        ):
            raise ValueError("Оператор должен включить экран с ПК и управление MCP")
        if (
            layout not in ("scope", "trend", "fft", "cards")
            or primary not in METRICS
            or secondary not in METRICS
        ):
            raise ValueError("Неверная компоновка")
        if type(title) != str or len(title) > 24 or (title and not title.isprintable()):
            raise ValueError("До 24 печатных символов")
        self.previous = (self.previous + [(self.layout_data(), self.picture)])[-10:]
        self.kind.setCurrentIndex(list(LAYOUTS).index(layout))
        for b, key in zip(self.fields, (primary, secondary)):
            b.setCurrentIndex(list(METRICS).index(key))
        cleaned = "".join(c if c in GLYPHS else "?" for c in title.upper())
        self.title = "ИИ " + cleaned[:23] if title else ""
        self.history = {k: [] for k in METRICS}
        return dict(
            **self.layout_data(), applied_to_studio=True, device_delivery="check status.lcd_frames"
        )

    def refresh(self):
        w = self.w
        enabled = self.enabled.isChecked()
        if not self.isVisible() and not enabled:
            return
        allowed = bool(self.support and w.fast and w.ready and w.link and self.supported())
        self.confirmKey.setEnabled(self.multi)
        self.enabled.setEnabled(allowed)
        if enabled and not allowed:
            self.enabled.setChecked(False)
            enabled = False
        if w.mode not in ("demo", "usb"):
            return self.note.setText("Подключите DST-210 или включите демо.")
        args = self.layout_data()
        kind = args["layout"]
        color = self.color or w.mode == "demo"
        inks = np.zeros((12, 32), dtype="u1") if color else None
        guide = self.guidance() if enabled else None
        if guide is None:
            self.waiting = None
            self.ticket = 0
        if w.driving or w.capture or (w.board.busy() and not guide):
            self.canvas.setText("Передача приостановлена")
            return self.note.setText("Ожидание завершения операции")
        recent = self.latest and 0 <= time.time() - self.latest[0] < 1.2
        wave = recent and (not self.multi or self.live.mode in (9, 25))
        if not wave and self.live.mode in (9, 25) and not guide:
            self.canvas.setText("Жду свежий кадр")
            return self.note.setText("Передача приостановлена")
        ts, m = self.latest if wave else (0, {})
        if kind == "image" and not guide:
            if self.picture is None:
                self.canvas.setText("Выберите PNG или BMP")
                return self.note.setText("Лучше всего видны яркие детали на тёмном фоне • 160 × 96")
            img = self.picture
        else:
            measured = measure(m) if wave else None
            ctx = self.live.context(self.latest, measured)
            if wave and ts != self.last:
                self.last = ts
                for key, val in measured[0].items():
                    self.history[key] = (self.history[key] + [val])[-154:]
            self.history["reading"] = (
                self.history["vpp"] if wave else self.live.samples if "reading" in ctx else []
            )
            if self.live.page and self.live.mode in (1, 29, 31, 32, 33):
                ctx["lines"] = self.live.rows or ["НЕТ ПАКЕТОВ"]
            widgets = guide or (self.live.layout(ctx) if kind == "auto" else self.current_widgets())
            if not guide and self.multi and any(b["kind"] == "button" for b in widgets):
                self.ticket = -1
                if self.live.page and kind != "auto":
                    widgets = self.live.layout(ctx)
            img = render(
                widgets,
                m,
                self.history,
                self.result(),
                self.probe(),
                inks,
                measured or ({}, [], [], False),
                ctx,
            )
        rich = self.extended or w.mode == "demo"
        if kind == "image" and not guide:
            if color:
                # The image is static. Do not quantize it on every heartbeat.
                key = (img.cacheKey(), rich)
                if getattr(self, "image_key", None) != key:
                    self.encoded_image = picture_cells(img, rich)
                    self.image_key = key
                raw, preview = self.encoded_image
            else:
                raw, preview = encode(img.convertToFormat(QImage.Format_Grayscale8))
        else:
            raw, preview = encode21(img, inks, rich) if color else encode(img)
        self.canvas.setPixmap(QPixmap.fromImage(preview).scaled(480, 288))
        if enabled:
            sender = w.link.lcd
            if self.multi:
                sender.offer(raw, self.live.mode, self.ticket)
            else:
                sender.offer(raw)
            self.note.setText(
                ("64 цвета × 4 фона • " if rich else "16 цветов • " if color else "LCD20 • ")
                + f"Кадры {sender.completed}  •  Ошибки {sender.failed}"
                + (f"  •  {sender.elapsed_ms:g} мс" if sender.elapsed_ms is not None else "")
                + (
                    "     •     Нет свежего подтверждения"
                    if time.monotonic() - sender.last > 3
                    else ""
                )
            )
        else:
            self.note.setText(
                (
                    "Предпросмотр • 64 цвета и 4 фона. "
                    if rich
                    else "Предпросмотр • Совместимый режим. "
                )
                + "Авто следует за режимом прибора."
            )
