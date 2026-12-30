<div align="center">

**English** · [Русский](README.ru.md)

# RusXray

### Custom firmware for the FNIRSI DST-210

![RusXray 3.0 beta 1](https://img.shields.io/badge/firmware-3.0_beta_1-48e5c2?style=flat-square&labelColor=132234)
![DST-210 1 MB](https://img.shields.io/badge/DST--210-1_MB-79baff?style=flat-square&labelColor=132234)
![FNIRSI V0.2.0](https://img.shields.io/badge/FNIRSI-V0.2.0-ffbc63?style=flat-square&labelColor=132234)
![Russian interface](https://img.shields.io/badge/UI-RU-48e5c2?style=flat-square&labelColor=132234)

**[Standard · BIN](https://github.com/ruslan200065/DST-210_custom/releases/download/v3.0.0-beta.1/DST210_V0.2.0_RusXray_3.0b1.bin)** · **[Русский + · BIN](https://github.com/ruslan200065/DST-210_custom/releases/download/v3.0.0-beta.1/DST210_V0.2.0_RusXray_3.0b1_RU_PLUS_V3.bin)** &nbsp; · &nbsp; [Install & restore](docs/GUIDE.md) &nbsp; · &nbsp; [Release & checksums](https://github.com/ruslan200065/DST-210_custom/releases/tag/v3.0.0-beta.1)

</div>

**RusXray runs on the DST-210 itself.** Hold **RUN** at power-on to open the Russian-language interface. Switch on normally to use the original FNIRSI application. Once installed, the meter works on battery power without a computer.

Use the generator and scope together to check a filter, measure DC voltage and ripple on one screen, or leave the meter watching a signal for intermittent faults. The five menu pages include 30 entries.

| 1/5 · Measurements | 25 · DC voltage and ripple |
| :---: | :---: |
| ![1/5 · Measurements](docs/images/ui3-menu.png) | ![25 · DC voltage and ripple](docs/images/power.png) |

*The 320 × 240 screens on this page come from the firmware display code running with simulated inputs. The English guide translates the Russian menu labels.*

> [!IMPORTANT]
> **Beta for the 1 MB DST-210 only.** The combined update includes FNIRSI V0.2.0. Keep the original update for recovery. This build has passed software tests only. Hardware behavior and measurement accuracy remain unverified.

## Which BIN to download

Both images contain the same RusXray 3.0 beta 1. Choose **one** file for a DST-210 with **1 MB** of flash. The difference appears when you boot FNIRSI V0.2.0 without holding RUN.

| Firmware | Factory menu |
|---|---|
| [Standard · BIN](https://github.com/ruslan200065/DST-210_custom/releases/download/v3.0.0-beta.1/DST210_V0.2.0_RusXray_3.0b1.bin) | Original languages and font bitmaps are unchanged. |
| [Русский + · RU_PLUS_V3](https://github.com/ruslan200065/DST-210_custom/releases/download/v3.0.0-beta.1/DST210_V0.2.0_RusXray_3.0b1_RU_PLUS_V3.bin) | Unified fonts, large digits and 97 Russian text entries in place of Chinese. |

Your language selection stays unchanged. Embedded artwork is preserved. Cyrillic rendering and label widths still need verification on a physical display.

**New in version 3**

- Hold **OK** to bookmark a mode and **MODE** to open favorites. Six slots last until power-off. **AUTO** shows help for all 30 modes.
- Choose Aurora, Daylight or Iris in **12 → Тема** and press OK to save. Modes 08–10 add power, divider and E24 LED resistor calculations.
- **Studio 3** measures and exports the A–B interval. The screen designer offers 64 inks and four backgrounds. MCP now supports 26 tools.

[Menu and controls](docs/UI3.md#english) · [Font comparison](docs/FONT3.md) · [Studio charts](docs/STUDIO3.md)

![FNIRSI V0.2.0 · RU_PLUS_V3](docs/images/font3.png)

## Install and open the menu

1. Disconnect all probes. With the instrument off, connect a USB data cable to a Windows PC. Hold **MODE** while turning it on.
2. Copy **the selected BIN** into the **Upgrade file** folder on the **DST-210** drive. Wait for the unit to switch off.
3. Disconnect USB. Hold **RUN** while powering on. In the menu, **MODE** changes pages, the arrows select a tile, **OK** opens it and **AUTO** shows hints.

[Read the operating guide and rollback steps](docs/GUIDE.md)

## What you can do on the instrument

### PC-rendered LCD over USB

**Automatic display** · Select **ПК → экран → Авто** in Studio 3.0. The LCD follows the active measurement mode. Tap **OK** to flip pages when a button is visible. **MODE** restores local control. The meter also works standalone.

| Multimeter | Power |
| :---: | :---: |
| ![DMM](docs/images/panel8.png) | ![DC](docs/images/panel28.png) |
| ![RC](docs/images/panel23.png) | ![CAN](docs/images/panel32.png) |

Previews use simulated data. The optional filtering overlay preserves the raw trace, measurements, FFT and CSV. [Compare against pickup and enable physical step confirmation](docs/MCP.md#panel22).

### Read CAN and other signals on the meter

| 29 · CAN — OBD-II response | 30 · Decoder — LIN packet |
| --- | --- |
| ![CAN at 500 kbit/s, 1726 rpm](docs/images/can.png) | ![LIN ID 12](docs/images/lin.png) |

**On menu page five**, open CAN for rate and polarity search. In the example above the meter reads extended ID 18DAF110, checks the CRC and shows engine speed. Open Decoder to choose a protocol manually. Both entries share 17 profiles including Modbus RTU, SBUS, CRSF, NEC and 1-Wire ROM.

[All profiles, controls and limits](docs/GUIDE.md#bus19) · [Studio example](studio/README.md)

### Follow a signal through a circuit

| 21 · Waveform generator | 22 · 1024-point FFT |
| :---: | :---: |
| ![21 · Waveform generator](docs/images/generator.png) | ![22 · 1024-point FFT](docs/images/fft.png) |

Select one of six waveforms from **1 Hz to 10 kHz**. Enable background output and switch to the scope or FFT. Inspect a waveform with A/B cursors and persistence, or hold spectral peaks. For a filter, the dedicated **АЧХ** mode compares a reference sweep with a second pass through the circuit at 18 frequencies from 50 Hz to 8 kHz.

### Catch an intermittent fault

| 26 · Event log | 28 · Signal snapshot |
| :---: | :---: |
| ![26 · Event log](docs/images/events.png) | ![28 · Signal snapshot](docs/images/snapshot.png) |

**Питание** combines DC readings from the meter with AC ripple from the scope. **Сбои** watches for events such as supply dips, missing pulses and frequency changes. The device keeps 32 events in RAM and reserves waveform space for the latest eight entries. Review them before power-off.

### Identify signals and components

- **Signal analysis** — inspect PWM frequency and duty cycle, look for UART activity, or monitor supply voltage alongside a signal. A dedicated TTL receiver includes a 115200 baud preset.
- **Capacitance and RC test** — estimate capacitance from a step response with a known series resistor. Two passes can estimate both parameters of a simple RC low-pass filter.
- **Bench tools** — read resistor bands and capacitor codes, size an LED resistor and calculate voltage dividers, RC filters and LC resonance.

## All five menu pages

| Page | Entries in screen order |
| --- | --- |
| 1 · Measurements | Multimeter · Oscilloscope · Log · Signal · RS232 test · Frequency response |
| 2 · Workbench | Resistor · Ohm’s law · Divider · LED · DC monitor · Settings |
| 3 · Tools | RC filter · LC circuit · Parallel resistors · PWM · Capacitor code · Stopwatch |
| 4 · Lab | Capacitance · RC test · Generator · FFT spectrum · Signal + V · TTL UART |
| 5 · Diagnostics | Power · Faults · Analysis · Snapshots · CAN · Decoder |

## Optional Windows companion

**RusXray Studio 3.0** adds USB remote control, longer recordings, reference overlays and exports. It is optional for both installation and standalone operation.

[Studio guide and screenshots](studio/README.md) · [USB](docs/USB.md)

**[Studio 3.0 and MCP for Windows x64](https://github.com/ruslan200065/DST-210_custom/releases/download/v3.0.0-beta.1/RusXrayStudio30-MCP-win64.zip)** · [Connect an AI agent](docs/MCP.md)

With operator permission an agent can select a mode, configure the scope, read the meter and compare a trace with the spectrum of the same capture.

**[Guided board checks](docs/MCP.md#board)**. An agent uses your schematic to propose test points. Studio configures the instrument after probe confirmation, compares readings and prepares a report. An offline training example is included.

**[LCD designer](docs/MCP.md#designer)** combines plots, readings and probe hints in a single layout. Build it manually or through MCP. The illustration uses fictional test points.

![Studio 3 · A–B](docs/images/studio3-cursors.png)

![Studio LCD preview](docs/images/designer3.png)

## Source and credits

[Firmware source](src/app) · [Build instructions](docs/BUILD.md) · [Update packer](tools/210/make_update.py)

RusXray is an independent project derived from [zeromem0/aprecio · 7dcf425](https://github.com/zeromem0/aprecio/tree/7dcf425a38ccf844ba641235a978fcd039d4aff4). The factory firmware belongs to FNIRSI. Supply the original archive separately when building locally.
