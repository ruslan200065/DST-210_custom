"""Local editor for the same validated layouts that the MCP tools accept."""

import json
from pathlib import Path

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from dashboard import METRICS, TEMPLATES, TYPES, item, validate
from palette3 import BACKGROUNDS, FILLS, HEX, LABELS


class Swatches(QWidget):
    """The combo box provides names and keyboard navigation. This strip allows direct selection."""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setFixedSize(640, 40)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("64 цвета. Выбор клавиатурой доступен в поле Цвет.")

    def paintEvent(self, event):
        painter = QPainter(self)
        selected = self.editor.inputs["color"].currentIndex() - 1
        for index, color in enumerate(HEX):
            x, y = index % 32 * 20, index // 32 * 20
            if index == selected:
                painter.setPen(QColor("#ffffff"))
                painter.drawRect(x, y, 19, 19)
                painter.fillRect(x + 4, y + 4, 12, 12, QColor("#" + color))
            else:
                painter.fillRect(x + 2, y + 2, 16, 16, QColor("#" + color))
        painter.end()

    def at(self, event):
        return 1 + int(event.position().x()) // 20 + 32 * (int(event.position().y()) // 20)

    def mouseMoveEvent(self, event):
        i = self.at(event)
        if 1 <= i <= len(HEX):
            title = self.editor.inputs["color"].itemText(i)
            QToolTip.showText(
                event.globalPosition().toPoint(),
                f"{title}   #{HEX[i - 1].upper()}   •   ПКМ  Авто",
                self,
            )

    def mousePressEvent(self, event):
        if event.button() not in (Qt.LeftButton, Qt.RightButton):
            return
        i = self.at(event) if event.button() == Qt.LeftButton else 0
        self.editor.inputs["color"].setCurrentIndex(i)
        self.editor.commit()


class Canvas(QLabel):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.setFixedSize(640, 384)
        self.drag = None
        self.setCursor(Qt.OpenHandCursor)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        x, y = int(e.position().x()), int(e.position().y())
        for i, b in enumerate(self.editor.draft):
            rect = QRect(b["x"] * 40, b["y"] * 32, b["w"] * 40, b["h"] * 32)
            if rect.contains(x, y):
                self.editor.list.setCurrentRow(i)
                self.drag = (i, x, y, b, rect.right() - x < 18 and rect.bottom() - y < 18)
                self.setCursor(Qt.ClosedHandCursor)
                break

    def mouseMoveEvent(self, e):
        if not self.drag:
            return
        i, x, y, b, resize = self.drag
        a, c = ("w", "h") if resize else ("x", "y")
        delta = [round((e.position().x() - x) / 40), round((e.position().y() - y) / 32)]
        self.editor.inputs[a].setValue(b[a] + delta[0])
        self.editor.inputs[c].setValue(b[c] + delta[1])

    def mouseReleaseEvent(self, e):
        self.drag = None
        self.setCursor(Qt.OpenHandCursor)
        self.editor.commit()


class Editor(QDialog):
    def __init__(self, desktop):
        super().__init__(desktop)
        self.d = desktop
        self.setWindowTitle("RusXray  /  Конструктор экрана")
        self.resize(1050, 610)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)

        def row(parent):
            h = QHBoxLayout()
            parent.addLayout(h)
            return h

        def button(parent, title, fn):
            b = QPushButton(title)
            b.clicked.connect(lambda: fn())
            b.setAutoDefault(False)
            parent.addWidget(b)

        top = row(layout)
        title = QLabel("Конструктор экрана")
        title.setObjectName("brand")
        top.addWidget(title)
        top.addStretch()
        self.templates = QComboBox()
        self.templates.addItems(list(TEMPLATES))
        top.addWidget(self.templates)
        button(
            top, "Загрузить шаблон", lambda: self.replace(TEMPLATES[self.templates.currentText()])
        )
        button(top, "Открыть", self.load)
        button(top, "Сохранить", self.save)
        main = row(layout)
        main.setSpacing(18)
        left = QVBoxLayout()
        main.addLayout(left)
        self.source = QLabel()
        left.addWidget(self.source)
        self.canvas = Canvas(self)
        left.addWidget(self.canvas)
        left.addWidget(
            QLabel("Перемещайте блок мышью. Тяните за правый нижний угол для изменения размера.")
        )
        self.swatches = Swatches(self)
        left.addWidget(self.swatches)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.PlainText)
        self.message.setFixedWidth(640)
        left.addWidget(self.message)
        left.addStretch()
        side = QVBoxLayout()
        main.addLayout(side, 1)
        self.list = QListWidget()
        self.list.setStyleSheet(
            "QListWidget{background:#101f31;border:0} QListWidget::item{padding:6px} QListWidget::item:selected{background:#21515b;color:#65f3dc}"
        )
        side.addWidget(self.list, 1)
        actions = row(side)
        button(actions, "+ Блок", self.add)
        button(actions, "Удалить", self.remove)
        form = QFormLayout()
        side.addLayout(form)
        self.inputs = {}
        for key, label, choices in [
            ("kind", "Блок", TYPES),
            ("metric", "Данные", METRICS),
            ("color", "Цвет", LABELS),
            ("background", "Фон", BACKGROUNDS),
        ]:
            w = QComboBox()
            for code, name in choices.items():
                w.addItem(name, code)
            if key == "color":
                for i, c in enumerate(HEX, 1):
                    w.setItemData(i, QColor("#" + c), Qt.DecorationRole)
            if key == "background":
                for i, (_, _, color) in enumerate(FILLS, 1):
                    w.setItemData(i, QColor("#" + color), Qt.DecorationRole)
            w.setMaxVisibleItems(12)
            self.inputs[key] = w
            form.addRow(label, w)
        self.inputs["text"] = QLineEdit()
        self.inputs["text"].setMaxLength(100)
        form.addRow("Текст", self.inputs["text"])
        for keys, labels in [("xy", "X Y"), ("wh", "Ш В"), (("low", "high"), "От До")]:
            r = row(side)
            for key, label in zip(keys, labels.split()):
                r.addWidget(QLabel(label))
                if key in ("low", "high"):
                    w = QDoubleSpinBox()
                    w.setDecimals(5)
                    w.setRange(-1e9, 1e9)
                else:
                    w = QSpinBox()
                    w.setRange(int(key in "wh"), 16 if key in "xw" else 12)
                self.inputs[key] = w
                r.addWidget(w, 1)
        self.inputs["kind"].currentIndexChanged.connect(self.fields)
        self.inputs["color"].currentIndexChanged.connect(lambda *_: self.swatches.update())
        for field in ("color", "background"):
            self.inputs[field].activated.connect(lambda *_: self.commit())
        self.list.currentRowChanged.connect(self.select)
        button(side, "Обновить блок", self.commit)
        foot = row(layout)
        button(foot, "Вернуть текущий экран", self.reload)
        foot.addStretch()
        button(foot, "Отменить публикацию", self.revert)
        button(foot, "Применить в Studio", self.apply)
        foot.itemAt(3).widget().setObjectName("go")
        self.draft = []
        self.back = []
        self.ahead = []
        self.undo_edit = QPushButton("Назад")
        self.redo_edit = QPushButton("Повтор")
        for index, (action, reverse, key) in enumerate(
            [(self.undo_edit, False, "Ctrl+Z"), (self.redo_edit, True, "Ctrl+Y")]
        ):
            action.setToolTip(key + "   •   Правки черновика")
            action.setAutoDefault(False)
            action.clicked.connect(lambda _, r=reverse: self.move_history(r))
            QShortcut(QKeySequence(key), self, activated=lambda r=reverse: self.move_history(r))
            foot.insertWidget(1 + index, action)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.draw)
        self.timer.start(250)
        self.reload()

    def reload(self):
        self.replace(self.d.current_widgets())

    def fields(self):
        k = self.inputs["kind"].currentData()
        for key in ("low", "high"):
            self.inputs[key].setEnabled(k in ("dial", "ring", "led", "bar"))
        self.inputs["metric"].setEnabled(
            k in ("bar", "trend", "value", "seven", "dial", "ring", "led", "scroll")
        )
        self.inputs["text"].setEnabled(
            k in ("text", "probe", "bar", "value", "seven", "notice", "component")
        )
        self.inputs["text"].setPlaceholderText(
            "Пусто = из шага проверки" if k == "probe" else "Подпись"
        )

    def status(self, text, error=False):
        self.message.setStyleSheet("color:#ffbc63" if error else "color:#48e5c2")
        self.message.setText(text)

    def move_history(self, forward):
        src, dest = (self.ahead, self.back) if forward else (self.back, self.ahead)
        if not src:
            return
        dest.append((self.draft, self.list.currentRow()))
        self.replace(*src.pop(), remember=False)

    def replace(self, blocks, index=0, remember=True):
        draft = validate(blocks)
        if remember and self.draft and draft != self.draft:
            self.back = (self.back + [(self.draft, self.list.currentRow())])[-40:]
            self.ahead.clear()
        self.undo_edit.setEnabled(bool(self.back))
        self.redo_edit.setEnabled(bool(self.ahead))
        self.draft = draft
        self.list.clear()
        for i, b in enumerate(self.draft):
            self.list.addItem(f"{i + 1:02d}    {TYPES[b['kind']]}    {b['w']} × {b['h']}")
        self.list.setCurrentRow(index)
        self.status("Черновик   •   Для передачи примените экран и включите вывод в «ПК → экран».")
        self.draw()

    def select(self, i):
        if i < 0:
            return
        for key, w in self.inputs.items():
            value = self.draft[i][key]
            if isinstance(w, QComboBox):
                w.setCurrentIndex(w.findData(value))
            elif isinstance(w, QLineEdit):
                w.setText(value)
            else:
                w.setValue(value)
        self.fields()
        self.draw()

    def commit(self):
        i = self.list.currentRow()
        if i < 0:
            return False
        b = {
            k: w.currentData()
            if isinstance(w, QComboBox)
            else w.text()
            if isinstance(w, QLineEdit)
            else w.value()
            for k, w in self.inputs.items()
        }
        if not self.inputs["text"].isEnabled():
            b["text"] = ""
        draft = self.draft.copy()
        draft[i] = b
        try:
            self.replace(draft, i)
        except ValueError as e:
            self.status(str(e), True)
            return False
        return True

    def add(self):
        for y in range(12):
            for x in range(13):
                try:
                    self.replace(
                        self.draft + [item("text", x, y, 4, 1, text="ТЕКСТ")], len(self.draft)
                    )
                except ValueError:
                    continue
                return
        self.status("Освободите 4 × 1 клетки или удалите блок. Максимум 10 блоков.", True)

    def remove(self):
        if len(self.draft) == 1:
            return self.status("Оставьте хотя бы один блок", True)
        self.replace([b for i, b in enumerate(self.draft) if i != self.list.currentRow()])

    def apply(self):
        if self.commit():
            self.d.publish(self.draft)
            self.status(
                "Применено в Studio. Передача на прибор зависит от галочки «Передавать на DST-210»."
            )

    def revert(self):
        try:
            self.d.undo()
        except ValueError as e:
            return self.status(str(e), True)
        self.reload()
        self.status("Возвращён предыдущий экран.")

    def save(self):
        if not self.commit():
            return
        path = QFileDialog.getSaveFileName(
            self, "Сохранить экран", "RusXray.json", "JSON (*.json)"
        )[0]
        if path:
            try:
                Path(path).write_text(
                    json.dumps(self.draft, ensure_ascii=False, indent=2), encoding="utf8"
                )
            except OSError as e:
                self.status(str(e), True)

    def load(self):
        path = QFileDialog.getOpenFileName(self, "Открыть экран", "", "JSON (*.json)")[0]
        if not path:
            return
        try:
            if Path(path).stat().st_size > 16384:
                raise ValueError("Файл больше 16 КБ")
            self.replace(json.loads(Path(path).read_text(encoding="utf-8-sig")))
        except (ValueError, OSError, TypeError, OverflowError, RecursionError) as e:
            self.status(str(e), True)

    def draw(self):
        if not self.isVisible() or not self.draft:
            return
        img, source = self.d.preview_data(self.draft)
        rich = self.d.extended or self.d.w.mode != "usb"
        colors = "64 цвета × 4 фона" if rich else "16 цветов" if self.d.color else "Моно"
        self.source.setText(source + "   /   160 × 96   •   Сетка 16 × 12   •   " + colors)
        pix = QPixmap.fromImage(img.scaled(640, 384))
        p = QPainter(pix)
        p.setPen(QPen(QColor(144, 178, 205, 50), 1, Qt.DotLine))
        for x in range(0, 640, 40):
            p.drawLine(x, 0, x, 383)
        for y in range(0, 384, 32):
            p.drawLine(0, y, 639, y)
        for i, b in enumerate(self.draft):
            selected = i == self.list.currentRow()
            p.setPen(QColor("#48e5c2" if selected else "#29425d"))
            r = QRect(40 * b["x"], 32 * b["y"], 40 * b["w"] - 1, 32 * b["h"] - 1)
            p.drawRect(r)
            if selected:
                p.fillRect(r.right() - 8, r.bottom() - 8, 9, 9, QColor("#48e5c2"))
        p.end()
        self.canvas.setPixmap(pix)
