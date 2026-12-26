# USB CDC · RX17 + ctl18

[English](../README.md) · [Русский](../README.ru.md)

Open the virtual COM port with DTR asserted. Wait for a protocol 1 hello from DST-210 with a RusXray version. Use compact JSON lines terminated by LF, shorter than 200 bytes. Match ACK by id. Do not send commands to an unidentified serial port.

Откройте виртуальный COM-порт с DTR. Дождитесь hello с DST-210, RusXray и proto=1. Команды — компактный JSON короче 200 байт с LF. Сопоставляйте подтверждения по id. Не отправляйте команды неопознанным устройствам.

```jsonl
{"t":"cmd","id":1,"do":"rx17","enable":1}
{"t":"cmd","id":2,"do":"app","to":"scope"}
{"t":"cmd","id":3,"do":"ctl","op":0}
{"t":"cmd","id":4,"do":"ctl","op":5,"tb":6,"r":6,"dc":1,"fall":0,"level":128,"man":0,"norm":0,"trail":1,"a":75,"b":225,"cur":1}
```

Check caps for rx17 and ctl18 first. The last example starts a new acquisition. The device returns a ctl snapshot with the same id and a separate ack. Check both. The setup is range-checked before changes are made.

Сначала проверьте наличие rx17 и ctl18 в caps. Последняя команда запускает новый захват. Прибор возвращает параметры ctl и отдельное подтверждение ack с тем же id. Перед изменениями проверяются диапазоны всех полей.

| op | Action · Действие |
| --- | --- |
| 0 | Read setup · Считать |
| 1 | Run · Запуск |
| 2 | Stop · Остановка |
| 3 | Single · Одиночный захват |
| 4 | Autoset · Автошкала |
| 5 | Apply all fields and run · Применить всё и запустить |

- tb 0–15, r 0–9. Tables / Таблицы — [remote.py](../studio/remote.py).
- dc, fall, man, norm, cur = 0/1. DC, falling edge, manual threshold, trigger-only mode, cursors / DC, спад, ручной порог, запуск по фронту, курсоры.
- level 0–255, trail 0–3 → 0/2/4/8 frames, a and b 0–299.
- screen + direct=1 → 240 JSON rows. Decode d as Base64, then triples (length minus one, RGB565 high byte, low byte). Строка должна содержать 320 пикселей. Строки идут по порядку от 0 до 239.
- key → k = up, down, left, right, ok, mode, auto, run, power. Duration / Длительность ms = 20–3000. No remote power-off / Удалённое выключение питания не поддерживается.

### Binary frames · Двоичные кадры

After RX17 negotiation JSON and binary messages share the same stream. A binary message starts with hex `00 52 58 37`. The little-endian header after magic is `<HHIIIIHHHHHH` in Python struct notation. Payload is unsigned 8-bit data. A final little-endian CRC32 covers the header after magic plus payload. See [wire.py](../studio/wire.py).

После включения RX17 двоичные кадры чередуются с JSON. После сигнатуры идут длина данных, флаги, номер, частота отсчётов, отсчёты на вольт ×1000, время в мс, ноль, частота OUT, номер захвата, смещение, полная длина и диапазон. CRC32 охватывает заголовок без сигнатуры и данные.

Fields in order are length, flags, sequence, sample rate, counts/V ×1000, device ms, zero, OUT Hz, capture ID, offset, total length and range. Flags bit 0 = STOP, bit 1 = DC. The bulk command transfers a stopped capture in chunks of at most 2048 bytes. Команда bulk загружает остановленный кадр блоками до 2048 байт.
