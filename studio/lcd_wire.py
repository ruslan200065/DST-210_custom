"""Stop-and-wait LCD uploads. Only the serial thread touches the current transaction."""

import base64
import json
import queue
import time
import zlib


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

    def offer(self, raw, app=9, token=0):
        try:
            self.mail.get_nowait()
        except queue.Empty:
            pass
        self.mail.put_nowait((raw, app, token))

    def poll(self):
        now = time.monotonic()
        if self.waiting is not None:
            if now < self.deadline:
                return
            self.failed += 1
            self.waiting = self.current = self.base = None
        if not self.current:
            try:
                raw, app, token = self.mail.get_nowait()
            except queue.Empty:
                return
            if self.context != (app, token):
                self.context = (app, token)
                self.base = None
            self.color = raw is not None and len(raw) == 2304
            if self.color and raw == self.base and now - self.last < 1:
                return
            self.seq = self.seq % 25000000 + 1
            self.pending = raw if self.color else None
            self.current = (
                tiles(self.seq, raw, self.base, app, token)
                if self.color
                else packets(self.seq, raw)
            )
            self.stop = raw is None
        self.waiting, line = next(self.current)
        self.deadline = now + 0.65
        return line

    def accept(self, m):
        if m.get("t") != "ack" or m.get("id", 0) >= 0:
            return False
        if self.waiting == m["id"]:
            p = -self.waiting % (64 if self.color else 32)
            self.waiting = None
            if not m.get("ok"):
                self.failed += 1
                self.current = self.base = None
            elif self.color and p < 46:
                self.tiles += 1
            elif p >= 20:
                self.base = self.pending
                self.current = None
                if not self.stop:
                    self.completed += 1
                    self.last = time.monotonic()
        return True
