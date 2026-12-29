import ctypes as C
import sys
from pathlib import Path

NAMES = [
    "Classic CAN",
    "LIN",
    "UART 8N1",
    "Modbus RTU",
    "NMEA 0183",
    "MIDI",
    "SBUS",
    "CRSF",
    "iBUS",
    "DMX512",
    "ИК NEC",
    "Sony SIRC",
    "DHT11",
    "DHT22",
    "WS2812B",
    "1-Wire ROM",
    "ШИМ",
]
SPEEDS = [500000, 19200, 115200, 9600, 4800, 31250, 100000, 420000, 115200, 250000] + [0] * 7


class Record(C.Structure):
    _fields_ = [
        ("title", C.c_char * 27),
        ("detail", C.c_char * 50),
        ("data", C.c_uint8 * 8),
        ("length", C.c_uint8),
    ]


class Log(C.Structure):
    _fields_ = [("rows", Record * 32), ("count", C.c_uint32), ("errors", C.c_uint32)]


decoder = None


def parse(raw, rate, mode, baud, invert):
    global decoder
    if decoder is None:
        path = (
            Path(__file__)
            .resolve()
            .with_name("rx19.dll" if sys.platform == "win32" else "librx19.so")
        )
        decoder = C.CDLL(str(path)).rx19
        decoder.argtypes = [C.POINTER(C.c_uint8)] + [C.c_int] * 5 + [C.POINTER(Log)]
        decoder.restype = C.c_int
    log = Log()
    data = (C.c_uint8 * len(raw)).from_buffer_copy(raw)
    status = decoder(data, len(raw), mode, int(rate), int(baud), int(invert), C.byref(log))
    return status, log


def describe(raw, rate, mode, baud, invert):
    try:
        status, log = parse(raw, rate, mode, baud if mode < 10 else 0, invert)
    except OSError:
        return "Не загружен модуль декодеров. Выполните сборку Studio по инструкции."
    if status:
        return {
            1: "Недостаточный перепад уровней",
            2: "Перегрузка АЦП. Увеличьте номер диапазона.",
            3: "Мало отсчётов. Для последовательной линии нужно минимум 6 на бит.",
        }.get(status, "Неверный формат кадра")
    rows = [
        f"Записей {log.count}    •    Отклонено {log.errors}    •    Последние 32 записи, до 8 байт данных в каждой",
        "",
    ]
    if not log.count:
        rows.append("Нет полных кадров. Проверьте протокол, полярность и длительность захвата.")
    for i in range(max(0, log.count - 32), log.count):
        r = log.rows[i % 32]
        rows.append(
            f"{i + 1:5}    {r.title.decode('ascii'):<16}    {bytes(r.data[: r.length]).hex(' ').upper():<23}    {r.detail.decode('ascii')}"
        )
    return "\n".join(rows)


# Auto scan requires a structurally valid frame including its CRC and tail.
def scan_can(raw, rate):
    for baud in (
        500000,
        250000,
        125000,
        1000000,
        100000,
        50000,
        83333,
        33333,
        800000,
        20000,
        10000,
    ):
        if rate < baud * 6:
            continue
        for invert in (False, True):
            try:
                status, log = parse(raw, rate, 0, baud, invert)
            except OSError:
                return None
            if not status and log.count:
                return baud, invert
    return None


def example():
    import base64
    import zlib

    return zlib.decompress(
        base64.b64decode(
            "eJztksENACEMw9a8kRnrJkBylAQBIk/UugY6xl75QEi9w1R7nbltH+LW5s9qTn8rErW34dDg3JrUXqX4KefUXRr1DmflrJX1hOMwUxzCnPHJuZqU/+P4HPV/HR91FkmKc2ucfyF70tgHlZPydNyIz4n5AS0gQxk="
        )
    )
