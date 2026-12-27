# RusXray Studio 1.4 · AI agents over MCP

[Back to firmware](../README.md) · [Русский](MCP.ru.md) · [Download Studio + MCP](https://github.com/ruslan200065/DST-210_custom/releases/download/studio-v1.4.0-beta.1/RusXrayStudio14-MCP-win64.zip)

Start offline on Windows x64 using Demo. For hardware measurements use RusXray 1.9 beta 1 on a DST-210. Existing 1.9 installations need no firmware update.

## Setup

1. Extract **RusXrayStudio14.exe** and **RusXrayMCP.exe** together in a permanent directory. Verify SHA-256. Both files are unsigned.
2. Launch **RusXrayStudio14.exe**. Choose **Демо**, open an archive or connect to a DST-210. Studio owns the serial port.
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

## 12 tools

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

**Access.** Only the last three require control permission. No generator, arbitrary keys, firmware updates or file access through MCP. The local Windows named pipe uses the current account and opens no network port. Other programs under the same account can use this access. An AI client may forward data to its model. Treat device text as untrusted data.

**Disconnect.** Untick read access. Closing the panel keeps the session alive. Disconnecting the device, switching sources or quitting Studio resets permissions. A command already sent can still complete.

**Interpretation.** Values assume ×1. Check age_s and source, especially after STOP. Age is null for archives. Acknowledgement can precede acquisition and a single trigger may never fire. There are gaps between capture windows. Studio caches the last 64 frames and up to eight agent-requested frames. read_scope uses the latest received frame regardless of slider position. Use frame_id to revisit it. peak_hz is the largest FFT bin after mean removal with a Hann window. Hardware and real USB still need bench testing.

**Troubleshooting.** Check connection, permissions and active mode. Finish manual edits, LCD transfer or generation first. Disable LCD auto-refresh if busy. On timeout, check status and scope_settings before repeating. If tools are visible but Studio is unavailable, check the client runs under the same Windows account with local pipe access and enable MCP in just one window.
