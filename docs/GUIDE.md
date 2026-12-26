# RusXray firmware · Field guide

[English home](../README.md) · [Русский](GUIDE.ru.md) · [Build](BUILD.md)

## 1. Check the target

RusXray 1.8 beta 1 is for the **FNIRSI DST-210 with 1 MB flash**. The update combines the V0.2.0 factory application and RusXray. The USB controls and firmware have been tested with software fixtures only. Keep the original FNIRSI update available for rollback. If the hardware or flash capacity is uncertain, do not flash the update.

> [!WARNING]
> Disconnect probes and external circuits before updating. For USB use, start with an isolated, battery-powered low-voltage circuit. Verify that the PC, generator and circuit can share a ground. Do not use USB with mains-referenced nodes, unknown potentials or the primary side of power supplies. The software cannot change the safety rating of an instrument.

## 2. Install or restore

1. Download the [beta assets](https://github.com/ruslan200065/DST-210_custom/releases/tag/v1.8.0-beta.1). Check the file hashes against **SHA256SUMS.txt**.
2. With the instrument off, connect a USB data cable to a Windows PC. Hold **MODE** while powering on. Look for *Firmware Upgrade* and the *DST-210* drive.
3. Copy **DST210_V0.2.0_RusXray_1.8b1.bin** into the drive’s **Upgrade file** folder using Explorer. Wait for the unit to finish and power off. Only use the combined image.
4. Hold **RUN** while powering on to start RusXray. A normal power-on starts the factory application. To restore the original firmware, repeat the update procedure using the unmodified FNIRSI update file for your unit.

## Operating the DST-210 offline

After installation, unplug USB and start with RUN held down. The main menu has five pages. The small number on each tile matches the numbered entries below.

| Key | Main menu | Inside a mode |
| --- | --- | --- |
| ↑ ↓ | Move between rows | Choose the command shown at the bottom |
| ← → | Previous or next tile | Change the highlighted setting |
| OK | Open | Perform the selected action or reset a value |
| RUN | Stop background OUT if active | Start, hold or repeat the measurement |
| AUTO | Toggle hints | Show navigation help |
| MODE | Next page | Return to the menu |

The LCD examples use simulated signals. All instructions below refer to the instrument buttons and the Russian firmware UI.

## 1/5 · Measurements

**01 Мультиметр — Multimeter.** Choose **Вид** for trend, statistics or comparison. Store the current reading with **Эталон** and choose a tolerance of 1, 2, 5 or 10% with **Допуск**. Changing units or range resets the trend and reference.

**02 Осциллограф — Oscilloscope.** Choose time base and sensitivity, or use **Автошкала**. Select the trigger edge, AC/DC coupling or single capture from the bottom strip. RUN freezes the trace. The time and scale controls now pan and zoom. For a time difference, choose cursor A, enable the pair with OK and move it with ← →. Repeat for B. Choose 1 or 10 pixels per step. Persistence keeps 2, 4 or 8 traces.

**03 Журнал — Logger.** RUN starts a 60-second recording. Choose **Запись / обзор** to switch between recording and review. **04 Сигнал — Signal** runs identification again on RUN. **05 Тест RS232** includes a bit view, byte display, HEX and line quality. For a normal 3.3 V TTL line start with tile 24.

**06 АЧХ — Frequency response.** With USB disconnected, turn off the legacy generator in settings. Use a ×1 scope probe. For a reference, connect the tip to OUT and both grounds together. Press RUN and wait until OUT stops. Repeat without moving the probe to check for a result near 0 dB. For an actual test, insert an unpowered passive filter after the reference pass and move the probe to its output. The meter compares the fundamental at 18 frequencies from 50 Hz to 8 kHz. Narrow resonances may fall between points.

## 2/5 and 3/5 · Workbench and tools

| 07–12 · Workbench | 13–18 · Tools |
| :---: | :---: |
| ![07–12 · Workbench](images/bench.png) | ![13–18 · Tools](images/tools.png) |

**07–12.** Read resistor colors, solve Ohm’s law, size a divider and an LED resistor, monitor DC or open settings. In settings, ↑ ↓ selects a row and ← → changes its value. OK on a normal setting saves it. The buffer row has a separate erase confirmation. The legacy generator setting takes effect immediately.

**13–18.** Calculate RC cutoff and time constant, LC resonance, parallel resistance and PWM timing. Decode a capacitor marking such as 104 (100 nF) or use the stopwatch. The calculators do not drive OUT.

## 4/5 · Lab

| Lab menu | Sine setup |
| :---: | :---: |
| ![Lab menu](images/lab.png) | ![Sine setup](images/generator.png) |

> [!WARNING]
> For the passive tests below, unplug USB, use battery power and switch off the legacy generator in settings. Use a fully discharged, non-polar capacitor removed from the board. Never drive OUT from another source. Stop generation before rewiring. The disabled output is held low.

**19 Ёмкость — Capacitance**

```text
OUT ───[ 10 kΩ ]───┬─── Scope ×1
                   │
                100 nF
                   │
GND ───────────────┴─── GND
```

Choose the actual series resistance in **Резистор** and press RUN. The meter selects a square-wave frequency and estimates C from the step response. For 10 kΩ and 100 nF the ideal time constant is 1 ms. The displayed value is an estimate.

**20 RC-тест — Unknown RC pair**

```text
1   OUT ──[ 2.2 kΩ ]─────────────[ Rx ]──┬── Scope ×1
                                         Cx
     GND ────────────────────────────────┴── GND

2   OUT ──[ 2.2 kΩ ]──[ 10 kΩ ]──[ Rx ]──┬── Scope ×1
                                         Cx
     GND ────────────────────────────────┴── GND
```

Use a first-order low-pass filter with accessible input, output and ground. Start pass 1 with RUN. Wait for the second-pass prompt and OUT shutdown. Add 10 kΩ in series, leave the 2.2 kΩ in place and press RUN again. For Rx = 10 kΩ and Cx = 100 nF expect roughly 1.22 and 2.22 ms. The test does not determine ESR or identify arbitrary networks.

| Pulse output | FFT peak and harmonics |
| :---: | :---: |
| ![Pulse output](images/pulse.png) | ![FFT peak and harmonics](images/fft.png) |

**21 Генератор — Generator.** Select sine, pulse, triangle, rising or falling sawtooth, or a repeated 100-sample pseudorandom sequence. Set 1–10,000 Hz, nominal span, center and pulse duty. RUN toggles OUT. Enable **Фон** to keep OUT active while switching through the menu to the scope or FFT. RUN in the menu stops the background output.

**22 FFT-спектр.** The instrument subtracts the mean, applies a Hann window and computes a 1024-point FFT. Use RUN to pause. In **Максимум**, → enables peak hold and OK clears it. Displayed frequency spans are sampling settings, not measured analogue bandwidth.

**23 Сигнал + V** adds the separate DC meter reading to signal identification. **24 UART TTL** starts at 115200 baud, 8N1. On a low-voltage 3.3 V board, connect the ×1 tip to TX and the return to GND with power removed. If the board only transmits on boot, open the receiver first. Keep OUT off.

## 5/5 · Diagnostics

| Diagnostics menu | DC and AC ripple |
| :---: | :---: |
| ![Diagnostics menu](images/diagnostics.png) | ![DC and AC ripple](images/power.png) |

**25 Питание — Power.** Use an isolated low-voltage board with USB and OUT disconnected. With the board unpowered, set the selector to V. Connect COM and the scope ground to board ground. Connect V/Ω and the ×1 tip to the same supply test point. Leave the current jacks empty. After power-up the meter shows DC while the scope estimates peak-to-peak and RMS ripple. The two measurements are independent and unsynchronized.

**26 Сбои — Faults.** Choose pulses or the UART preset. Start with a stable signal and press RUN to capture a baseline. RUN again stops recording. Leaving this mode stops recording as well. Short glitches can fall between observation windows.

**27 Анализ — Analysis.** Press RUN to repeat recognition. For PWM inspect frequency, duty and period spread. For UART inspect baud, polarity and errors. A single input cannot confirm a multi-wire protocol.

| Events | Snapshot |
| :---: | :---: |
| ![Events](images/events.png) | ![Snapshot](images/snapshot.png) |

**28 Снимки — Snapshots.** Use ← → to browse events and OK for details. The latest 32 entries stay in RAM. The latest eight have slots for snapshots, when samples were available. A snapshot summarizes one 1024-sample block and may miss the exact instant of the fault. Power-off clears the log.

---

[Optional USB companion · Studio 1.2](../studio/README.md)
