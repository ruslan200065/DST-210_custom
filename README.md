<div align="center">

**English  ·  [Русский](README.ru.md)**

# RusXray &nbsp; / &nbsp; Studio

### A USB workbench for the FNIRSI DST-210

![Firmware](https://img.shields.io/badge/RusXray-1.8_beta_1-48e5c2?style=flat-square&labelColor=132234)
![Studio](https://img.shields.io/badge/Studio-1.2-79baff?style=flat-square&labelColor=132234)
![Windows](https://img.shields.io/badge/Windows-x64-ffbc63?style=flat-square&labelColor=132234)
![Device](https://img.shields.io/badge/DST--210-1_MB-48e5c2?style=flat-square&labelColor=132234)

**[Download the beta](https://github.com/ruslan200065/DST-210_custom/releases/tag/v1.8.0-beta.1)** &nbsp; · &nbsp; [Setup & controls](docs/GUIDE.md) &nbsp; · &nbsp; [Build from source](docs/BUILD.md) &nbsp; · &nbsp; [USB](docs/USB.md)

</div>

Set a trigger on the PC, catch a transient on the meter, then examine the stopped capture in Studio. The DST-210 handles sampling and signal generation. Your PC keeps the history, computes the FFT and exports measurements.

![Remote controls with a simulated LCD stream](docs/images/remote.png)

> [!IMPORTANT]
> Experimental build for the **1 MB DST-210** with the **V0.2.0** factory base. Firmware and desktop UI are in Russian. The screenshots use demo data and a simulated LCD stream. This version has passed software tests only. USB throughput, calibration, trigger behavior and generator output still need hardware verification.

## First five minutes

1. Download `RusXrayStudio12.exe` and select **Демо**. No driver, meter or Python installation is needed for the demo.
2. Read the [installation and rollback guide](docs/GUIDE.md). Keep your original update file before changing the firmware.
3. Start RusXray with **RUN**, connect USB, choose the new COM port and click **Подключить**. Open **Пульт → Осциллограф**.

## Inside Studio

| Tool | What you can do |
| --- | --- |
| Remote panel | Read the LCD, press keys, set 16 time bases and 10 input ranges, select coupling, trigger slope and level. |
| Oscilloscope | Use two cursors, compare a reference trace and fetch up to 64,000 stopped samples with CRC32. |
| Spectrum | Inspect a Hann-windowed FFT or watch the last 240 spectral rows. |
| Generator | Choose five waveforms or sweep 32 frequencies from 50 Hz to 10 kHz for a magnitude estimate. |
| Fault capture | Keep up to 20 frames before and after a violation, review meter trends and export CSV, TXT, PNG or JSONL. |
| Digital signals | Decode UART 8N1, NEC and PWM on one input. View received bytes as HEX and ASCII. |

| Reference overlay | Spectrum history |
| --- | --- |
| ![Scope](docs/images/scope.png) | ![FFT](docs/images/spectrogram.png) |
| **Frequency response** | **Meter trend** |
| ![Gain](docs/images/response.png) | ![DMM](docs/images/meter.png) |

## Limits and credits

USB carries discrete captures. Events between frames may be missed. The rotary selector, leads and power-on sequence remain physical. Use only isolated low-voltage test circuits with a known common ground. Keep USB away from mains-referenced circuits.

Firmware derived from [zeromem0/aprecio · 7dcf425](https://github.com/zeromem0/aprecio/tree/7dcf425a38ccf844ba641235a978fcd039d4aff4). Independent project. FNIRSI owns the original firmware. The combined update includes its V0.2.0 application. The original factory archive must be supplied separately for local builds.
