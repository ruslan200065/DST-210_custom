"""Opt-in resource overlay for one exact FNIRSI release. No instruction patches."""

import hashlib
import struct

from stock_font import align_font

STOCK_SHA = "0d8caf0456bfae53072599266cf0cf968173ca355411f9f44772d5bddb5a48da"
APP_BASE = 0x08007000
LIMIT = 0x08075000
# File offsets to the first Chinese pointer of each audited resource group.
# Other language pointers are preserved. Cyrillic bitmap shapes are shared.
GROUPS = {
    0x9B58: ("Внимание",),
    0x9B78: ("Сброс отменит все изменения настроек!",),
    0x9B98: ("Назад",),
    0x9BD8: ("Ночь", "день"),
    0x9CB8: ("Низкий заряд!",),
    0x9CD8: ("Скоро выключение",),
    0x9F88: ("удалить?",),
    0x9FA8: ("Подтвердить",),
    0xB550: ("Связь:", "щуп:", "Режим:", "фронт:"),
    0x180A8: ("Сохранение...",),
    0x180C8: ("Сохранено",),
    0x180E8: ("Ошибка сохранения",),
    0x3BADC: ("Ожидание запуска...",),
    0x3BAFC: ("Автоизмерение...",),
    0x3BB1C: ("Автокоррекция...",),
    0x3BB3C: ("Вне предела",),
    0x3BB5C: ("Калибровка амплитуды...",),
    0x3BB7C: (
        "Вкл",
        "Выкл",
        "Част",
        "Пер",
        "зап+",
        "зап-",
        "Имп+",
        "Имп-",
        "Макс",
        "Мин",
        "Разм",
        "Амп",
        "RMS",
        "Сред",
    ),
    0x3BCCC: ("При смене режима проверьте гнезда щупов!",),
    0x3BD40: ("Мин", "Макс"),
    0x3BD88: (
        "Напр. DC",
        "Напр. AC",
        "Сопротивл.",
        "Прозвонка",
        "диод",
        "Индуктивн.",
        "Емкость",
        "Ток DC mA",
        "Ток AC mA",
        "Ток DC A",
        "Ток AC A",
        "Температура",
        "Частота",
        "Поиск NCV",
        "фаза LIVE",
        "Авто",
        "Самотест",
    ),
    0x3BE10: ("Норма", "Авто", "Один"),
    0x3BE28: ("Сигнал", "Параметры", "Послесвеч.", "Снимки"),
    0x3BEA8: ("удаление...",),
    0x3BEC8: ("Отмена",),
    0x3BEE8: ("Русский +",),
    0x3BF08: ("Версия:", "Модель:"),
    0x3BF48: (
        "Язык",
        "звук и свет",
        "При запуске",
        "Тема",
        "Автовыкл.",
        "доступ USB",
        "О приборе",
        "Сброс настроек",
    ),
    0x3C048: ("Нет",),
    0x3C068: ("Мультиметр",),
    0x3C088: ("Осциллограф",),
    0x3C0A8: ("Генератор",),
    0x3C0C8: ("Система",),
    0x3C0E8: ("Частота", "заполнение", "Амплитуда"),
    0x3C148: (
        "Синус",
        "Меандр",
        "Пила",
        "Полуволна",
        "Вся волна",
        "Ступени вверх",
        "Ступени вниз",
        "Рост exp",
        "Спад exp",
        "Сигнал DC",
        "Мультитон",
        "Импульс sinc",
        "лоренц",
    ),
    0x3C2F8: ("Настройки",),
}
# FNIRSI uses a reduced Cyrillic alphabet and shared Latin glyphs.
LOOKALIKES = str.maketrans("АВЕКМНОРСТХаеорсух", "ABEKMHOPCTXaeopcyx")
GLYPHS = set("АГИЛОПЧЯабвгдежзийклмнопрстуфхцчшщыьюя")


def encoded(label):
    text = label.translate(LOOKALIKES)
    missing = {c for c in text if not (32 <= ord(c) <= 126 or c in GLYPHS)}
    if missing:
        raise ValueError(f"Unsupported glyphs in {label}: {missing}")
    return text.encode("utf8") + b"\0"


def entries():
    for start, labels in GROUPS.items():
        for i, label in enumerate(labels):
            yield start + i * 4, label


def localize(stock):
    if hashlib.sha256(stock).hexdigest() != STOCK_SHA:
        raise ValueError("Russian overlay requires the original APP_DST-210_V0.2.0_261104.bin")
    output = bytearray(stock)
    align_font(stock, output)
    strings = {}
    seen = set()
    for pos, label in entries():
        orig = struct.unpack_from("<I", stock, pos)[0] - APP_BASE
        if pos in seen or pos % 4 or not 0x6A000 <= orig < len(stock):
            raise ValueError(f"Invalid resource offset {pos:#x}")
        seen.add(pos)
        source = stock[orig : stock.index(0, orig)].decode("utf8")
        if not any("\u4e00" <= c <= "\u9fff" for c in source):
            raise ValueError(f"Expected Chinese text at {pos:#x}")
        if label not in strings:
            strings[label] = APP_BASE + len(output)
            output.extend(encoded(label))
        struct.pack_into("<I", output, pos, strings[label])
    if APP_BASE + len(output) > LIMIT:
        raise ValueError("Resources would overlap RusXray")
    return bytes(output)
