# RusXray Studio 3.0

[Back to firmware](../README.md) · [Русский](README.ru.md) · [Windows x64](https://github.com/ruslan200065/DST-210_custom/releases/download/v3.0.0-beta.1/RusXrayStudio30-MCP-win64.zip) · [USB](../docs/USB.md)

Optional Windows companion for RusXray. The standalone executable is unsigned. The UI is in Russian. The screenshots use demo signals and a test LCD stream.

![Remote panel](../docs/images/studio3-remote.png)

[USB display from Studio](../docs/MCP.md#panel22)

[A–B measurements and spectrogram](../docs/STUDIO3.md)

Open the instrument menu in the remote panel and choose Примерить to preview a theme. In the designer, click a swatch or right-click for auto color. Ctrl+Z and Ctrl+Y undo and redo draft changes.

With `status.lcd30`, choose from 64 inks and four backgrounds. Set `color` and `background` (auto, dark, navy, pine, grape). See the `display_preview` schema for names. Check the PNG before sending the same widgets to `display_build`. Verify `lcd_frames`, `lcd_failed` and `device_screen`. Auto FFT and waterfall colors indicate level. The peaks widget requires 16 × 3 or taller. For LCD21, Studio maps colors to the nearest of 16 inks.

## LCD designer

Open **ПК → экран → Конструктор экрана**. Drag, resize and save widgets in JSON. Install 2.1 for 16 widget colors. [Operator and MCP guide](../docs/MCP.md#designer) · [Inspection template](inspection.json)

![Studio 3.0](../docs/images/designer3.png)

## Guided board checks

Click **Проверка платы → Учебный пример**. The three-step example compares voltages on either side of a connector and measures output ripple. A live check uses an external MCP agent and requires local confirmation before each measurement. [Walkthrough and sample prompt](../docs/MCP.md#board).

![Board inspection](../docs/images/board-step.png)

## AI agent via MCP

Extract both EXEs from the ZIP into the same folder. Launch Studio, start Demo or connect a device and click **ИИ · MCP**. Copy the Codex or JSON configuration. Enable read access and optionally allow control. The local MCP server is optional.

[Setup, tool reference and diagnostic examples](../docs/MCP.md)

![MCP panel](../docs/images/studio-mcp.png)

## Connect Studio

Run **RusXrayStudio30.exe**. The interface is in Russian. Select **Демо** to explore the analysis tools without hardware. The remote panel requires a live connection. For actual measurements, start RusXray, click **Обновить** (refresh), choose the newly appearing COM port and click **Подключить** (connect). Close any serial monitor using that port. The update drive and the run-time serial port are different modes.

Open **Пульт** (remote) → **Осциллограф** (scope). The left area shows periodic LCD snapshots. The middle area sends key presses to the current firmware screen. The right area reads and edits the scope setup. **Считать** fetches current values and discards unsubmitted edits. **Применить + RUN** applies all fields together and starts a fresh capture. Save a stopped trace before doing this.

| Russian control | Function |
| --- | --- |
| Время / дел | 16 time bases from 1 µs/div to 100 ms/div |
| Чувствительность | R0–R9. Values are nominal at the input, without external probe attenuation. |
| Вход, Фронт | DC or AC coupling, rising or falling trigger |
| Запуск | Авто allows a timeout capture. По триггеру waits for a crossing. |
| Уровень | Следящий tracks the midpoint. Ручной holds the 0–255 ADC threshold. The mV value is an estimate. |
| Послесвечение, Курсоры | 0, 2, 4 or 8 previous traces. A and B are screen columns 0–299. |
| Один кадр, Автошкала | Wait for a single triggered capture or resume automatic range, timing and level selection. |
| Снять экран | Request one 320 × 240 LCD snapshot. Turn off Автообновление to reduce USB load. |

**STOP** freezes the instrument. **Загрузить STOP** transfers the snapshot, up to 64,000 samples. **Стоп-кадр** only freezes the PC view. In normal trigger mode, no trace may appear until the signal crosses the threshold. Try **Автошкала** to recover. The PC may poll the LCD while the trace changes, so some images can contain parts of consecutive frames.

**Мультиметр** opens the meter screen. Use up/down to select a function, left/right to adjust it and OK to execute. **Настройки** opens device settings. Save with OK on a regular setting. The buffer row has its own erase confirmation. **MODE** returns to the menu. Power-on, physical selector, leads and input sockets remain manual. PWR only sends a short press. Automatic inactivity shutdown is suspended during RX17 sessions. Disconnect Studio when finished.

## Measurements

- **Oscilloscope.** Wheel to zoom, two clicks for cursors, right-click to reset. Save a reference with **Запомнить эталон**. Match sample rate, coupling and frame length. The RMS difference compares sample indices with no phase alignment.
- **Fault capture.** Set voltage limits and click **Ловить сбой**. Choose a new JSONL file. The recorder keeps up to 20 frames on each side of the violating frame. It only sees data the meter delivers.
- **FFT and spectrogram.** The PC subtracts the mean and applies a Hann window. Colors show peak amplitude relative to 1 V. The newest row is at the bottom. Rows are indexed by frame rather than elapsed time.
- **Generator.** Turn off local outputs and enter scope RUN. Select **Генератор и АЧХ**. Five shapes, 1–10,000 Hz, 100–2800 mV peak-to-peak, 1.55 V center. Press Esc to request shutdown. The firmware expires the remote output lease after about 2.5 seconds without renewal in its main loop. Verify the output before connecting a circuit.
- **Sweep.** Connect OUT to a passive filter input, the ×1 probe to its output and returns to a common ground. Never connect two driven outputs. **Снять АЧХ** selects R6, adapts the time base and fits a sine at 32 points from 50 Hz to 10 kHz. The median of three frames is compared with the requested generator amplitude. This is a magnitude estimate without a second reference channel or phase measurement. Range and timing remain changed after the sweep.
- **Decoder.** Select a saved scope capture and use «Поиск CAN» for CAN. For other profiles choose protocol, rate and polarity and click «Разобрать кадр». UART at 115200 needs at least 691,200 samples/s. Firmware modes 29 and 30 also send summaries here. These summaries do not contain raw samples.

**Try it offline.** Click «Пример CAN» for a three-frame example. Frame two reports 1726 rpm and frame three is an unacknowledged RTR. [Profiles and limitations](../docs/GUIDE.md#bus19).

![Studio 3.0 CAN example](../docs/images/studio-can.png)
- **Storage.** **Запись** stores incoming measurement packets in JSONL. **Открыть** loads them. The viewer keeps the latest 2,000 frames, 100,000 readings of the current series and 10,000 log lines. Export a plot to CSV, a report to TXT or the window to PNG.

## Reporting a problem

Include the firmware and Studio versions, selected mode, coupling, range, time base, frame rate and any error counters. Use a short recording made on a non-sensitive test signal. Inspect recordings before sharing them because they can include UART traffic.

| Reference overlay | Spectrogram |
| :---: | :---: |
| ![Reference overlay](../docs/images/scope.png) | ![Spectrogram](../docs/images/spectrogram.png) |

| Frequency response | Meter trend |
| :---: | :---: |
| ![Frequency response](../docs/images/response.png) | ![Meter trend](../docs/images/meter.png) |
