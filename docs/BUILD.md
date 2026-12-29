# Build · Сборка

[English](../README.md) · [Русский](../README.ru.md) · [USB](USB.md)

## Firmware · Прошивка

Use PlatformIO Core and Python 3.11. The `flash_210` environment pins ststm32 19.4.0, STM32duino 2.12.0 and Adafruit GFX 1.12.6. Supply the official DST-210 V0.2.0 ZIP separately. Run from the repository root.

Для прошивки нужны PlatformIO Core и Python 3.11. Проект фиксирует версии платформы и библиотек. Положите штатный архив DST-210 V0.2.0 в корень проекта и выполните команды из этого каталога.

```powershell
pio run -e flash_210
python tools/210/test_stock_ru.py DST-210_Firmware_V0.2.0.zip .pio/build/flash_210/firmware.bin
python tools/210/make_update.py DST-210_Firmware_V0.2.0.zip --out update
python tools/210/make_update.py DST-210_Firmware_V0.2.0.zip --out update --stock-ru
```

**Only the combined image in `update/` is an update.** The standard image uses the factory filename. The optional translation adds _RU_PLUS_R2 to the name. Keep the original in a separate folder. The application starts at 0x08007000 and the added code at 0x08075000. Do not copy the intermediate PlatformIO firmware.bin to the device.

**Используйте только объединённый файл из `update/`.** Стандартный BIN сохраняет заводское имя файла. Вариант с переводом получает суффикс _RU_PLUS_R2. Храните оригинал отдельно. Не копируйте на прибор промежуточный firmware.bin из PlatformIO.

## Studio · Windows x64

Python 3.11 x64, MinGW g++ with C++17 in PATH and PowerShell. Use a clean virtual environment. The build script installs the packages listed in requirements.txt, runs the tests and calls PyInstaller.

Понадобятся Python 3.11 x64, MinGW g++ с C++17 в PATH и PowerShell. Скрипт устанавливает зависимости, выполняет тесты и собирает приложение PyInstaller.

```powershell
cd studio
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
.\build.ps1
```

The build compiles decode19.cpp into rx19.dll and bundles it into the EXE. Для запуска из исходников сначала соберите rx19.dll командой g++ из build.ps1.

Run from source with `python studio.py`. Запуск из исходников — `python studio.py`. Готовые файлы / Outputs — `studio/dist/RusXrayStudio201.exe` + `studio/dist/RusXrayMCP.exe`.

| Test | Coverage · Проверка |
| --- | --- |
| `test_studio.py` | Serial fragmentation, recording, alarms · Фрагментация, запись, пороги |
| `test11.py` | C++ packets, CRC, analysis, sweep · Пакеты прошивки, CRC, декодеры, АЧХ |
| `test12.py` | Mock LCD, keys, settings and screenshots · Экран, кнопки, параметры и снимки интерфейса |
| `test19.py` | 17 decoder profiles, CAN rates, CRC, partial frames, OBD-II · 17 профилей, скорости CAN, CRC, обрезанные кадры, OBD-II |
| `test_ctl.py` | Actual C++ control handler with peripheral stubs · Обработчик команд C++ с имитацией периферии |
| test_designer.py | Fonts, widgets, layouts, probe bindings, undo · Шрифт, блоки, подсказки и отмена |
| test_panel22.py | Smart input, modes, raw fidelity · Слабые сигналы и панели |
| test_keys22.py | Physical confirmation and fallback · OK и возврат управления |
| test_color21.py | RGB565, delta, lost frames · Цвета, частичные обновления и потери |
| test_scale171.py | Scale and CSV · Масштаб и экспорт |
| test_lcd.py | PC pixels through C++ LCD handler, corruption and timeout · Передача изображения, CRC, тайм-аут |
| test_board.py | Journal, tolerances, demo, retry and report · Журнал, допуски, демо, повтор и отчёт |
| test_mcp.py | MCP stdio round-trip, synthetic signals, images and USB stubs · Разрешения MCP, графики и имитация USB |

The MCP test needs permission to create a per-user Windows named pipe. It uses a temporary session directory and never opens a physical COM port. Тест MCP создаёт локальный именованный канал во временной сессии, без подключения к COM-порту.

These tests do not exercise physical USB, the ADC, DAC or analogue front end. Физический USB, АЦП, ЦАП и аналоговый вход требуют испытаний на приборе.
