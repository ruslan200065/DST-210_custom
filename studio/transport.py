"""Serial I/O and handshake. Only the worker thread touches the port."""

import json
import queue
import threading
import time

import serial

from lcd_wire import Uploader
from wire import Wire


def trusted(m):
    return (
        m.get("t") == "hello"
        and m.get("proto") == 1
        and m.get("dev") == "DST-210"
        and str(m.get("fw", "")).startswith("RusXray ")
    )


class Link(threading.Thread):
    def __init__(self, port):
        super().__init__(daemon=True)
        self.port = port
        self.stop = threading.Event()
        self.rx = queue.Queue(4096)
        self.tx = queue.Queue(64)
        self.error = ""
        self.remote = False
        self.bad = 0
        self.wire = Wire()
        self.lcd = Uploader()

        self.overflow = 0

    def _send_pending(self, port):
        try:
            cmd = self.tx.get_nowait()
        except queue.Empty:
            line = self.lcd.poll()
            if line:
                port.write(line)
            return
        port.write((json.dumps(cmd, separators=(",", ":")) + "\n").encode())
        if cmd["do"] == "out":
            self.remote = bool(cmd["hz"])

    def _receive(self, message):
        if self.lcd.accept(message):
            return
        try:
            self.rx.put_nowait((time.time(), message))
        except queue.Full:
            self.overflow += 1

    def _serve(self, port):
        ready = False
        deadline = time.monotonic() + 6
        try:
            while not self.stop.is_set():
                if not ready and time.monotonic() > deadline:
                    raise ValueError("Нет приветствия RusXray. Проверьте порт и прошивку.")
                if ready:
                    self._send_pending(port)
                for message in self.wire.feed(port.read(min(65536, port.in_waiting or 1))):
                    if message.get("t") == "hello":
                        if not trusted(message):
                            raise ValueError("Другой прибор или прошивка")
                        self.lcd.handshake(message.get("caps", []))
                        ready = True
                    if ready:
                        self._receive(message)
                self.bad = self.wire.bad + self.wire.gaps + self.overflow
        finally:
            if ready and self.remote and port.is_open:
                port.write(b'{"t":"cmd","id":0,"do":"out","hz":0}\n')

    def run(self):
        try:
            with serial.Serial(self.port, 115200, timeout=0.04, write_timeout=0.3) as port:
                self._serve(port)
        except Exception as e:
            self.error = str(e)
