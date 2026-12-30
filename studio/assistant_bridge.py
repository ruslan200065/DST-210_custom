"""Opt-in, per-source Studio bridge. Local Qt sockets only, no second serial reader."""

import base64
import json
import secrets
import sys
import time
from collections import deque
from pathlib import Path

import numpy as np
from PySide6.QtCore import QBuffer, QIODevice, QLockFile, QTimer
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

import protocols
from engine import decode, frame_spectrum, volts
from mcp_api import MODES, PROFILES, TIMES, TOOLS, WRITE, configure, endpoint
from measure3 import compare, interval, spectrum_report
from remote import RANGES
from version import STUDIO_VERSION


def png(img):
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    if not img.save(buf, "PNG"):
        raise ValueError("Не удалось получить PNG")
    return base64.b64encode(buf.data()).decode("ascii")


def number(a, key, lo, hi):
    v = a[key]
    if type(v) is not int or not lo <= v <= hi:
        raise ValueError(f"{key} вне диапазона {lo}…{hi}")
    return v


def settings(m):
    return dict(ctl=m, time_us_div=TIMES[m["tb"]], range=RANGES[m["r"]], ranges=RANGES)


def config(toml):
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).with_name("RusXrayMCP.exe")
        if not exe.is_file():
            raise ValueError("Распакуйте RusXrayMCP.exe рядом со Studio.")
        args = []
    else:
        exe = Path(sys.executable)
        args = [str(Path(__file__).with_name("rusxray_mcp.py").resolve())]
    cmd = dict(command=str(exe), args=args)
    if toml:
        return "[mcp_servers.rusxray]\n" + "\n".join(
            k + " = " + json.dumps(v, ensure_ascii=False) for k, v in cmd.items()
        )
    return json.dumps({"mcpServers": {"rusxray": cmd}}, ensure_ascii=False, indent=2)


class Bridge(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)
        self.server.newConnection.connect(self.connect_client)
        self.clients = set()
        self.pending = None
        self.path = endpoint()
        self.lock = QLockFile(str(self.path) + ".lock")
        self.button = QPushButton("ИИ · MCP", w)
        self.button.clicked.connect(self.open_panel)
        self.setWindowTitle("RusXray   /   ИИ и MCP")
        self.resize(550, 426)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        title = QLabel("Доступ ИИ к прибору")
        title.setObjectName("brand")
        layout.addWidget(title)
        self.source = QLabel()
        layout.addWidget(self.source)
        self.enable = QCheckBox("Разрешить чтение через MCP в этом сеансе")
        self.control = QCheckBox("Разрешить смену режима и настройку осциллографа")
        self.control.setEnabled(False)
        layout.addWidget(self.enable)
        layout.addWidget(self.control)
        tip = QLabel(
            "Приложения вашей учётной записи смогут читать измерения, сообщения шин и экран прибора. "
            "Агент может передавать их своей модели. Смена режима прерывает захват. Генератор и нажатия кнопок недоступны."
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#a7bed3;padding:6px 0")
        layout.addWidget(tip)
        actions = QHBoxLayout()
        for text, kind in [("Копировать для Codex", True), ("Копировать JSON", False)]:
            b = QPushButton(text)
            b.clicked.connect(lambda _, t=kind: self.copy(t))
            actions.addWidget(b)
        layout.addLayout(actions)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(100)
        self.log.setPlaceholderText("Здесь появятся запросы агента")
        layout.addWidget(self.log)
        self.enable.toggled.connect(self.toggle)
        self.control.toggled.connect(self.permission)
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.check)
        self.clear_source()
        self.refresh()

    def clear_source(self):
        self.enable.setChecked(False)
        self.state = {}
        self.frames = {}
        self.pinned = {}
        self.last_id = ""
        self.serial = 0
        self.session = secrets.token_hex(5)
        self.meter = None
        self.messages = {k: deque(maxlen=32) for k in ("uart", "bus", "events")}
        self.refresh()

    def refresh(self):
        mode = self.w.mode
        label = {
            "demo": "Демо • тестовые данные",
            "file": "Архив • сохранённые данные",
            "usb": "USB • DST-210",
        }
        self.source.setText(
            label.get(mode, "Подключите DST-210, включите демо или откройте запись")
        )
        self.enable.setEnabled(mode in label)
        self.control.setEnabled(self.server.isListening() and mode == "usb" and self.w.ready)
        active = self.server.isListening()
        self.button.setText(
            "MCP · управление"
            if self.control.isChecked()
            else "MCP · чтение"
            if active
            else "ИИ · MCP"
        )
        self.button.setStyleSheet(
            "color:#ffbc63" if self.control.isChecked() else "color:#48e5c2" if active else ""
        )

    def open_panel(self):
        self.refresh()
        self.show()
        self.raise_()

    def audit(self, msg):
        self.log.appendPlainText(time.strftime("%H:%M:%S  ") + msg)

    def copy(self, toml):
        try:
            QApplication.clipboard().setText(config(toml))
            self.audit("Настройки скопированы • " + ("TOML" if toml else "JSON"))
        except ValueError as e:
            self.audit(str(e))

    def permission(self, flag):
        if not flag and self.w.mode == "usb":
            self.w.board.interrupt("Разрешение управления отозвано")
        self.audit("Управление разрешено" if flag else "Управление выключено")
        self.refresh()

    def toggle(self, flag):
        if flag:
            try:
                if self.w.mode not in ("usb", "demo", "file"):
                    raise ValueError("Сначала выберите источник")
                self.name = "RusXray-" + secrets.token_hex(24)
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if not self.lock.tryLock(0):
                    raise ValueError("MCP уже открыт в другом окне или папка недоступна")
                if not self.server.listen(self.name):
                    raise ValueError(self.server.errorString())
                self.path.write_text(self.name, encoding="ascii")
                self.timer.start()
                self.audit("MCP включён • только чтение")
            except (OSError, ValueError) as e:
                self.audit(str(e))
                self.enable.setChecked(False)
        else:
            if not self.w.board.training:
                self.w.board.interrupt("MCP отключён")
            self.server.close()
            self.timer.stop()
            self.control.setChecked(False)
            self.pending = None
            self.pinned.clear()
            for c in list(self.clients):
                c.abort()
            try:
                if self.path.read_text(encoding="ascii") == self.name:
                    self.path.unlink()
            except OSError:
                pass
            if self.lock.isLocked():
                self.lock.unlock()
            self.audit("MCP выключен")
        self.refresh()

    def connect_client(self):
        while self.server.hasPendingConnections():
            c = self.server.nextPendingConnection()
            if len(self.clients) >= 8:
                c.abort()
                c.deleteLater()
                continue
            self.clients.add(c)
            c.setReadBufferSize(4097)
            c.disconnected.connect(lambda s=c: self.drop(s))
            c.readyRead.connect(lambda s=c: self.receive(s))
            QTimer.singleShot(10000, lambda s=c: s.abort() if s in self.clients else None)
            self.receive(c)

    def drop(self, c):
        self.clients.discard(c)
        if self.pending and self.pending["socket"] is c:
            self.pending = None
        c.deleteLater()

    def reply(self, c, **data):
        if c not in self.clients:
            return
        msg = json.dumps(dict(data, source=self.w.mode), ensure_ascii=False, allow_nan=False)
        c.write(msg.encode() + b"\n")
        c.disconnectFromServer()

    def receive(self, c):
        if c not in self.clients or c.property("used"):
            return
        if c.bytesAvailable() > 4096:
            return c.abort()
        if not c.canReadLine():
            return
        c.setProperty("used", True)
        try:
            obj = json.loads(bytes(c.readLine()))
            tool, a = obj["tool"], obj["args"]
            if not self.server.isListening() or tool not in TOOLS or not isinstance(a, dict):
                raise ValueError("Запрос отклонён")
            self.audit(tool)
            result = self.dispatch(c, tool, a)
            if result is not None:
                self.reply(c, **result)
        except Exception as e:
            self.audit("Отказ • " + str(e)[:100])
            self.reply(c, error=str(e)[:220] or "Ошибка запроса")

    def frame(self, ts, m):
        self.serial += 1
        self.last_id = f"{self.session}-{self.serial}"
        self.frames[self.last_id] = (ts, m)
        if len(self.frames) > 64:
            self.frames.pop(next(iter(self.frames)))
        self.w.board.observe(ts, m)
        if self.pending and self.pending["tool"] == "fetch_stopped" and m.get("kind") == "full":
            self.pending["result"] = self.scope(self.last_id)[0]
            self.check()

    def observe(self, ts, m):
        t = m["t"]
        if t != "wave":
            self.w.board.observe(ts, m)
        if t == "state":
            self.state = m
        if t == "meter":
            self.meter = (ts, m)
        key = {"frame": "bus", "bytes": "uart", "trigger": "events", "insp": "events"}.get(t)
        if key:
            row = {str(k)[:32]: str(v)[:512] for k, v in list(m.items())[:12] if k != "d"}
            self.messages[key].append(dict(timestamp=ts, data=row))
        p = self.pending
        if not p:
            return
        if t == "state" and p["tool"] == "set_mode":
            if (m.get("view") == "scope" and p["target"] == "scope") or (
                m.get("app") == {"fault": "faults"}.get(p["target"], p["target"])
                and m.get("view") != "scope"
            ):
                p["result"] = dict(state=m)
        if m.get("id") == p["id"]:
            if t == "ack":
                p["ack"] = bool(m.get("ok"))
            elif t == "ctl" and p["tool"] in ("scope_settings", "scope_action", "configure_scope"):
                p["result"] = settings(m)
        if t == "screen" and p["tool"] == "device_screen" and m.get("y") == 239:
            panel = self.w.panel
            if not panel.busy and panel.lcd.next == 240 and panel.image is not None:
                p["result"] = dict(png=png(panel.image))
        self.check()

    def check(self):
        p = self.pending
        if not p:
            return
        if p["ack"] is False:
            result = dict(error="Прибор отклонил команду")
        elif p["ack"] and "result" in p:
            result = dict(ack=True, id=p["id"], **p["result"])
            if p["tool"] in WRITE:
                self.last_id = ""
                self.meter = None
                for rows in self.messages.values():
                    rows.clear()
        elif time.monotonic() > p["end"]:
            result = dict(
                error="Нет полного подтверждения USB. Проверьте состояние перед повтором."
            )
        else:
            return
        self.pending = None
        self.audit("Ошибка USB" if "error" in result else "Ответ прибора получен")
        self.reply(p["socket"], **result)

    def age(self, ts):
        return None if self.w.mode == "file" else round(time.time() - ts, 3)

    def scope(self, fid):
        fid = fid or self.last_id
        if fid in self.w.board.evidence and self.w.board.owner == self.session:
            self.pinned[fid] = self.w.board.evidence[fid]
        if fid not in self.frames and fid not in self.pinned:
            raise ValueError("Нет такого кадра. Получите новый кадр осциллографа.")
        # Model calls can span many seconds while RX17 keeps streaming.
        ts, m = self.pinned.pop(fid) if fid in self.pinned else self.frames[fid]
        self.pinned[fid] = (ts, m)
        if len(self.pinned) > 8:
            self.pinned.pop(next(iter(self.pinned)))
        y = volts(m)
        raw = decode(m)
        f, a = frame_spectrum(m)
        k = int(a.argmax())
        meta = dict(
            frame_id=fid,
            timestamp=ts,
            age_s=self.age(ts),
            sample_hz=m["hz"],
            samples=len(y),
            coupling=m.get("coupling"),
            range=m.get("range"),
            capture=m.get("kind"),
            min_v=float(y.min()),
            max_v=float(y.max()),
            vpp=float(np.ptp(y)),
            mean_v=float(y.mean()),
            rms_v=float(np.sqrt(np.mean(y * y))),
            ac_rms_v=float(y.std()),
            clipped=min(raw) <= 1 or max(raw) >= 254,
            fft_bin_hz=float(f[1]),
            peak_hz=float(f[k]) if a[k] > 1e-9 else None,
            peak_v=float(a[k]),
        )
        return meta, m, y, f, a

    def meter_values(self, count):
        if not self.meter:
            raise ValueError("Нет свежего показания мультиметра")
        ts, m = self.meter
        result = dict(
            timestamp=ts,
            age_s=self.age(ts),
            numeric=bool(m.get("num")),
            display=str(m.get("lcd", ""))[:100],
        )
        if not result["numeric"] or not self.w.points:
            return result, None
        x, y = np.array(list(self.w.points)[-count:]).T
        result.update(
            unit=self.w.unit,
            value=float(y[-1]),
            minimum=float(y.min()),
            maximum=float(y.max()),
            mean=float(y.mean()),
            samples=len(y),
        )
        return result, (x, y)

    def plot(self, meta, kind, x, y, xu, yu):
        chart = type(self.w.chart)()
        chart.resize(1050, 490)
        chart.overlay = None
        chart.banner = (
            f"RusXray   /   {self.w.mode.upper()}    {kind.upper()}    {meta.get('frame_id', '')}"
        )
        chart.data(x, y, xu, yu, "#ffbc63" if kind == "fft" else "#48e5c2")
        img = chart.grab()
        chart.deleteLater()
        return dict(**meta, kind=kind, png=png(img))

    def dispatch(self, c, tool, a):
        w = self.w
        if tool.startswith("board_"):
            if w.board.j and w.board.owner != self.session:
                raise ValueError(
                    "Журнал предыдущего источника. Сохраните его и начните новую проверку."
                )
            return w.board.dispatch(tool, a)
        if w.board.j and w.board.j.stage in ("waiting", "retry") and tool in WRITE:
            raise ValueError("Подтвердите или пропустите шаг проверки в Studio")
        if w.board.busy() and tool in (*WRITE, "fetch_stopped", "device_screen", "scope_settings"):
            raise ValueError("Дождитесь окончания замера")
        if tool in ("spectrum_peaks", "measure_window", "compare_frames"):
            meta, frame, *_ = self.scope(a["frame_id"])
            if tool == "compare_frames":
                if not a.get("reference_id"):
                    raise ValueError("Укажите эталонный кадр")
                baseline = self.scope(a["reference_id"])[0]
                return compare(baseline, meta)
            result = (
                interval(frame, a["first"], a["last"])
                if tool == "measure_window"
                else spectrum_report(frame, a["limit"])
            )
            return dict(frame=meta, **result)
        if tool == "input_analysis":
            from smart22 import inspect_input

            info, m, *_ = self.scope(a.get("frame_id"))
            return dict(
                frame_id=info["frame_id"], age_s=info["age_s"], **inspect_input(m, w.background)[0]
            )
        if tool == "panel_data":
            return w.desktop.live.info()
        if tool == "display_auto":
            w.desktop.check_remote()
            if not w.desktop.multi:
                raise ValueError("Нужна прошивка 2.2")
            w.desktop.kind.setCurrentIndex(6)
            w.desktop.refresh()
            return w.desktop.layout_data()
        if tool == "display_preview":
            img, src = w.desktop.preview_data(a["widgets"])
            return dict(
                png=png(img.scaled(480, 288)), size=[480, 288], published=False, preview_source=src
            )
        if tool == "display_build":
            return w.desktop.publish(a["widgets"], remote=True)
        if tool == "display_undo":
            return w.desktop.undo(remote=True)
        if tool == "display_layout":
            return w.desktop.apply_ai(**a)
        if tool == "status":
            if self.last_id:
                self.scope(self.last_id)
            return dict(
                studio=STUDIO_VERSION,
                panel22=w.desktop.multi,
                lcd_color=w.desktop.color,
                lcd30=w.desktop.extended,
                lcd_ink_count=64
                if w.desktop.extended
                else 16
                if w.desktop.color
                else 1
                if w.desktop.support
                else 0,
                lcd_background_count=4 if w.desktop.extended else 1 if w.desktop.support else 0,
                lcd_window=getattr(getattr(w.link, "lcd", None), "window", 1),
                lcd_last_ms=getattr(getattr(w.link, "lcd", None), "elapsed_ms", None),
                lcd_tiles=getattr(getattr(w.link, "lcd", None), "tiles", 0),
                lcd_supported=w.desktop.support,
                lcd_enabled=w.desktop.enabled.isChecked(),
                lcd_frames=w.link.lcd.completed if w.link else 0,
                lcd_failed=w.link.lcd.failed if w.link else 0,
                lcd_layout=w.desktop.layout_data(),
                board_session=w.board.j.info["session"]
                if w.board.j and w.board.owner == self.session
                else None,
                firmware=w.firmware if w.ready else None,
                control=self.control.isChecked(),
                state=self.state,
                latest_frame=self.last_id or None,
                frame_age_s=self.age(self.frames[self.last_id][0]) if self.last_id else None,
                meter_age_s=self.age(self.meter[0]) if self.meter else None,
                lost=w.lost,
                errors=w.bad,
                usb_fast=w.fast,
                output_requested=w.driving,
                available_modes=MODES,
                profiles=PROFILES,
            )
        if tool == "recent_messages":
            n = number(a, "limit", 1, 32)
            return dict(messages=list(self.messages[a["kind"]])[-n:], gaps_possible=True)
        if tool == "read_meter":
            return self.meter_values(number(a, "samples", 1, 10000))[0]
        if tool in ("graph", "decode_frame", "read_scope"):
            fid = a["frame_id"]
            if tool == "graph" and a["kind"] == "meter":
                if fid:
                    raise ValueError("Кадр применим только к осциллографу")
                meta, series = self.meter_values(10000)
                if not series:
                    raise ValueError("Нет численного показания")
                return self.plot(meta, "meter", *series, "с", w.unit)
            meta, m, y, f, amp = self.scope(fid)
            if tool == "read_scope":
                return meta
            if tool == "graph":
                if a["kind"] == "fft":
                    return self.plot(
                        meta, "fft", f, 20 * np.log10(np.maximum(amp, 1e-6)), "Гц", "дБ / 1 В"
                    )
                if a["kind"] != "scope":
                    raise ValueError("График не поддерживается")
                return self.plot(meta, "scope", np.arange(len(y)) * 1e6 / m["hz"], y, "мкс", "В")
            i = PROFILES.index(a["profile"])
            rate = m["hz"]
            baud = number(a, "baud", 0, 1000000)
            inv = bool(a["invert"])
            raw = decode(m)
            if not i and not baud:
                match = protocols.scan_can(raw, rate)
                if not match:
                    raise ValueError("Нет целого кадра CAN с корректной CRC")
                baud, inv = match
            elif not baud:
                baud = protocols.SPEEDS[i]
                if i == 6:
                    inv = True
            return dict(
                **meta,
                protocol=PROFILES[i],
                baud=baud,
                inverted=inv,
                report=protocols.describe(raw, rate, i, baud, inv),
            )
        if tool in WRITE and not self.control.isChecked():
            raise ValueError("Управление выключено в Studio")
        panel = w.panel
        if not w.ready or not w.link or w.mode != "usb":
            raise ValueError("Нужен подключённый DST-210")
        if self.pending or w.capture or w.sweep or w.driving or panel.busy:
            raise ValueError("Прибор занят. Завершите захват, чтение LCD или генерацию.")
        if tool in WRITE and panel.dirty:
            raise ValueError("Сначала завершите редактирование на пульте")
        target = None
        if tool == "set_mode":
            target = a["mode"]
            if target not in MODES:
                raise ValueError("Режим запрещён")
            cmd, kw = "app", dict(to=target)
        elif tool == "device_screen":
            cmd, kw = "screen", dict(direct=1)
        else:
            if not panel.scope or not w.fast or not panel.support:
                raise ValueError("Откройте осциллограф с поддержкой RX17 и ctl18")
            cmd = "ctl"
            if tool == "fetch_stopped":
                cmd, kw = "bulk", {}
            elif tool == "scope_settings":
                kw = dict(op=0)
            elif tool == "scope_action":
                kw = dict(op=1 + ("run", "stop", "single", "autoset").index(a["action"]))
            elif tool == "configure_scope":
                kw = configure(a)
            else:
                raise ValueError("Команда запрещена")
        if not w.send(cmd, **kw):
            raise ValueError("Очередь USB занята")
        self.pending = dict(
            socket=c, id=w.seq, tool=tool, ack=None, end=time.monotonic() + 6, target=target
        )
        if cmd == "screen":
            panel.busy = True
            panel.deadline = time.monotonic() + 5
            panel.lcd.next = 0
        if cmd == "bulk":
            w.capture = True
            w.deadline = time.monotonic() + 5
        if cmd == "app":
            w.send("get", what="state")
