# Единый шрифт FNIRSI · Unified FNIRSI font

[Русский](../README.ru.md) · [English](../README.md) · [Сборка / Build](BUILD.md)

Вариант **RU_PLUS_V3** меняет шрифт в штатном приложении FNIRSI V0.2.0. Чтобы его увидеть, включите DST-210 без RUN. Для перевода выберите **Русский +** в настройках языка. Другие языки используют те же растровые таблицы, поэтому начертание общих букв и цифр меняется и в них. В стандартном BIN сохранены исходные таблицы.

**RU_PLUS_V3** changes the fonts of the FNIRSI V0.2.0 application. Power on the DST-210 without holding RUN. Select **Русский +** under language settings for the translated labels. Languages that share these tables also use the new letter and number shapes. The standard BIN preserves the factory fonts.

![Сравнение шрифтов из файлов прошивки / Comparison of font data from the firmware files](images/font3.png)

Для сравнения одни и те же строки набраны по данным двух BIN. Высота указана для всей ячейки. Масштаб для каждой строки подобран отдельно. На самом дисплее ещё нужно проверить интервалы, обрезку строк и читаемость предупреждений.

Both columns show the same strings reconstructed from the two bitmap sets. Labels indicate cell height. Each row has its own zoom level. Spacing, clipping and warning legibility still need checking on the physical LCD.

## Изменения

- Высота и базовая линия согласованы для строчной кириллицы и латиницы, включая похожие буквы, которыми FNIRSI набирает русский текст.
- У нуля появился внутренний маркер, чтобы различать **0** и **O**. Знак минуса и десятичная точка в крупных показаниях сохранили исходные размеры и положение.
- Перерисованы доступные символы в 11 таблицах. Состав каждой таблицы остался штатным. Доступность кириллицы зависит от размера. Например, в 10-пиксельном наборе есть только ASCII. Иероглифы, значки и надписи внутри картинок остались прежними.
- Сохранены адреса, размеры ячеек и ключи символов. Сборщик принимает для этого варианта только проверенный по SHA-256 исходный BIN. Запас памяти между приложениями расходуют только 97 переводимых позиций с повторным использованием одинаковых строк.

## What changed

- Latin and Cyrillic lowercase letters use matching heights and baselines, including the Latin lookalikes used in FNIRSI strings.
- Zero has an internal mark to distinguish it from the letter **O**. Large minus signs and decimal points retain their original bounds and position.
- Existing characters are drawn in 11 tables. Each size retains its original repertoire. The 10 px table is ASCII only. CJK fonts, icons and text baked into images are unchanged.
- Table addresses, cell sizes and character keys are preserved. The builder checks the original BIN against a fixed SHA-256 digest. The new font occupies no additional flash. Only the localized strings for the 97 resource entries use the available gap, with duplicate labels stored once.

| Набор / Set | Высота ячейки / Cell height | Ячейки / Cells |
|---|---|---:|
| ASCII | 10, 12, 16, 20, 24 px | 475 |
| UTF-8 · 109 кириллических записей / 109 Cyrillic entries | 12, 16, 20, 24 px | 161 |
| Крупные показания / Large readings | 60, 90 px | 46 |

## Проверка / Verification

После сборки PlatformIO выполните из корня репозитория следующие команды. Для последней команды нужен Pillow и установленный Segoe UI или DejaVu Sans. Шрифт ОС используется только для подписей сравнения.

Run from the repository root after the PlatformIO build. The optional last command requires Pillow and either Segoe UI or DejaVu Sans for the comparison captions only.

```powershell
$stock = "$HOME/Downloads/DST-210_Firmware_V0.2.0.zip"
python tools/210/test_stock_ru.py $stock .pio/build/flash_210/firmware.bin
python tools/210/make_update.py $stock --stock-ru
python tools/210/font_preview.py $stock docs/images/font3.png
```
