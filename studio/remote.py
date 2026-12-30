import base64
import time

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

TB = [
    "1 мкс",
    "2 мкс",
    "5 мкс",
    "10 мкс",
    "20 мкс",
    "50 мкс",
    "100 мкс",
    "200 мкс",
    "500 мкс",
    "1 мс",
    "2 мс",
    "5 мс",
    "10 мс",
    "20 мс",
    "50 мс",
    "100 мс",
]
CPV = [40960, 20480, 8192, 4096, 2048, 819, 410, 205, 82, 41]
RANGES = [
    f"R{i}   {512 / c:.4g} В/дел" if c <= 512 else f"R{i}   {512000 / c:.4g} мВ/дел"
    for i, c in enumerate(CPV)
]


class LCD:
    def __init__(self):
        self.data = np.zeros((240, 320), dtype=np.uint16)
        self.next = 0

    def feed(self, m):
        y = m["y"]
        if y == 0:
            self.next = 0
        if m["w"] != 320 or m["h"] != 240 or not 0 <= y < 240 or y != self.next:
            raise ValueError("Пропуск строки LCD")
        raw = base64.b64decode(m["d"], validate=True)
        if not 3 <= len(raw) <= 960 or len(raw) % 3:
            raise ValueError("Формат LCD")
        runs = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.uint16)
        n = runs[:, 0] + 1
        if n.sum() != 320:
            raise ValueError("Длина строки LCD")
        self.data[y] = np.repeat(runs[:, 1] * 256 + runs[:, 2], n)
        self.next += 1
        if y == 239:
            return QImage(self.data.data, 320, 240, 640, QImage.Format_RGB16).copy()


def btn(label, fn):
    b = QPushButton(label)
    b.clicked.connect(lambda: fn())
    return b


THEMES = {
    "Aurora": "Аврора",
    "Daylight": "Дневная",
    "Iris": "Ирис",
    "Polar": "Полярная",
    "Light": "Светлая",
    "eInk": "Бумага",
    "Night": "Ночная",
    "Phosphor": "Фосфор",
    "Bluesky": "Небо",
    "Orange": "Апельсин",
    "Gold": "Золотая",
    "Halloween": "Хэллоуин",
    "Xmas": "Праздник",
    "Moss": "Мох",
    "DMM": "Мультиметр",
}


class Panel(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.lcd = LCD()
        self.setStyleSheet(
            "QSpinBox{padding:6px;background:#162638;border:1px solid #243a51;border-radius:5px} QPushButton{padding:7px 9px}"
        )
        grid = QHBoxLayout(self)
        grid.setContentsMargins(0, 4, 0, 4)
        grid.setSpacing(18)
        left = QVBoxLayout()
        grid.addLayout(left, 5)
        head = QHBoxLayout()
        left.addLayout(head)
        self.device = QLabel("DST-210")
        self.device.setStyleSheet("color:#48e5c2;font-weight:bold")
        self.mirror = QCheckBox("Автообновление")
        self.mirror.setChecked(True)
        self.snap = btn("Снять экран", self.screen)
        for w in (self.device, self.mirror, self.snap):
            head.addWidget(w)
        self.view = QLabel()
        self.view.setMinimumSize(320, 240)
        self.view.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.view.setAlignment(Qt.AlignCenter)
        self.view.setStyleSheet(
            "background:#0c1623;border:1px solid #203349;border-radius:8px;color:#91a7bd"
        )
        left.addWidget(self.view, 1)
        self.stamp = QLabel()
        left.addWidget(self.stamp)
        self.theme = QComboBox()
        self.theme.setPlaceholderText("Выберите тему")
        for code, label in THEMES.items():
            self.theme.addItem(f"{label} · {code}", code)
        self.preview_theme = btn("Примерить", self.apply_theme)
        self.theme_row = QWidget()
        colors = QHBoxLayout(self.theme_row)
        colors.setContentsMargins(0, 0, 0, 0)
        colors.addWidget(QLabel("Тема меню"))
        colors.addWidget(self.theme, 1)
        colors.addWidget(self.preview_theme)
        self.theme_row.setToolTip(
            "Откройте главное меню прибора. Тема действует до перезапуска. Сохранить можно в настройках DST-210."
        )
        left.addWidget(self.theme_row)
        mid = QVBoxLayout()
        grid.addLayout(mid, 3)
        mid.addWidget(QLabel("Кнопки прибора"))
        pad = QGridLayout()
        mid.addLayout(pad)
        self.keys = []
        for i, (label, k) in enumerate(
            zip(
                ["MODE", "Вверх", "AUTO", "Влево", "OK", "Вправо", "RUN", "Вниз", "PWR"],
                ["mode", "up", "auto", "left", "ok", "right", "run", "down", "power"],
            )
        ):
            b = btn(label, lambda name=k: self.key(name))
            if k == "ok":
                b.setObjectName("go")
            b.setMinimumHeight(45)
            pad.addWidget(b, i // 3, i % 3)
            self.keys.append(b)
        self.hold = QCheckBox("Долгое нажатие • 1 с")
        mid.addWidget(self.hold)
        mid.addSpacing(8)
        for label, t in [
            ("Главное меню", "menu"),
            ("Осциллограф", "scope"),
            ("Мультиметр", "dmm"),
            ("Настройки", "set"),
        ]:
            b = btn(label, lambda name=t: self.openapp(name))
            mid.addWidget(b)
            self.keys.append(b)
        self.hint = QLabel(
            "MODE — назад. В меню настроек OK сохраняет изменения. PWR передаёт короткое нажатие."
        )
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color:#91a7bd")
        mid.addWidget(self.hint)
        mid.addStretch()
        self.box = QWidget()
        grid.addWidget(self.box, 4)
        form = QVBoxLayout(self.box)
        form.setContentsMargins(2, 0, 2, 0)
        form.setSpacing(7)
        self.summary = QLabel()
        self.summary.setStyleSheet("color:#48e5c2;font-weight:bold")
        form.addWidget(self.summary)
        fields = QGridLayout()
        form.addLayout(fields)
        fields.setColumnStretch(1, 1)
        self.fields = {}
        for i, (key, label, items) in enumerate(
            [
                ("tb", "Время / дел", [t + " / дел" for t in TB]),
                ("r", "Чувствительность", RANGES),
                ("dc", "Вход", ["AC", "DC"]),
                ("fall", "Фронт", ["Нарастающий", "Спадающий"]),
                ("norm", "Запуск", ["Авто", "По триггеру"]),
                ("man", "Уровень", ["Следящий", "Ручной"]),
                ("level", "Порог АЦП", 255),
                ("trail", "Послесвечение", ["Выкл.", "2 кадра", "4 кадра", "8 кадров"]),
                ("cur", "Курсоры", ["Выкл.", "Вкл."]),
            ]
        ):
            fields.addWidget(QLabel(label), i, 0)
            if isinstance(items, int):
                w = QSpinBox()
                w.setRange(0, items)
                w.valueChanged.connect(self.edit)
            else:
                w = QComboBox()
                w.addItems(items)
                w.currentIndexChanged.connect(self.edit)
            self.fields[key] = w
            if key == "level":
                line = QHBoxLayout()
                line.addWidget(w)
                self.voltage = QLabel()
                line.addWidget(self.voltage)
                fields.addLayout(line, i, 1)
            else:
                fields.addWidget(w, i, 1)
        ab = QHBoxLayout()
        for k in ("a", "b"):
            w = QSpinBox()
            w.setRange(0, 299)
            w.valueChanged.connect(self.edit)
            self.fields[k] = w
            ab.addWidget(QLabel(k.upper()))
            ab.addWidget(w)
        fields.addWidget(QLabel("Позиции, пикс."), 9, 0)
        fields.addLayout(ab, 9, 1)
        row = QHBoxLayout()
        form.addLayout(row)
        self.readbtn = btn("Считать", lambda: self.control(0, True))
        self.applybtn = btn("Применить + RUN", lambda: self.control(5))
        self.applybtn.setObjectName("go")
        row.addWidget(self.readbtn)
        row.addWidget(self.applybtn)
        self.actions = []
        row = QHBoxLayout()
        form.addLayout(row)
        for i, label in enumerate(["RUN", "STOP", "Один кадр", "Автошкала"], 1):
            b = btn(label, lambda op=i: self.control(op))
            row.addWidget(b)
            self.actions.append(b)
        form.addStretch()
        self.clear()

    def apply_theme(self):
        if self.at_menu and self.has_themes and self.theme.currentData():
            self.request("theme", name=self.theme.currentData(), preview=1)
            self.nextlcd = time.monotonic() + 0.2

    def clear(self):
        self.at_menu = False
        self.has_themes = False
        self.theme.setCurrentIndex(-1)
        self.theme_row.hide()
        self.support = False
        self.scope = False
        self.dirty = False
        self.busy = False
        self.syncing = False
        self.last = {}
        self.req = {}
        self.nextstate = 0
        self.nextlcd = self.nextctl = self.lock = 0
        self.deadline = 0
        self.image = None
        self.view.setText("Подключите DST-210 по USB")
        self.device.setText("DST-210")
        self.stamp.setText("Экран не получен")
        self.summary.setText("Осциллограф • нет данных")
        self.voltage.setText("—")
        self.refresh()

    def refresh(self):
        w = self.win
        enabled = bool(w.ready and w.link)
        for b in self.keys:
            b.setEnabled(enabled)
        self.keys[-1].setEnabled(enabled and self.support)
        self.snap.setEnabled(enabled and not self.busy)
        self.theme_row.setEnabled(enabled and self.at_menu)
        self.box.setEnabled(
            enabled and self.scope and self.support and w.fast and not w.capture and not w.sweep
        )
        self.applybtn.setEnabled(bool(self.last))
        for b in self.actions:
            b.setEnabled(not self.dirty or b.text() == "STOP")

    def request(self, cmd, **kw):
        if not self.win.ready:
            return
        if not self.win.send(cmd, **kw):
            return
        self.req[self.win.seq] = cmd
        if len(self.req) > 40:
            self.req.pop(min(self.req))

    def openapp(self, name):
        if self.win.driving:
            self.win.shutdown()
        if not self.win.ready:
            return
        self.request("app", to=name)
        self.nextlcd = time.monotonic() + 0.22
        self.nextctl = time.monotonic() + 0.22

    def key(self, k):
        now = time.monotonic()
        if now < self.lock:
            return
        ms = 1000 if self.hold.isChecked() and k != "power" else 110
        self.request("key", k=k, ms=ms)
        self.lock = now + ms / 1000 + 0.09
        self.nextlcd = self.nextctl = self.lock
        self.hold.setChecked(False)

    def screen(self):
        if self.busy or not self.win.ready or self.win.capture:
            return
        self.busy = True
        self.deadline = time.monotonic() + 4
        self.lcd.next = 0
        self.request("screen", direct=1)

    def values(self):
        return {
            k: w.currentIndex() if isinstance(w, QComboBox) else w.value()
            for k, w in self.fields.items()
        }

    def edit(self, *args):
        if self.syncing:
            return
        self.dirty = True
        self.summary.setText("Изменения • примените или считайте")
        self.showlevel()
        self.refresh()

    def showlevel(self):
        v = self.values()
        mv = (16 * v["level"] - self.last.get("zero", 2048)) * 1000 / CPV[v["r"]]
        self.voltage.setText(f"{mv:+.4g} мВ")
        self.fields["level"].setEnabled(bool(v["man"]))

    def control(self, op, force=False):
        if (
            not (self.support and self.scope and self.win.fast)
            or self.win.capture
            or self.win.sweep
        ):
            return
        if force:
            self.dirty = False
        self.nextctl = time.monotonic() + 1
        self.request("ctl", op=op, **(self.values() if op == 5 else {}))
        if op == 5:
            self.applyid = self.win.seq
            self.submitted = self.values()
            self.win.note.setText("Ожидание подтверждения…")
        self.nextlcd = time.monotonic() + 0.12

    def accept(self, m):
        t = m.get("t")
        if t == "hello":
            self.clear()
            self.support = "ctl18" in m.get("caps", [])
            self.has_themes = {"lcd30", "theme"}.issubset(m.get("caps", []))
            self.theme_row.setVisible(self.has_themes)
            self.view.setText("Ожидание экрана DST-210")
        if t == "theme" and self.has_themes:
            self.theme.setCurrentIndex(self.theme.findData(m.get("name")))
        if t == "state":
            self.at_menu = m.get("app") == "menu"
            self.theme_row.setEnabled(self.at_menu)
            new = m.get("view") == "scope" or m.get("app") == "scope"
            if new != self.scope:
                self.last = {}
                self.scope = new
                self.dirty = False
                self.nextctl = 0
                self.summary.setText("Ожидание параметров…")
            self.device.setText("DST-210  /  " + ("OSC" if new else str(m.get("app", "")).upper()))
            if not new:
                self.summary.setText("Сначала откройте осциллограф")
            elif not self.support:
                self.summary.setText("Прямые настройки требуют 1.8")
        if t == "ack" and m.get("id") in self.req:
            cmd = self.req.pop(m["id"])
            if cmd == "theme" and m.get("ok"):
                self.win.note.setText(
                    "Тема применена до перезапуска. Сохранить можно в настройках прибора."
                )
            if not m.get("ok"):
                self.win.note.setText("Прибор отклонил команду " + cmd)
                if cmd == "screen":
                    self.busy = False
        if t == "ctl" and self.scope:
            if m.get("id") == getattr(self, "applyid", -1) and self.values() == getattr(
                self, "submitted", {}
            ):
                self.dirty = False
                self.win.note.setText("Настройки подтверждены")
            self.last = m
            if not self.dirty:
                self.syncing = True
                try:
                    for k, w in self.fields.items():
                        if isinstance(w, QComboBox):
                            w.setCurrentIndex(m[k])
                        else:
                            w.setValue(m[k])
                finally:
                    self.syncing = False
                self.showlevel()
                self.summary.setText(
                    "Осциллограф    •    "
                    + ("Автошкала" if m.get("tuning") else m["run"].upper())
                    + "    •    "
                    + TB[m["tb"]]
                    + "    •    R"
                    + str(m["r"])
                )
        if t == "screen" and self.busy:
            try:
                img = self.lcd.feed(m)
            except ValueError:
                self.busy = False
                self.nextlcd = time.monotonic() + 0.45
                self.stamp.setText("Ошибка LCD • повтор")
                return
            if img is not None:
                self.busy = False
                self.image = img
                self.nextlcd = max(self.nextlcd, time.monotonic() + 0.42)
                self.renderlcd()
                self.stamp.setText("Снимок LCD    •    " + time.strftime("%H:%M:%S"))

    def renderlcd(self):
        if getattr(self, "image", None) is not None:
            self.view.setPixmap(
                QPixmap.fromImage(self.image).scaled(
                    self.view.size() - QSize(6, 6), Qt.KeepAspectRatio, Qt.FastTransformation
                )
            )

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.renderlcd()

    def service(self):
        now = time.monotonic()
        if self.busy and now > self.deadline:
            self.busy = False
            self.stamp.setText("Экран не получен • повтор")
        if not self.win.ready:
            return
        if not self.isVisible():
            if (
                self.win.tabs.currentIndex() in (0, 1)
                and self.scope
                and not self.dirty
                and now >= self.nextctl
            ):
                self.control(0)
            return
        if now >= self.nextstate:
            self.request("get", what="state")
            self.nextstate = now + 3
        self.refresh()
        if now >= self.nextctl and not self.dirty:
            self.control(0)
        if self.mirror.isChecked() and now >= self.nextlcd and not self.win.sweep:
            self.screen()
