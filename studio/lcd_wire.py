"""ACK-gated LCD uploads. Only the serial thread touches the current transaction."""

import base64
import json
import queue
import time
import zlib
from collections import deque


def packets(seq, raw):
    if raw is not None and len(raw) != 1920:
        raise ValueError("LCD size")
    for p in range(21) if raw is not None else (21,):
        msg = dict(t="cmd", id=-(seq * 32 + p), do="lcd", f=seq, p=p)
        if p < 20:
            msg["d"] = base64.b64encode(raw[p * 96 : p * 96 + 96]).decode("ascii")
        if p == 20:
            msg["crc"] = zlib.crc32(raw) & 0x7FFFFFFF
        line = json.dumps(msg, separators=(",", ":")).encode("ascii") + b"\n"
        if len(line) > 200:
            raise ValueError("LCD packet")
        yield msg["id"], line


def tiles(seq, raw, base, app=9, token=0):
    """LCD21 commits a CRC over all 24 tiles, including the ones omitted."""
    if len(raw) != 2304:
        raise ValueError("LCD21 size")
    for i in range(25):
        offset = i * 96
        block = raw[offset : offset + 96]
        if i < 24 and base is not None and block == base[offset : offset + 96]:
            continue
        msg = dict(t="cmd", id=-(seq * 64 + 22 + i), do="lcd", f=seq, p=22 + i)
        if i < 24:
            msg["d"] = base64.b64encode(block).decode("ascii")
        else:
            msg.update(crc=zlib.crc32(raw) & 0x7FFFFFFF, a=app, k=token)
        line = json.dumps(msg, separators=(",", ":")).encode("ascii") + b"\n"
        if len(line) > 200:
            raise ValueError("LCD21 packet")
        yield msg["id"], line


class Uploader:
    def __init__(self):
        self.mail = queue.Queue(1)
        self.seq = self.completed = self.failed = 0
        self.current = self.waiting = None
        self.stop = False
        self.last = 0
        self.tiles = 0
        self.context = None
        self.base = self.pending = None

        self.inflight = set()
        self.window = 1
        self.elapsed_ms = None
        self.started = 0

    def handshake(self, caps):
        # A reboot loses both the LCD baseline and any partial transaction.
        self.base = self.current = self.pending = self.context = self.waiting = None
        self.inflight.clear()
        self.window = 2 if "lcd30" in caps else 1
        self.elapsed_ms = None
        self.last = 0
        try:
            self.mail.get_nowait()
        except queue.Empty:
            pass

    def _abort(self):
        self.failed += 1
        self.current = self.base = self.waiting = None
        self.inflight.clear()
        self.window = 1

    def offer(self, raw, app=9, token=0):
        try:
            self.mail.get_nowait()
        except queue.Empty:
            pass
        self.mail.put_nowait((raw, app, token))

    def poll(self):
        now = time.monotonic()
        if self.inflight:
            if now < self.deadline:
                return
            self._abort()
        if not self.current:
            try:
                raw, app, token = self.mail.get_nowait()
            except queue.Empty:
                return
            if self.context != (app, token):
                self.context = app, token
                self.base = None
            self.color = raw is not None and len(raw) == 2304
            if self.color and raw == self.base and now - self.last < 1:
                return
            self.seq = self.seq % 25000000 + 1
            self.pending = raw if self.color else None
            self.current = deque(
                tiles(self.seq, raw, self.base, app, token)
                if self.color
                else packets(self.seq, raw)
            )
            self.stop = raw is None
            self.started = now
        # Two data commands are <=400 B in the 512 B device RX buffer.
        # The commit is always separate, after every data ACK has arrived.
        count = (
            min(self.window, len(self.current) - 1) if self.color and len(self.current) > 1 else 1
        )
        batch = [self.current.popleft() for _ in range(count)]
        self.inflight = {seq for seq, _ in batch}
        self.waiting = batch[0][0]
        self.deadline = now + 0.65
        return b"".join(line for _, line in batch)

    def accept(self, m):
        if m.get("t") != "ack" or m.get("id", 0) >= 0:
            return False
        key = m["id"]
        if key not in self.inflight:
            return True
        if not m.get("ok"):
            self._abort()
            return True
        self.inflight.remove(key)
        self.waiting = next(iter(self.inflight), None)
        if self.current:
            if self.color:
                self.tiles += 1
        else:
            self.base = self.pending
            self.current = None
            if not self.stop:
                self.completed += 1
                self.last = time.monotonic()
                self.elapsed_ms = round((self.last - self.started) * 1000, 1)
        return True
