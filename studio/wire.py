import base64
import json
import struct
import zlib

MAGIC = b"\0RX7"
HDR = struct.Struct("<HHIIIIHHHHHH")


class Wire:
    def __init__(self):
        self.buf = bytearray()
        self.bad = self.gaps = self.count = 0
        self.seq = None

    def feed(self, chunk):
        self.count += len(chunk)
        b = self.buf
        b.extend(chunk)
        while b:
            if b[0] == 0:
                if len(b) < 40:
                    return
                n, flags, seq, hz, pv, ms, zero, gen, cap, start, total, rng = HDR.unpack_from(b, 4)
                if (
                    b[:4] != MAGIC
                    or not 8 <= n <= 2048
                    and not (flags & 1 and 0 < n < 8)
                    or not 0 < hz <= 100000000
                    or not pv
                    or flags > 3
                    or start + n > total
                    or total > 64000
                ):
                    self.bad += 1
                    del b[0]
                    continue
                if len(b) < 40 + n:
                    return
                if zlib.crc32(b[4 : 36 + n]) != struct.unpack_from("<I", b, 36 + n)[0]:
                    self.bad += 1
                    del b[0]
                    continue
                raw = b[36 : 36 + n]
                del b[: 40 + n]
                if self.seq is not None:
                    self.gaps += min(1000000, (seq - self.seq - 1) & 0xFFFFFFFF)
                self.seq = seq
                m = dict(
                    t="wave",
                    src="scope",
                    kind="live",
                    hz=hz,
                    perVolt=pv / 1000,
                    zero=zero,
                    ms=ms,
                    gen=gen,
                    seq=seq,
                    range=rng,
                    coupling="dc" if flags & 2 else "ac",
                    cnt=n,
                    d=base64.b64encode(raw).decode(),
                )
                if flags & 1:
                    m.update(t="capdata", cap=cap, at=start, crc=zlib.crc32(raw))
                yield m
            elif b[0] == 123:
                k = b.find(b"\n")
                magic = b.find(MAGIC)
                if magic > 0 and (k < 0 or magic < k):
                    self.bad += 1
                    del b[:magic]
                    continue
                if k < 0:
                    if len(b) > 131072:
                        self.bad += 1
                        b.clear()
                    return
                line = b[:k]
                del b[: k + 1]
                try:
                    try:
                        m = json.loads(line.decode())
                    except UnicodeError:
                        m = json.loads(line.decode("cp1251", "replace"))
                    if not isinstance(m, dict):
                        raise ValueError()
                    yield m
                except (ValueError, RecursionError):
                    self.bad += 1
            else:
                k = min([i for i in (b.find(b"{"), b.find(b"\0")) if i >= 0] + [len(b)])
                self.bad += 1
                del b[:k]
