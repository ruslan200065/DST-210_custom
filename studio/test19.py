"""Independent signal fixtures. Run from studio/ after compiling decode19.cpp."""

import functools
import operator
import random

from protocols import SPEEDS, example, parse, scan_can


def bits(x, n):
    return [int(c) for c in f"{x:0{n}b}"]


def wave(seq, scale=1, inv=False):
    return bytes(200 if (bool(x) ^ inv) else 88 for x in seq for _ in range(scale))


def frame(ident, data, ext=False, rtr=False, ack=True, bad=False):
    v = [0] + bits(ident >> 18 if ext else ident, 11)
    if ext:
        v += [1, 1] + bits(ident & 0x3FFFF, 18) + [int(rtr), 0, 0]
    else:
        v += [int(rtr), 0, 0]
    v += bits(len(data), 4)
    if not rtr:
        for x in data:
            v += bits(x, 8)
    # Independent polynomial division over GF(2)
    poly = int("".join(map(str, v)), 2) << 15
    while poly.bit_length() > 15:
        poly ^= 0xC599 << (poly.bit_length() - 16)
    v += bits(poly ^ int(bad), 15)
    out = []
    for x in v:
        out.append(x)
        if len(out) >= 5 and out[-5:] == [x] * 5:
            out.append(1 - x)
    return [1] * 12 + out + [1, int(not ack)] + [1] * 11


def serial(data, mode=2, prefix=0):
    seq = [1] * 18 + ([0] * prefix + [1] * 3 if prefix else [])
    for x in data:
        b = bits(x, 8)[::-1]
        seq += [0] + b + ([sum(b) % 2] if mode == 6 else []) + [1] * (2 if mode in (6, 9) else 1)
    return seq + [1] * 12


def packets(seq, mode, scale=8, fs=0, inv=False, baud=None):
    if baud is None:
        baud = SPEEDS[mode]
    if not fs:
        fs = baud * scale
    status, log = parse(wave(seq, scale, inv), fs, mode, baud, inv)
    assert status == 0, (mode, status)
    return log


def packet(seq, mode, **kw):
    log = packets(seq, mode, **kw)
    assert log.count, (mode, log.errors)
    return log.rows[0]


def crc(data, poly):
    c = 0
    for v in data:
        c ^= v
        for _ in range(8):
            c = ((c << 1) ^ (poly if c & 128 else 0)) & 255
    return c


def runs(*durations):
    return [i % 2 for i, n in enumerate(durations) for _ in range(n)]


def test():
    rng = random.Random(1937)
    for i in range(240):
        ext = i % 2 == 1
        rtr = i % 7 == 0
        ident = rng.randrange(1 << (29 if ext else 11))
        payload = rng.randbytes(i % 9)
        seq = frame(ident, payload, ext, rtr, ack=i % 3 != 0)
        record = packet(seq, 0, inv=bool(i % 4), scale=6 + i % 10)
        assert int(record.title.split()[1], 16) == ident
        assert bytes(record.data[: record.length]) == (b"" if rtr else payload)
        assert (b"NO ACK" in record.detail) == (i % 3 == 0)
        assert packets(frame(ident, payload, ext, rtr, bad=True), 0).count == 0
        assert packets(seq[:-11], 0).count == 0
    for ident, ext in [(0x7E8, False), (0x18DAF110, True)]:
        for pid, val, label in [
            (5, 90, b"50 C"),
            (13, 40, b"40 km/h"),
            (15, 35, b"-5 C"),
            (11, 99, b"99 kPa"),
            (17, 255, b"100 %"),
        ]:
            assert label in packet(frame(ident, bytes([3, 65, pid, val]), ext), 0).detail
        assert (
            b"1726.00 rpm" in packet(frame(ident, bytes.fromhex("04 41 0C 1A F8"), ext), 0).detail
        )
    assert b"OBD" not in packet(frame(0x123, bytes.fromhex("03 41 0D 40")), 0).detail
    assert scan_can(example(), 6000000) == (500000, False)
    assert scan_can(bytes(255 - v for v in example()), 6000000) == (500000, True)
    pair = frame(0x123, b"\x00\xff") + frame(0x18DA10F1, b"\x10\x20", True)
    assert packets(pair, 0).count == 2
    assert packets([1] * 12 + [0] * 9 + [1] * 9, 0).count == 0
    assert not packets([int(rng.random() > 0.5) for _ in range(6000)], 0).count
    for rate in [
        10000,
        20000,
        33333,
        50000,
        83333,
        100000,
        125000,
        250000,
        500000,
        800000,
        1000000,
    ]:
        assert packets(pair, 0, baud=rate, scale=12).count == 2
    # UART and LIN PID 0x92 corresponds to ID 0x12
    assert packet(serial([0x42, 0x55]), 2).data[0] == 0x42
    for checksum in [0xFC, 0x6A]:
        assert packet(serial([0x55, 0x92, 1, 2, checksum], 1, 14), 1).title == b"LIN ID 12"
    assert not packets(serial([0x55, 0x92, 1, 2, 0], 1, 14), 1).count
    assert not packets(serial([0x55, 0x12, 1, 2, 0xFC], 1, 14), 1).count
    mod = bytes.fromhex("01 03 00 00 00 0A C5 CD")
    assert packet(serial(mod), 3).title == b"RTU 1 / 03"
    assert not packets(serial(mod[:-1] + b"\x00"), 3).count
    text = b"GPGGA,123519,4807.038,N,01131.000,E"
    msg = b"$" + text + b"*%02X" % functools.reduce(operator.xor, text) + b"\r\n"
    assert b"GPGGA" in packet(serial(msg), 4).title
    assert not packets(serial(msg.replace(b"4807", b"4808")), 4).count
    m = packets(serial([0x90, 60, 90, 64, 0]), 5)
    assert m.count == 2 and b"OFF" in m.rows[1].title
    sb = bytes([15]) + bytes(22) + bytes([8, 0])
    assert b"FAILSAFE" in packet(serial(sb, 6), 6, inv=True).title
    cr = bytes([0x16]) + bytes([0x11] * 22)
    cr = bytes([0xC8, 24]) + cr + bytes([crc(cr, 0xD5)])
    assert b"CH1" in packet(serial(cr), 7).detail
    assert not packets(serial(cr[:-1] + bytes([cr[-1] ^ 1])), 7).count
    ib = bytes([32, 64]) + b"\xdc\x05" * 14
    ib += (65535 - sum(ib)).to_bytes(2, "little")
    assert b"1500" in packet(serial(ib), 8).detail
    assert packet(serial([0, 5, 7, 9], 9, 26), 9).data[1] == 7
    nec = [1] * 30 + runs(9000, 4500)
    for x in [0x12, 0xED, 0x31, 0xCE]:
        for b in bits(x, 8)[::-1]:
            nec += runs(560, 1690 if b else 560)
    assert b"31" in packet((nec + runs(560, 1000))[::2], 10, scale=1, fs=500000).detail
    for size in (12, 15, 20):
        sony = [1] * 200 + runs(2400, 600)
        for b in bits(0x1AF, size)[::-1]:
            sony += runs(1200 if b else 600, 600)
        assert str(size).encode() in packet(sony + [1] * 2600, 11, scale=1, fs=1000000).title
    for mode, data in [(12, [52, 0, 23, 0]), (13, [2, 34, 0, 230])]:
        seq = [1] * 200 + runs(80, 80)
        for x in data + [sum(data) & 255]:
            for b in bits(x, 8):
                seq += runs(50, 70 if b else 26)
        assert packet(seq + runs(50, 100), mode, scale=1, fs=1000000).title == b"23.0 C"
    led = [0] * 700
    for b in bits(0x00FF00, 24):
        led += [1] * (10 if b else 4) + [0] * (5 if b else 11)
    assert packet(led, 14, scale=1, fs=12000000).title == b"#FF0000"
    rom = bytes([0x28, 1, 2, 3, 4, 5, 6])
    check = int(f"{crc([int(f'{x:08b}'[::-1], 2) for x in rom], 0x31):08b}"[::-1], 2)
    wire = [1] * 40 + runs(490, 30, 110, 440)
    for x in b"\x33" + rom + bytes([check]):
        for b in bits(x, 8)[::-1]:
            wire += runs(6, 64) if b else runs(60, 10)
    assert packet(wire, 15, scale=1, fs=1000000).title == b"READ ROM"
    assert packet(runs(750, 250, 750, 250), 16, scale=1, fs=1000000).title == b"1000 Hz"
    print(
        "PASS 17 profiles, 240 Classic CAN frames plus corrupted and truncated variants, invert, 11 CAN rates"
    )


if __name__ == "__main__":
    test()
