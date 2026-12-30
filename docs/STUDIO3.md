# RusXray Studio 3 · Работа с сигналом / Signal inspection

[Прошивка](../README.ru.md) · [Firmware](../README.md) · [MCP](MCP.md)

## Измерение участка

Нажмите **Демо**, чтобы попробовать без USB. Вкладки меняют режим анализа в Studio. Чтобы переключить сам DST-210, выберите режим рядом с названием прибора и нажмите **Открыть на приборе**.

1. В осциллографе или FFT щёлкните по графику дважды в разных точках. Первый щелчок включает **Стоп-кадр** в Studio. Прибор продолжает работать.
2. Перетащите A или B. Клавиши ← и → перемещают активный курсор на один исходный отсчёт. Колесо меняет масштаб, Shift с левой кнопкой мыши сдвигает видимую область.
3. **Масштаб A–B** увеличивает участок. **CSV A–B** сохраняет его вместе с обеими границами. **Экспорт** по-прежнему сохраняет весь график. Правая кнопка сбрасывает курсоры и масштаб. Для возврата к потоку снимите **Стоп-кадр**.

Карточки сверху относятся ко всему кадру. Под графиком показаны значения между A и B. Разность по вертикали равна B минус A. Обратная величина 1/Δt совпадает с частотой только при выделении одного периода. Участок осциллограммы измеряется по исходным отсчётам, включая слабые импульсы. Эталон и обработанная копия отображаются отдельно.

![Сравнение с эталоном и статистика A–B](images/studio3-cursors.png)

## Спектр и спектрограмма

- В FFT выберите амплитуду в вольтах либо дБ относительно 1 В. До трёх меток показывают локальные максимумы в видимых отсчётах FFT. При установке курсоров метки скрываются. Карточка пика уточняет частоту интерполяцией. В CSV амплитуда всегда в вольтах.
- На спектрограмме выберите одну из трёх палитр и шкалу. Режим **Слабый сигнал** показывает диапазон от −120 до −40 дБ. Наведите мышь, чтобы прочитать номер кадра, полосу частот и её максимум. В истории до 240 кадров и до 512 полос на кадр.
- Настройки цвета не меняют данные. В CSV первая колонка задаёт нижнюю частоту полосы, следующие колонки содержат пиковые уровни в дБ по кадрам. Нижняя численная граница при вычислении логарифма равна −180 дБ. Отображаемая шкала не характеризует чувствительность АЦП.

![Метки FFT](images/studio3-fft.png)

![Спектрограмма и шкала амплитуды](images/studio3-heat.png)

Снимки сделаны в Studio на синтетических данных. Для спектрограммы использован тест с меняющимися частотами.

## English

Choose **Демо** to explore the workspace offline. Tabs switch local analysis views. To change the actual meter mode, select a target next to DST-210 and press **Открыть на приборе**.

1. Click twice on the scope or FFT to place A and B. The first click freezes the displayed frame in Studio. The instrument keeps running. Drag a marker or use the arrow keys to move it one sample at a time.
2. Scroll to zoom, Shift-drag to pan and right-click to reset the plot. **Масштаб A–B** zooms into the selected range. **CSV A–B** exports both endpoints and all samples between them. **Экспорт** saves the full dataset. Uncheck **Стоп-кадр** to resume following the stream.
3. The four cards summarize the full frame. The lower strip measures the selected range. ΔY is B minus A. The reciprocal of the interval equals signal frequency only when the interval spans one period. The scope uses raw calibrated samples even with an overlay active.

FFT can show linear peak volts or dB relative to 1 V. Up to three markers identify local maxima in visible FFT bins when cursors are absent. The peak card uses interpolation. FFT CSV always contains peak volts.

The spectrogram retains up to 240 frames and 512 peak bands per frame. Hover to inspect a band. Try the three palettes or choose **Слабый сигнал** for a −120 to −40 dB colour range. The CSV stores the first frequency of each band and its peak dB levels by frame, independently of colour settings. The logarithm has a numerical floor of −180 dB. Display ranges do not establish ADC sensitivity.

Screenshots use synthetic input, including a changing-frequency test for the spectrogram. Run **python test_workspace3.py** from the studio directory to exercise the workspace offscreen.
