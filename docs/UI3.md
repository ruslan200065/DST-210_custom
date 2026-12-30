# RusXray 3 · Меню прибора / Standalone menu

[На главную](../README.ru.md) · [English](#english) · [Руководство](GUIDE.ru.md)

## Русский

| Меню «Аврора» | Карточка режима |
| :---: | :---: |
| ![Меню измерений](images/ui3-menu.png) | ![Справка осциллографа](images/ui3-guide.png) |

Стрелки перемещают выделение. При перемещении внутри страницы обновляются две плитки и короткое описание. **MODE** листает пять страниц. **OK** открывает выбранный режим. Короткие нажатия MODE и OK в меню срабатывают при отпускании.

- **AUTO** открывает подсказку для каждой из 30 плиток. Стрелками можно просмотреть соседние карточки. Нажмите AUTO ещё раз для возврата к плиткам или OK для запуска.
- **Удерживайте OK 0,7 с** на плитке, чтобы добавить закладку или снять её. Доступно шесть мест. Седьмая закладка не вытесняет предыдущие.
- **Удерживайте MODE 0,7 с** для входа в избранное. Короткое нажатие MODE возвращает к полному меню. Избранное хранится в ОЗУ до отключения питания. Переключение закладок не записывает флеш-память.
- Если в меню продолжает работать генератор, вверху видны частота OUT и напоминание об остановке по RUN.

| Избранное | Настройки цвета |
| :---: | :---: |
| ![Шесть закладок](images/ui3-favorites.png) | ![Палитра и тестовая трасса](images/ui3-settings.png) |

**12 → Настройки → Тема**. Стрелки влево и вправо сразу показывают новую палитру. Для сохранения нажмите OK на строке темы. Три новые темы занимают места 13–15 из 15. «Аврора» выбирается при отсутствии сохранённой темы. Прежние номера и формат записи настроек сохранены. Темы относятся к локальному интерфейсу RusXray. Цвета панелей с ПК задаёт Studio.

| День | Ирис |
| :---: | :---: |
| ![Дневная тема](images/ui3-daylight.png) | ![Тёмная тема](images/ui3-iris.png) |

### Расчёты

| 08 · Закон Ома | 09 · Делитель | 10 · Светодиод |
| :---: | :---: | :---: |
| ![Мощность](images/ui3-ohm.png) | ![Делитель](images/ui3-divider.png) | ![Подбор E24](images/ui3-led.png) |

- **08** показывает мощность во всех трёх режимах расчёта. При 5 В и 1 кОм получаем 5 мА и 25 мВт.
- **09** показывает напряжение без нагрузки, ток делителя и выходное сопротивление R1 ∥ R2 при идеальном источнике. При 5 В, R1 = 1 кОм и R2 = 2 кОм это 3,333 В, 1,667 мА и 666,667 Ом.
- **10** показывает минимальное расчётное сопротивление с округлением вверх до целых Ом. Отдельно выбирается наименьший номинал E24 от 1 Ом, при котором 95% номинала покрывают расчётный минимум без округления. «I НОМ» соответствует самому номиналу. При 5 В, прямом падении Vf = 2 В и заданном токе 10 мА это 300 Ом, 330 Ом и 9,091 мА. Модель считает питание и Vf постоянными. Разброс Vf, нагрев и допустимая мощность компонентов требуют отдельной проверки.

Все иллюстрации выше получены программно из кода меню и шрифтов сборки при разрешении 320 × 240. Скругление и толщина линий на реальном дисплее могут отличаться. На приборе эту версию пока не проверяли.

## English

Use the arrows to select a tile. **MODE** cycles the five pages. **OK** opens the selected mode. Both short actions fire on release. **AUTO** toggles a context card for each of the 30 tools. Browse cards with the arrows and open a tool directly with OK. When the generator stays active in the menu, RUN stops its output.

Hold **OK** for 0.7 seconds to pin or unpin a tile. Hold **MODE** for 0.7 seconds to open favorites. Tap MODE to return. Up to six bookmarks stay in RAM until power-off. A full list never silently replaces a bookmark.

Under **12 → Настройки → Тема**, preview colors with the left and right arrows. Press OK on the theme row to save. Aurora, Daylight and Iris occupy choices 13–15. Aurora is the default when no theme is saved. The original theme indices and settings format remain unchanged. Studio controls the colors of PC-rendered panels separately.

- **08** adds power to all three Ohm’s law calculations.
- **09** adds divider current and output resistance R1 ∥ R2 for an ideal source and no load.
- **10** adds the lowest E24 value from 1 Ω whose −5% endpoint still meets the unrounded minimum resistance. Nominal current uses the selected nominal value. For a 5 V supply, Vf of 2 V and a 10 mA target, the theoretical minimum is 300 Ω. The selected 330 Ω gives 9.091 mA nominally. The model assumes a fixed supply and fixed Vf. Check Vf variation, thermal behavior and component ratings separately.

### Recreate the previews

Run from the repository root with Python 3 and a C++17 g++ compiler. The optional render step also uses Pillow and the Adafruit font from a local PlatformIO flash_210 build.

```powershell
python tools/ui3/test_menu.py
python tools/ui3/test_menu.py --render
```

The test exercises the actual menu, button timing, settings, calculator code and bounds with simulated inputs. The 320 × 240 images are software renderings. Line rasterization may differ on the LCD. No hardware verification is implied.
