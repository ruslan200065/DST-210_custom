"""Non-blocking inspection wizard. Physical placement is confirmed only in this window."""

import json
import time
from pathlib import Path

from board import BUSY, FINAL, METRICS, RESULT, STAGE, Journal, band, check, meter_v
from mcp_api import TIMES
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class BoardPanel(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.j = None
        self.issuing = False
        self.training = False
        self.evidence = {}
        self.samples = {}
        self.setWindowTitle("RusXray   /   Диагностика платы")
        self.resize(880, 655)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 18)
        v.setSpacing(10)

        def label(style):
            a = QLabel()
            a.setTextFormat(Qt.PlainText)
            a.setWordWrap(True)
            a.setStyleSheet(style)
            v.addWidget(a)
            return a

        self.heading = label("font-size:17pt;font-weight:bold;color:#48e5c2")
        self.subtitle = label("color:#a7bed3")
        self.probe = label("background:#13263b;border-radius:8px;padding:14px;font-size:12pt")
        self.reason = label("color:#bbd1e5")
        self.state = label("color:#ffbc63;font-weight:bold")
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["№", "Точка", "Измерение", "Допуск", "Медиана", "Итог"]
        )
        self.table.setStyleSheet(
            "QHeaderView::section{background:#193149;padding:7px;border:0;color:#a9c5de} QTableWidget{border:0;gridline-color:#203349;background:#0c1623}"
        )
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setStyleSheet(self.table.styleSheet() + " QTableWidget::item{padding:0 6px}")
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        v.addWidget(self.table, 1)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setStyleSheet("font:10.5pt Consolas")
        v.addWidget(self.text, 2)
        self.warning = label("color:#afc5dd;font-size:9pt")
        self.warning.setText(
            "Только изолированный низковольтный стенд с проверенной общей землёй. "
            "Отключите OUT. Проверьте маркировку, гнёзда и режим до касания платы. При сомнении пропустите шаг."
        )
        row = QHBoxLayout()
        v.addLayout(row)

        def button(name, fn):
            b = QPushButton(name)
            b.clicked.connect(fn)
            b.setAutoDefault(False)
            row.addWidget(b)
            return b

        self.demo = button("Учебный пример", self.example)
        self.connect_ai = button("ИИ · MCP", w.bridge.open_panel)
        self.confirm = button("Щупы установлены", self.begin)
        self.confirm.setObjectName("go")
        self.skip = button("Пропустить", self.skip_step)
        self.increase = button("Увеличить R", self.increase_range)
        row.addStretch()
        self.stop = button("Прервать", self.stop_step)
        self.end = button("Завершить", self.finish_local)
        self.export = button("Сохранить", self.save)
        self.clear = button("Новая проверка", self.reset)
        self.timer = QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self.timeout)
        self.render()

    def open_panel(self):
        self.render()
        self.show()
        self.raise_()

    def reset(self):
        if (
            self.j
            and QMessageBox.question(
                self,
                "Новая проверка",
                "Очистить текущий журнал? Сохраните нужный отчёт до очистки.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        self.erase()

    def erase(self):
        self.timer.stop()
        self.j = None
        self.issuing = False
        self.training = False
        self.evidence.clear()
        self.render()

    def snapshot(self):
        return self.j.snapshot() if self.j else dict(phase="idle")

    def allowed(self):
        b = self.w.bridge
        check(self.w.mode in ("usb", "demo"), "Нужен USB или демо")
        if self.w.mode == "usb":
            check(
                self.w.link and self.w.ready and b.enable.isChecked() and b.control.isChecked(),
                "Разрешите управление через ИИ · MCP",
            )
        check(not self.w.driving and not self.w.sweep, "Сначала выключите OUT")

    def dispatch(self, tool, a):
        j = self.j
        if tool == "board_status":
            if j:
                check(j.info["session"] == a.get("session"), "Сеанс не найден")
            return self.snapshot()
        self.allowed()
        if tool == "board_start":
            check(not j, "Сначала сохраните журнал и нажмите «Новая проверка»")
            check(a["source"] == self.w.mode, "Источник изменился. Проверьте status")
            self.j = Journal(
                self.w.mode,
                a["board"],
                a["symptom"],
                a["ground"],
                self.w.firmware if self.w.mode == "usb" else None,
            )
        else:
            check(
                j and not self.training and j.info["session"] == a.get("session"),
                "Сеанс недоступен",
            )
            check(a.get("after_step") == len(j.steps), "Обновите board_status")
            if tool == "board_step":
                j.plan(**{k: v for k, v in a.items() if k not in ("session", "after_step")})
            elif tool == "board_finish":
                j.finish(a["hypotheses"])
            else:
                raise ValueError("Неизвестный инструмент")
        self.owner = self.w.bridge.session
        self.open_panel()
        result = self.snapshot()
        if tool == "board_finish":
            result["report"] = j.report()
        return result

    def example(self):
        if self.j or self.w.link or self.w.mode not in ("", "demo"):
            return
        if self.w.mode != "demo":
            self.w.demo_mode()
        self.j = Journal(
            "demo", "Учебная плата • DC/DC", "Просадка питания под нагрузкой", "GND", None
        )
        self.owner = self.w.bridge.session
        self.training = True
        self.next_example()

    def next_example(self):
        j = self.j
        if len(j.steps) == 0:
            j.plan(
                "TP1 • до разъёма",
                "Проверяем источник 5 В. В учебном режиме щупы не нужны.",
                "dc_v",
                4.75,
                5.25,
            )
        elif len(j.steps) == 1:
            ref = 1 if "value" in j.steps[0] else 0
            j.plan(
                "TP2 • после разъёма",
                "Проверяем падение на разъёме и дорожке.",
                "dc_v",
                4.75,
                5.25,
                ref,
                -0.1 if ref else None,
                0.1 if ref else None,
            )
        elif len(j.steps) == 2:
            j.plan(
                "TP3 • выход 3V3",
                "Проверяем размах пульсаций под нагрузкой.",
                "ripple_vpp",
                0,
                0.08,
                range_index=4,
            )
        else:
            hypotheses = []
            if j.steps[1].get("delta_ok") is False:
                hypotheses.append(
                    dict(
                        steps=[1, 2],
                        cause="Возможно повышенное сопротивление разъёма или дорожки между TP1 и TP2.",
                        verify="Сравнить падение без нагрузки и при той же нагрузке. Осмотреть разъём на обесточенной плате.",
                    )
                )
            if j.steps[2]["result"] == "fail":
                hypotheses.append(
                    dict(
                        steps=[3],
                        cause="Возможны наводка на щуп или недостаточная фильтрация выхода.",
                        verify="Повторить с короткой землёй и сравнить с пульсациями на входе преобразователя.",
                    )
                )
            j.finish(hypotheses)
        self.render()

    def training_data(self, m, meter):
        if not self.training or not self.busy():
            return
        import base64

        import numpy as np

        step = self.j.current["step"]
        if step <= 2:
            meter.update(pos=2, count=(5000 if step == 1 else 4520) + self.w.i % 7 - 3)
        else:
            y = np.rint(128 + 72 * np.sin(np.arange(1800) * 2 * np.pi / 90)).astype("u1")
            m.update(d=base64.b64encode(y).decode(), zero=128, perVolt=800, hz=180000)

    def busy(self):
        return self.j is not None and self.j.stage in BUSY

    def interrupt(self, msg):
        if self.j and self.j.stage not in FINAL:
            self.timer.stop()
            self.j.interrupt(msg)
            self.render()

    def stop_step(self):
        if self.busy():
            self.fail("Захват прерван оператором")
        else:
            self.interrupt("Остановлено оператором")

    def increase_range(self):
        if self.j.stage == "retry" and self.j.current["setup"]:
            setup = self.j.current["setup"]
            setup["r"] = min(9, setup["r"] + 1)
            self.render()

    def skip_step(self):
        self.j.skip()
        if self.training:
            self.next_example()
        else:
            self.render()

    def finish_local(self):
        self.j.finish([])
        self.render()

    def fail(self, msg):
        self.timer.stop()
        self.j.fail(msg)
        self.render()

    def timeout(self):
        if not self.busy():
            return
        if time.monotonic() > self.deadline:
            self.fail("Тайм-аут. Проверьте USB, режим и поступление новых измерений.")
        elif self.w.driving:
            self.fail("Остановите OUT и повторите шаг")

    def issue(self, phase, cmd, **kw):
        self.issuing = True
        try:
            check(self.w.send(cmd, **kw), "Команда USB не отправлена")
        finally:
            self.issuing = False
        self.j.stage = phase
        self.seq = self.w.seq
        self.ack = False
        self.readback = None
        self.deadline = time.monotonic() + 5

    def begin(self):
        j = self.j
        if not j or j.stage not in ("waiting", "retry"):
            return
        w = self.w
        try:
            self.allowed()
            check(w.mode == j.info["source"], "Источник сменился")
            check(
                not w.bridge.pending and not w.capture and not w.panel.busy and not w.panel.dirty,
                "Дождитесь окончания операции на пульте или завершите правку",
            )
            j.note = ""
            mode = j.current["mode"]
            w.tabs.setCurrentIndex(2 if mode == "dmm" else 0)
            if w.mode == "usb":
                check(mode == "dmm" or (w.fast and w.panel.support), "Нужны RX17 и ctl18")
                self.issue("mode", "app", to=mode)
            else:
                self.collect()
            self.timer.start()
            self.render()
        except ValueError as e:
            self.fail(str(e))

    def collect(self):
        self.j.stage = "sampling"
        self.samples.clear()
        self.values = []
        self.ids = []
        self.last = 0
        self.since = time.time() + 0.25
        self.deadline = time.monotonic() + 12
        self.render()

    def observe(self, ts, m):
        if not self.busy():
            return
        try:
            self.handle(ts, m)
        except (ValueError, TypeError, KeyError, OverflowError) as e:
            self.fail(str(e) or "Некорректный пакет")

    def handle(self, ts, m):
        j = self.j
        s = j.current
        t = m["t"]
        if time.monotonic() > self.deadline:
            self.timeout()
            return
        if j.stage == "sampling":
            if t == "state" and self.w.mode == "usb":
                check(self.matches(m), "Режим изменился во время измерения")
            if ts < self.since or ts <= self.last or not 0 <= time.time() - ts <= 2:
                return
            if s["mode"] == "dmm":
                if t != "meter" or "num" not in m:
                    return
                v = meter_v(m, self.w.mode == "demo")
            else:
                if t != "wave" or m.get("kind") == "full":
                    return
                setup = s["setup"]
                if self.w.mode == "usb":
                    check(
                        m.get("range") == setup["r"]
                        and m.get("coupling") == ("dc" if setup["dc"] else "ac"),
                        "Диапазон или связь входа изменились",
                    )
                check(not m.get("gen"), "Обнаружен активный OUT")
                d = self.w.bridge.scope(self.w.bridge.last_id)[0]
                check(not d["clipped"], "Ограничение АЦП. Увеличьте диапазон и повторите.")
                v = d.get({"mean_v": "mean_v", "peak_hz": "peak_hz"}.get(s["metric"], "vpp"))
                if s["metric"] == "peak_hz":
                    check(
                        v
                        and d["peak_v"] * m["perVolt"] >= 4
                        and 3 * d["fft_bin_hz"] <= v <= d["sample_hz"] / 6,
                        "Пик ненадёжен. Проверьте амплитуду и развёртку.",
                    )
                self.ids.append(d["frame_id"])
                self.samples[d["frame_id"]] = (ts, m)
            self.values.append(v)
            self.last = ts
            if len(self.values) == 5:
                self.timer.stop()
                j.record(self.values, self.ids)
                if self.ids:
                    fid = j.steps[-1]["frame_id"]
                    self.evidence[fid] = self.samples[fid]
                if self.training:
                    self.next_example()
            if self.busy():
                self.state.setText(f"Измеряю   •   {len(self.values)} / 5")
            else:
                self.render()
            return
        if t == "ack" and m.get("id") == self.seq:
            check(m.get("ok"), "Прибор отклонил команду")
            self.ack = True
            if j.stage == "mode":
                check(self.w.send("get", what="state"), "Не удалось запросить режим")
        elif j.stage == "mode" and t == "state" and self.ack and self.matches(m):
            if s["mode"] == "dmm":
                self.collect()
            else:
                self.issue("setup", "ctl", op=5, **s["setup"])
            self.render()
            return
        elif j.stage == "setup" and t == "ctl" and m.get("id") == self.seq:
            self.readback = m
        if j.stage == "setup" and self.readback and self.ack:
            ctl = self.readback
            check(
                ctl.get("run") == "run"
                and not ctl.get("out")
                and all(
                    ctl.get(k) == s["setup"][k] for k in ("r", "tb", "dc", "norm", "man", "fall")
                ),
                "Параметры не подтверждены или включён OUT",
            )
            self.collect()

    def matches(self, m):
        if self.j.current["mode"] == "dmm":
            return m.get("app") == "dmm"
        return m.get("view") == "scope" or m.get("app") == "scope"

    def save(self):
        name = QFileDialog.getSaveFileName(
            self,
            "Сохранить отчёт",
            "RusXray-" + self.j.info["session"] + ".txt",
            "Текст (*.txt);;Данные (*.json)",
        )[0]
        if not name:
            return
        try:
            s = (
                json.dumps(
                    dict(self.j.snapshot(), report=self.j.report()), ensure_ascii=False, indent=2
                )
                if name.lower().endswith(".json")
                else self.j.report()
            )
            Path(name).write_text(s, encoding="utf-8-sig")
        except OSError as e:
            QMessageBox.warning(self, "Ошибка сохранения", str(e))

    def render(self):
        j = self.j
        phase = j.stage if j else ""
        final = phase in FINAL
        waiting = phase in ("waiting", "retry")
        self.demo.setVisible(not j and not self.w.link and self.w.mode in ("", "demo"))
        self.confirm.setVisible(waiting)
        self.skip.setVisible(waiting)
        self.increase.setVisible(
            bool(phase == "retry" and j.current["setup"] and j.current["setup"]["r"] < 9)
        )
        self.end.setVisible(bool(j and j.steps and phase == "ready"))
        self.stop.setVisible(bool(j and not final))
        self.export.setVisible(bool(j and not self.busy()))
        self.clear.setVisible(final)
        self.text.setVisible(final)
        self.table.setVisible(not final)
        self.warning.setVisible(not final)
        self.table.setRowCount(0)
        if not j:
            self.heading.setText("Проверка платы с ИИ")
            self.subtitle.setText("Подключите DST-210 или начните с учебной платы 5 В → 3,3 В.")
            self.probe.setText(
                "Откройте «ИИ · MCP» и разрешите агенту чтение и управление. Передайте агенту схему или обозначения точек и номиналы."
            )
            self.reason.setText(
                "Попросите агента начать board_start, проверить питание по шагам и подготовить отчёт. Вы подтверждаете каждое положение щупов здесь."
            )
            self.state.setText("Ожидание плана  •  Учебный пример работает без агента")
            return
        i = j.info
        src = "ДЕМО" if i["source"] == "demo" else "USB"
        self.heading.setText(f"{src}   /   {i['board']}")
        self.subtitle.setText(i["symptom"])
        self.state.setText(STAGE[phase] + ("   •   " + j.note if j.note else ""))
        if final:
            self.probe.setText(
                f"Завершено шагов   {len(j.steps)}     •     Отклонения   {sum(s['result'] in ('mixed', 'fail') for s in j.steps)}"
            )
            summary = []
            for row in j.steps:
                if row["result"] in ("mixed", "fail"):
                    summary.append(
                        f"#{row['step']}  {row['point']}   {row['value']:.6g} {row['unit']}"
                    )
            self.reason.setText(
                "     •     ".join(summary[:3]) or "Сохраните отчёт до выхода из программы."
            )
            self.text.setPlainText(j.report())
            return
        if j.current:
            s = j.current
            mode = (
                "Мультиметр   /   V DC"
                if s["mode"] == "dmm"
                else f"Осциллограф ×1   /   R{s['setup']['r']}   •   {TIMES[s['setup']['tb']]} мкс/дел"
            )
            tip = "Красный V" if s["mode"] == "dmm" else "Щуп ×1"
            com = "Чёрный COM" if s["mode"] == "dmm" else "Земля щупа"
            self.probe.setText(
                f"ШАГ {s['step']:02d}    {mode}\n{com}   →   {i['ground']}\n{tip}   →   {s['point']}"
            )
            self.reason.setText(
                f"{s['reason']}\n{METRICS[s['metric']][0]}   •   {band(s['low'], s['high'])} {s['unit']}"
            )
            self.confirm.setText(
                "Смоделировать замер" if src == "ДЕМО" else "Щупы установлены • измерить"
            )
            if phase == "sampling":
                self.state.setText(f"Измеряю   •   {len(self.values)} / 5")
        else:
            self.probe.setText("Данные доступны агенту. Ожидаю следующую точку или отчёт.")
            self.reason.setText("Общая точка   •   " + i["ground"])
        for n, s in enumerate(j.steps):
            self.table.insertRow(n)
            value = "—" if "value" not in s else f"{s['value']:.6g} {s['unit']}"
            if "delta" in s:
                value += f"   Δ{s['delta']:+.5g}"
            for k, x in enumerate(
                (
                    str(n + 1),
                    s["point"],
                    METRICS[s["metric"]][0],
                    band(s["low"], s["high"]),
                    value,
                    RESULT[s["result"]],
                )
            ):
                item = QTableWidgetItem(x)
                item.setToolTip(x)
                if k == 5:
                    item.setForeground(QColor("#48e5c2" if s["result"] == "pass" else "#ffbc63"))
                self.table.setItem(n, k, item)
        self.table.scrollToBottom()
