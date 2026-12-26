# From the first boot to a captured trace

[English home](../README.md) · [Русский](GUIDE.ru.md) · [Build](BUILD.md)

## 1. Check the target

RusXray 1.8 beta 1 is for the **FNIRSI DST-210 with 1 MB flash**. The update combines the V0.2.0 factory application and RusXray. The USB controls and firmware have been tested with software fixtures only. Keep the original FNIRSI update available for rollback. If the hardware or flash capacity is uncertain, use the Studio demo first.

> [!WARNING]
> Disconnect probes and external circuits before updating. For USB use, start with an isolated, battery-powered low-voltage circuit. Verify that the PC, generator and circuit can share a ground. Do not use USB with mains-referenced nodes, unknown potentials or the primary side of power supplies. The software cannot change the safety rating of an instrument.

## 2. Install or restore

1. Download the [beta assets](https://github.com/ruslan200065/DST-210_custom/releases/tag/v1.8.0-beta.1). Check the file hashes against **SHA256SUMS.txt**. Windows Studio is a standalone, unsigned executable.
2. With the instrument off, connect a USB data cable to a Windows PC. Hold **MODE** while powering on. Look for *Firmware Upgrade* and the *DST-210* drive.
3. Copy **DST210_V0.2.0_RusXray_1.8b1.bin** into the drive’s **Upgrade file** folder using Explorer. Wait for the unit to finish and power off. Only use the combined image.
4. Hold **RUN** while powering on to start RusXray. A normal power-on starts the factory application. To restore the original firmware, repeat the update procedure using the unmodified FNIRSI update file for your unit.

## 3. Connect Studio

Run **RusXrayStudio12.exe**. The interface is in Russian. Select **Демо** to explore the analysis tools without hardware. The remote panel requires a live connection. For actual measurements, start RusXray, click **Обновить** (refresh), choose the newly appearing COM port and click **Подключить** (connect). Close any serial monitor using that port. The update drive and the run-time serial port are different modes.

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

## 4. Measurements

- **Oscilloscope.** Wheel to zoom, two clicks for cursors, right-click to reset. Save a reference with **Запомнить эталон**. Match sample rate, coupling and frame length. The RMS difference compares sample indices with no phase alignment.
- **Fault capture.** Set voltage limits and click **Ловить сбой**. Choose a new JSONL file. The recorder keeps up to 20 frames on each side of the violating frame. It only sees data the meter delivers.
- **FFT and spectrogram.** The PC subtracts the mean and applies a Hann window. Colors show peak amplitude relative to 1 V. The newest row is at the bottom. Rows are indexed by frame rather than elapsed time.
- **Generator.** Turn off local outputs and enter scope RUN. Select **Генератор и АЧХ**. Five shapes, 1–10,000 Hz, 100–2800 mV peak-to-peak, 1.55 V center. Press Esc to request shutdown. The firmware expires the remote output lease after about 2.5 seconds without renewal in its main loop. Verify the output before connecting a circuit.
- **Sweep.** Connect OUT to a passive filter input, the ×1 probe to its output and returns to a common ground. Never connect two driven outputs. **Снять АЧХ** selects R6, adapts the time base and fits a sine at 32 points from 50 Hz to 10 kHz. The median of three frames is compared with the requested generator amplitude. This is a magnitude estimate without a second reference channel or phase measurement. Range and timing remain changed after the sweep.
- **Decoder.** Select a frame, polarity and UART 8N1, NEC or PWM. For 115200 baud use at least 691,200 samples/s. SPI, I²C and I²S need additional synchronized lines and are not decoded.
- **Storage.** **Запись** stores incoming measurement packets in JSONL. **Открыть** loads them. The viewer keeps the latest 2,000 frames, 100,000 readings of the current series and 10,000 log lines. Export a plot to CSV, a report to TXT or the window to PNG.

## 5. Reporting a problem

Include the firmware and Studio versions, selected mode, coupling, range, time base, frame rate and any error counters. Use a short recording made on a non-sensitive test signal. Inspect recordings before sharing them because they can include UART traffic.
