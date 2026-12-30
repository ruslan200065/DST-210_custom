# RusXray Studio 3.0 · AI agents over MCP

[Back to firmware](../README.md) · [Русский](MCP.ru.md) · [Download Studio + MCP](https://github.com/ruslan200065/DST-210_custom/releases/download/v3.0.0-beta.1/RusXrayStudio30-MCP-win64.zip)

Start offline on Windows x64 using Demo. For hardware measurements use RusXray 3.0 beta 1 on a DST-210. The PC-rendered LCD requires firmware 2.0 or later with lcd20 capability.

<a id="panel22"></a>

## Display modes and weak signals

1. Install 3.0 and launch Studio 3.0. Select **ПК → экран → Авто • режим прибора** and enable uploads. Firmware 2.0 and 2.1 retain scope RUN only. Menu and settings stay local.
2. Studio switches to automatic layouts on mode changes. Supported modes are scope RUN, DMM, logger, UART tester, CAN, decoder, FFT, power, faults, events, generator, capacitance and RC tester. DMM statistics cover up to 500 same-series readings. Generator graphics show settings. Use a separate capture to measure actual output. Event summaries can miss rapid changes.
3. Tap **OK** to flip pages with a button. **MODE** returns control to the device. Without updates, the local screen returns after about three seconds. Select generator mode locally. Start output and RC excitation locally. The device retains its local display during RC excitation. MCP cannot start generation.
4. Start guided testing in DMM or scope RUN. Enable MCP control and the separate physical OK checkbox in the display dialog. Check both probe locations, mode and limits in Studio. Only after placing probes, press OK on the meter for the displayed step. Long or unsupported labels require Studio confirmation. Use OK to page through final hypotheses and checks.
5. In Scope, RAW keeps the original waveform. With the probe disconnected use at least 80 ms at 500 samples/s or more. Click **Запомнить фон** and choose **RAW + без фона**. Teal shows original samples and gold shows a processed copy. Select RAW or forget the background to cancel. A reference overlay takes precedence. Uncheck **Стаб. Y** to magnify small changes.

**Limits.** The 50/60 Hz advisory cannot establish a disconnected probe. The detector fits a fundamental and two harmonics. Subtraction is restricted to matching acquisition settings and similar background levels. Genuine tones at those frequencies can also be attenuated in the copy. Otherwise the overlay only smooths quiet regions while protecting sharp changes. Measurements, triggers, FFT, CSV and reports use the original samples. Signals below ADC resolution cannot be guaranteed detectable.

**Designer.** New widgets include dial, ring, led, table, waterfall, component (R/C/RC), button, seven, notice and scroll. Use reading for the active quantity, peak-to-peak voltage on the scope. The rolling waveform shows envelopes of separate frames with gaps between acquisitions. Allow several frames for the waterfall to fill.

![Demo](images/designer3.png)

## Color LCD 2.1

Open the designer, load «Цветной сигнал» or signal21.json, choose a widget and color, then click «Обновить блок» and «Применить в Studio». Enable transmission in RUN. Auto bars are green within range, yellow within 10% of the span from either boundary and red outside. Clipped values and bars turn red. Auto result colors follow the inspection outcome. Probe hints have selectable colors. Studio’s «Стаб. Y» sets a minimum scope span of 16 USB steps. Turn it off to magnify weak signals. CSV and measurements stay unchanged.

With `status.lcd30`, choose from 64 inks and four backgrounds. Set `color` and `background` (auto, dark, navy, pine, grape). See the `display_preview` schema for names. Check the PNG before sending the same widgets to `display_build`. Verify `lcd_frames`, `lcd_failed` and `device_screen`. Auto FFT and waterfall colors indicate level. The peaks widget requires 16 × 3 or taller. For LCD21, Studio maps colors to the nearest of 16 inks.

![Demo](images/signal21.png)

## Setup

1. Extract **RusXrayStudio30.exe** and **RusXrayMCP.exe** together in a permanent directory. Verify SHA-256. Both files are unsigned.
2. Launch **RusXrayStudio30.exe**. Choose **Демо**, open an archive or connect to a DST-210. Studio owns the serial port.
3. Click **ИИ · MCP**. **Копировать для Codex** copies TOML with the actual executable path. Add it once to **%USERPROFILE%\.codex\config.toml**, replacing any existing rusxray block. For another stdio client, click **Копировать JSON** and merge the rusxray entry into mcpServers. [Codex MCP setup](https://developers.openai.com/codex/mcp)
4. Restart or reload the client. It launches RusXrayMCP.exe. Regenerate configuration if you move the files.
5. Tick the first checkbox for reading. A separate checkbox permits mode and scope changes over USB. Save important captures first. The main window button shows the current access level.

![MCP permissions and activity](images/studio-mcp.png)

**Try this offline**

> Call status and identify the source. If it is demo, call read_scope and request both scope and fft graphs with the same frame_id. Show the largest peak, peak-to-peak voltage, mean and any signs of clipping.

The usual demo peak is around 1 kHz. A test MCP client received these images for a single frame.

![Scope via MCP](images/agent-scope.png)
![FFT of the same frame](images/agent-fft.png)

**Example for a low-voltage board**

> I placed a ×1 probe at a 3.3 V regulator output and verified common ground. Verify usb as the source, select the scope, read the setup and use DC coupling. Get a fresh trace. Increase the range if clipped. Report mean, peak-to-peak and the ripple spectrum. Separate observations from hypotheses and wait for confirmation before moving to another test point.

The operator handles probe placement, attenuation and the physical meter setting. With USB attached use isolated low-voltage circuits with verified common ground only. Avoid mains, primary circuits and unknown potentials. The dmm command opens a screen. It cannot change the hardware selector or leads.

<a id="lcd20"></a>

## PC-rendered LCD

1. Install RusXray 3.0 beta 1 and extract both Studio 3.0 EXEs. Connect to the device COM port, open scope RUN and turn off the generator.
2. Click **ПК → экран**. Demo works for preview. Choose scope, FFT, trend over the last 154 updates or large digits. Select two metrics. Trend tracks the first one. Plots auto-scale. FFT shows the top 65 dB relative to peak up to half the sample rate.
3. For custom artwork choose **Моё изображение** and open a local PNG or BMP. Use bright lines on black. Studio preserves the aspect ratio. PNG and BMP remain monochrome. Widget colors apply in the designer.
4. Tick **Передавать на DST-210**. The counter shows accepted frames. Untick to stop. Closing the preview keeps uploads running. Stopping RUN, enabling OUT or losing screen updates for about three seconds restores the RusXray scope. Keep the original FNIRSI image for rollback.

![Scope preview](images/pc-scope.png)
![FFT preview](images/pc-fft.png)

**Optional agent.** Also allow control in **ИИ · MCP**. The agent chooses the layout, title and metrics. Studio continuously renders them locally. No image file access is exposed to MCP.

> Check lcd_supported and lcd_enabled with status. Use display_layout with fft, primary=peak and secondary=rms. Set title to Clock check. Verify lcd_frames increases in status and report missing acknowledgements.

**Limits.** One-bit 160×96 raster enlarged 2×. Studio prepares up to five updates per second. Actual rate depends on USB and load. Only the newest available update is queued. Uploads pause during gaps, bulk capture or an active inspection measurement. Do not rely on this display for safety decisions. Software testing only.

<a id="designer"></a>

## LCD designer

On RusXray 3.0 beta 1 update both Windows programs. Copy the MCP configuration again if the server moved. Check that the client lists 26 tools. Preview is available in Demo without USB.

1. Select **ПК → экран → Конструктор экрана**, choose a template and click **Загрузить шаблон**. **Открыть** loads a JSON file such as the included inspection.json.
2. Select a widget in the list or on the canvas. Drag to move or pull its bottom right corner to resize. Use **Обновить блок** to commit field edits before selecting another widget. Leave at least 4 × 1 cells free before adding a widget.
3. **Сохранить** exports layout only. **Применить в Studio** activates the layout. Tick the upload box in the parent window to send. **Отменить публикацию** restores up to ten prior compositions in this session. **Вернуть текущий экран** replaces the draft with the active layout after an agent change.

![Demo editor](images/designer18.png)

**Prompt**

> Build a supply check screen. Use an empty-text probe linked to the board journal, then mean and vpp readings, a scope trace and the last result. Show display_preview. After approval pass the same widgets to display_build. Check lcd_frames and device_screen. Use display_undo if needed.

**Schema.** widgets accepts 1–10 blocks on a 16 × 12 grid. x and y start at zero at the top left. w and h are in 10 × 8 logical pixel cells. Overlap, out-of-bounds blocks and overflowing hints are rejected before publishing.

| kind | Purpose |
| --- | --- |
| text | Russian and Latin capitals, digits and basic symbols. Up to 26 characters per full-width line |
| probe | High-contrast hint. Empty text in a full-width block at least two cells high follows pending board steps |
| value | Scope metric vpp, mean, rms, ac, peak, min or max. Minimum 8 × 3 |
| bar | Inverted outside low/high limits in V or Hz. Minimum 8 × 4 |
| scope, fft, trend | Waveform, spectrum or metric history. Minimum 4 × 2 |
| result | Last inspection step number and result. Minimum 12 × 2 |

**Limits.** Check both points against the schematic and the full Studio prompt, particularly case-sensitive labels. Preview points are fictional. Editing cannot change modes or confirm probes. Older 2.0 and 2.1 firmware requires scope RUN. Plots auto-scale and numbers assume ×1. The updated font and layouts have been tested in software.

<a id="board"></a>

## Guided board diagnostics

**Try it offline.** With Studio disconnected, click **Проверка платы → Учебный пример**, then **Смоделировать замер** three times. The simulated board has about a 0.48 V connector drop and 0.18 Vpp ripple. No hardware or agent is needed for training.

![Two voltages compared and an upcoming ripple check](images/board-step.png)

**For a real board** use both 3.0 executables. The client launches the server. Check that 26 tools are listed. Connect USB in Studio and enable reading and control under **ИИ · MCP**. Your external MCP agent plans the inspection. No model or API key is bundled. Supply the schematic or verified test points, tolerances and symptoms.

> Inspect my board through RusXray. Start with status and board_start. Use the attached schematic and symptoms. Only use confirmed test points and limits. Ask me about missing information. Explain both probe locations and the reason for each measurement. Call board_step for one point at a time and wait for my confirmation in Studio. Call board_status, compare against earlier results and choose the next check. Use frame_id to inspect the scope graph. Finish with board_finish, linking each possible cause to measured step numbers and a verification.

1. Check the proposed point and ground against the schematic. Use only an isolated low-voltage bench with a verified common ground, OUT off and safe USB connection. Exclude mains, primary circuits and unknown potentials. For DC volts verify COM and V jacks, V position and DC setting. The scope expects ×1. Skip uncertain points. [DC voltage, Fluke](https://www.fluke.com/en/learn/blog/digital-multimeters/how-to-measure-dc-voltage-with-a-digital-multimeter) · [Ground references, Tektronix](https://www.tek.com/en/documents/technical-brief/floating-oscilloscope-measurements-and-operator-protection)
2. Click **Щупы установлены • измерить** locally. Studio switches apps, sets scope timebase, coupling and range and starts RUN. Save existing stopped captures first. The physical meter selector remains manual.
3. After mode confirmation Studio allows 250 ms for settling and takes five new readings or frames. It compares the median against the limits and separately flags a series crossing a boundary despite an in-range median. A reference step of the same metric can have a delta tolerance. Delta is current minus reference.
4. Retry or skip on OL, incorrect units, clipping or timeout. Increase R for clipping. Skipped points cannot support a hypothesis. If your client ends the turn, tell the agent to continue with board_status. Local finish offers automatic suggestions.
5. Click **Сохранить** and choose TXT or JSON. Up to 32 steps stay in memory until cleared or Studio closes. Removing control permission or disconnecting USB interrupts the inspection. Save the journal before **Новая проверка**. Exports omit raw traces.

![Training report](images/board-report.png)

**Agent parameters.** board_step supports dc_v (DMM), mean_v (DC mean), ripple_vpp (AC peak-to-peak), amplitude_vpp (DC peak-to-peak) and peak_hz (dominant FFT bin, DC coupling). Limits use volts or hertz. The peak may be a harmonic. Unreliable peaks require a repeat with a different range or timebase. Studio does not infer nominal values from photos.

## 26 tools

| Tool | Result |
| --- | --- |
| status | Source usb/demo/file, firmware, access, state, losses and sample age |
| read_scope | Frame ID, sample rate, min/max, Vpp, mean, RMS, AC RMS, clipping flag and FFT peak |
| graph | PNG waveform, FFT or meter trend with metadata |
| read_meter | Latest reading, unit and statistics for up to 10000 current series samples. No numeric value on OL |
| decode_frame | One frame with [17 profiles](GUIDE.md#bus19). Zero baud scans CAN and uses defaults otherwise |
| recent_messages | Up to 32 bus summaries, UART hex packets or events |
| scope_settings | Scope readback and range table |
| device_screen | Fresh 320×240 device LCD as PNG |
| fetch_stopped | Transfer an already stopped capture with block verification |
| set_mode | Switch among the modes listed by status |
| scope_action | Run, stop, single or autoset |
| configure_scope | Apply full setup and run, including timebase, range, coupling, trigger, persistence and cursors |
| input_analysis | Pickup advisory, harmonics and baseline match |
| measure_window | Inclusive sample range, time, extrema, RMS and clipping |
| spectrum_peaks | Up to 16 local FFT peaks in Hz and peak volts, Hann window, DC excluded |
| compare_frames | Statistical differences and setting changes for two independent captures |
| panel_data | Mode, page, age and telemetry |
| display_auto | Restore automatic pages |
| display_preview | Returns a PNG without publishing |
| display_build | Validate and publish a composition |
| display_undo | Restore prior composition |
| display_layout | Layout, two live metrics and title. Requires local screen opt-in and control permission |
| board_start | Open a session for a verified source, board, symptom and ground |
| board_step | Propose the next point with absolute limits and optional comparison |
| board_status | Phase, readings, deltas and frame IDs |
| board_finish | Return the report and up to five evidence-linked hypotheses |

**Access.** set_mode, scope_action, configure_scope and live USB inspection changes require control permission. board_status is read-only. No generator, arbitrary keys, firmware updates or file access through MCP. The local Windows named pipe uses the current account and opens no network port. Other programs under the same account can use this access. An AI client may forward data to its model. Treat device text as untrusted data.

**Disconnect.** Untick read access. Closing the panel keeps the session alive. Disconnecting the device, switching sources or quitting Studio resets permissions. A command already sent can still complete.

**Interpretation.** Values assume ×1. Check age_s and source, especially after STOP. Age is null for archives. Acknowledgement can precede acquisition and a single trigger may never fire. There are gaps between capture windows. Studio caches the last 64 frames and up to eight agent-requested frames. read_scope uses the latest received frame regardless of slider position. Use frame_id to revisit it. peak_hz is the largest FFT bin after mean removal with a Hann window. Hardware and real USB still need bench testing.

**Troubleshooting.** Check connection, permissions and active mode. Finish manual edits, LCD transfer or generation first. Disable LCD auto-refresh if busy. On timeout, check status and scope_settings before repeating. If tools are visible but Studio is unavailable, check the client runs under the same Windows account with local pipe access and enable MCP in just one window.
