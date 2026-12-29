# RusXray 2.2 beta 2 · Studio 2.0.1 · MCP

## DST-210 с 1 МБ памяти

Выберите один BIN. Оба содержат FNIRSI V0.2.0 и RusXray. Обычное включение запускает FNIRSI, включение с зажатой RUN запускает RusXray. Сохраните исходный ZIP FNIRSI для возврата. Сборка экспериментальная, на приборе не проверена.

* **RU_PLUS_R2.bin** — в штатных настройках языка выберите первый пункт «Русский +». Заменены 97 указателей на подписи и сообщения, в том числе для мультиметра, осциллографа и генератора. В R2 выровнены 109 кириллических знаков в четырёх размерах. Выбранный язык принудительно не меняется. Рисунки с текстом не изменялись. Проверьте кириллицу, переносы, единицы и предупреждения на самом дисплее. Если они нечитаемы, вернитесь к штатному языку или обычному BIN.
* **Обычный BIN** — исходные языки FNIRSI. Для возврата к заводской прошивке без RusXray нужен оригинальный BIN из ZIP производителя.

Для обновления отключите щупы и выход генератора. Войдите в загрузчик через MODE при включении. Скопируйте один выбранный BIN в Upgrade file. Не прерывайте запись. Файл .pio/build/flash_210/firmware.bin отдельно на прибор не копируют.

Распакуйте Studio и запустите RusXrayStudio201.exe. Для MCP обновите путь к RusXrayMCP.exe в конфигурации клиента через «ИИ · MCP». Права чтения и управления включаются отдельно. Сначала можно проверить графики в режиме «Демо».

## Changes and checks

* Applications.def defines the 34 stable USB and storage IDs, including reserved slots. PanelRuntime owns display and key state. Native fixtures compile the production command, control and packet code.
* Studio separates serial transport, calibration and capture, chart painting and demonstration data. The last three sets of calibrated samples and spectra are cached read-only by payload, count, sampling rate, scale and zero. The display, MCP and analysis share the FFT. No amplitude threshold was added.
* Studio tries to turn off a remotely activated output on exit from the serial loop while the port remains open. A lost connection can prevent delivery. Verify output state on the instrument.
* MCP and Studio use common mode and protocol lists. The firmware mode test checks the allowed subset. The MCP tests use a simulated device.
* Both combined images require a 1 MB DST-210. Normal boot selects FNIRSI. Hold RUN at startup for RusXray. The optional RU_PLUS_R2 build replaces the first language slot with Russian text. R2 aligns 109 shared Cyrillic glyphs across four font sizes. Embedded artwork is unchanged. Hardware, font rendering and label widths are unverified. Keep the original FNIRSI update for recovery.

## Rebuild

Run from the repository root with PlatformIO, Python 3.11 and the original vendor archive. The Russian patch accepts only APP_DST-210_V0.2.0_261104.bin with SHA-256 0d8caf0456bfae53072599266cf0cf968173ca355411f9f44772d5bddb5a48da.

```powershell
pio run -e flash_210
$stock = "$HOME/Downloads/DST-210_Firmware_V0.2.0.zip"
python tools/210/test_stock_ru.py $stock .pio/build/flash_210/firmware.bin
python tools/210/make_update.py $stock
python tools/210/make_update.py $stock --stock-ru
Set-Location studio
./build.ps1
```

The stock test reconstructs the original bytes, checks 109 glyphs and all 97 pointers, rejects modified inputs and verifies boot addresses, padding, size and CRC32 for both images. Studio tests require MinGW g++ and local Windows named pipes. The source archive excludes the vendor image.
