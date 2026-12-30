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

## Bus monitor · Монитор протоколов

```json
{"t":"cmd","id":29,"do":"app","to":"can"}
{"t":"cmd","id":30,"do":"app","to":"decode"}
{"t":"frame","src":"bus19","proto":"CAN 2.0","baud":500000,"count":2,"title":"EXT 18DAF110","info":"DATA DLC 8  CRC OK ACK  OBD 1726.00 rpm","hex":"04 41 0C 1A F8 00 00 00 "}
```

Use either command to open a mode. The device sends at most one preview per capture window, containing the latest decoded record, if buffer space permits. The count is cumulative since the last reset of the decoder. Baud is zero for pulse profiles. The hex field contains up to eight bytes.

Выберите одну из двух команд для запуска режима. Если есть место в буфере, прибор передаёт последнюю запись окна. Поле count содержит число записей с последнего сброса декодера, baud равно нулю для импульсных профилей, hex содержит до восьми байтов.

## lcd20 · PC → LCD

Requires lcd20 and negotiated RX17 in scope RUN. The PC writes compact JSON commands with do=lcd, negative id, positive frame number f and part p. Wait for the matching ack before each next packet. Parts 0–19 each contain d with 128 Base64 characters for 96 bytes. Concatenate to 1920 bytes, row-major, 160×96, high bit first. Part 20 commits with crc equal to CRC32 of the raster masked to 31 bits. Part 21 releases the display. A new part 0 restarts assembly. The device leaves the last completed image in LCD memory while receiving the next one.

В осциллографе RUN при наличии lcd20 и RX17 команда lcd принимает 20 последовательных блоков по 96 байт, каждый в Base64 с подтверждением. Нумерация с нуля, старший бит слева. Блок 20 проверяет младшие 31 бит CRC32 всего изображения. Блок 21 выключает вывод. Без новых кадров действует тайм-аут около трёх секунд.

## lcd21 · 16 inks / 16 цветов

Requires RX17 and lcd21. Keep the lcd20 envelope, one outstanding packet and release p=21. Send p=22…45 for tiles 0…23, in row-major order across two columns and twelve rows. Each 80×8 tile contains 80 mask bytes (10 per row, MSB first), then 16 palette indices, one per five columns. Index order follows studio/color21.py. The fixed background is RGB565 0x0883. Commit p=46 checks the low 31 bits of CRC32 over all 2304 bytes. Send all tiles initially and after a NACK or timeout. Diff only against acknowledged data. An unchanged frame needs only a commit each second. The local scope resumes after about three seconds without a valid commit.

В режиме lcd21 первый кадр содержит 24 блока 80×8. В каждом 80 байт маски и 16 индексов цвета по пять столбцов. Команды 22–45 передают блоки, 46 проверяет младшие 31 бит CRC32 всех 2304 байт, 21 выключает вывод. После ошибки Studio повторяет полный кадр. Пока изображение не меняется, достаточно подтверждения раз в секунду. Без подтверждений прибор возвращается к осциллографу примерно через три секунды.

## panel22 · Mode-aware display / Экраны режимов

With panel22, state.panel is the numeric application ID. LCD21 commit adds a (target ID, default 9) and k (local action ticket, default 0). A mismatched mode rejects commit. A physical short press sends panelkey with a and k. Negative tickets flip local pages. A positive ticket is valid for one displayed board step only. MODE sends panellocal. panel telemetry supplements existing meter, bytes, frame and wave messages. Generator mv is configured swing, power values are mV, RC nf100 is hundredths of nF. The RC trace is normalized, with no calibrated time axis.

Для panel22 номер режима передаётся в state.panel. Поле a при подтверждении кадра задаёт режим, k связывает физическую OK с действием. Неверный режим отклоняется. panelkey возвращает a и k. Отрицательные номера переключают страницы. Положительный номер действует только для одного шага. MODE возвращает panellocal. Телеметрия panel дополняет meter, bytes, frame и wave. Размах генератора и величины питания задаются в мВ, nf100 — в сотых долях нФ. Кривая RC нормирована без калиброванной шкалы времени.

## lcd30 · RusXray 3

Each 5 × 8 cell keeps one 8-bit attribute. Bits 0–5 index 64 RGB565 inks and bits 6–7 select four backgrounds. Indices 0–15 are unchanged. Studio groups at most two data commands per write (400 bytes maximum), waits for both ACKs, then commits separately after all data ACKs. On failure it discards the baseline and uses single commands until reconnect. The full payload still occupies 2304 bytes.

В ячейке 5 × 8 доступны один цвет и один фон. Размер кадра остался 2304 байта. При передаче полного кадра 12 пар команд и одно подтверждение кадра заменяют 25 последовательных обменов. При ошибке Studio сбрасывает предыдущий кадр и до переподключения отправляет команды по одной. PNG и BMP приближаются к палитре экрана.

![FFT](images/lcd3-peaks.png) ![Waterfall](images/lcd3-waterfall.png)
