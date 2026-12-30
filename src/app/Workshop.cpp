#include <Arduino.h>
#include "Keys.h"
#include "Lcd.h"
#include "Theme.h"
#include "Meter.h"
#include "Dmm.h"
#include "Bench.h"
namespace Workshop {
static int id, row, mode, step;
static long values[3];
static int bands[4] = {1, 0, 2, 1};
static const long steps[] = {1, 10, 100, 1000, 10000, 100000};
static const char* titles[] = {"\320\305\307\310\321\322\316\320",
                               "\307\300\312\316\315 \316\314\300",
                               "\304\305\313\310\322\305\313\334",
                               "\321\302\305\322\316\304\310\316\304",
                               "\312\316\315\322\320\316\313\334 DC",
                               "RC-\324\310\313\334\322\320",
                               "LC-\312\316\315\322\323\320",
                               "\317\300\320\300\313\313\305\313\334",
                               "\330\310\314",
                               "\312\316\304 C",
                               "\321\305\312\323\315\304\316\314\305\320"};
static const int targets[] = {1200, 1800, 2500, 3300, 5000, 9000, 12000, 15000, 24000};
static const int limits[] = {1, 2, 5, 10};
static int target = 4, tol = 2;
static Bench::Rail rail;
static uint32_t seq, stamp;
static bool valid, over;
static long mv;
static void txt(Lcd& t, int x, int y, int k, uint16_t c, const char* s) {
    t.setTextSize(k);
    t.setTextColor(c);
    t.setCursor(x, y);
    t.print(s);
}
static void heading(Lcd& t) {
    t.fillScreen(TH.bg);
    t.setTextWrap(false);
    t.fillRect(0, 0, 320, 31, TH.bar);
    txt(t, 9, 8, 2, TH.barText, titles[id - 10]);
    txt(t, 228, 12, 1, TH.barHi, "RusXray");
    t.drawFastHLine(8, 211, 304, TH.line);
}
static void resistor(Lcd& t) {
    static const uint16_t colors[] = {0,      0x8200, 0xF800, 0xFC40, 0xFFE0, 0x04A0,
                                      0x025F, 0xA01F, 0x8410, 0xFFFF, 0xDEA0, 0xC618};
    static const char* names[] = {"\327\305\320\315\333\311",     "\312\316\320\310\327\315\305\302\333\311",
                                  "\312\320\300\321\315\333\311", "\316\320\300\315\306\305\302\333\311",
                                  "\306\305\313\322\333\311",     "\307\305\313\305\315\333\311",
                                  "\321\310\315\310\311",         "\324\310\316\313\305\322\316\302\333\311",
                                  "\321\305\320\333\311",         "\301\305\313\333\311",
                                  "\307\316\313\316\322\316\311", "\321\305\320\305\301\320\337\315\333\311"};
    static const int tolerance[] = {1, 2, 10, 11};
    t.fillRect(0, 33, 320, 176, TH.bg);
    t.fillRect(14, 79, 292, 5, 0xAD55);
    t.fillRoundRect(49, 56, 222, 51, 13, 0xEE12);
    for (int i = 0; i < 4; i++) {
        int x = 76 + i * 42 + (i == 3 ? 24 : 0);
        int c = i == 3 ? tolerance[bands[i]] : bands[i];
        t.fillRect(x, 56, 15, 51, colors[c]);
        if (i == row)
            t.fillTriangle(x, 43, x + 14, 43, x + 7, 52, TH.trace);
    }
    char buf[48];
    int color = row == 3 ? tolerance[bands[3]] : bands[row];
    snprintf(buf, sizeof(buf), "%d / 4    %s", row + 1, names[color]);
    txt(t, 55, 119, 1, TH.text2, buf);
    long long n = (bands[0] * 10 + bands[1]) * 100LL;
    int e = bands[2] == 10 ? -1 : bands[2] == 11 ? -2 : bands[2];
    while (e > 0) {
        n *= 10;
        e--;
    }
    while (e < 0) {
        n /= 10;
        e++;
    }
    const char* units[] = {"Ohm", "kOhm", "MOhm", "GOhm"};
    int u = 0;
    while (n >= 100000 && u < 3) {
        n /= 1000;
        u++;
    }
    int pct[] = {1, 2, 5, 10};
    snprintf(buf, sizeof(buf), "%ld.%02ld %s", (long)(n / 100), (long)(n % 100), units[u]);
    txt(t, 16, 148, 3, TH.trace, buf);
    snprintf(buf, sizeof(buf), "\304\316\317\323\321\312  +/-%d%%", pct[bands[3]]);
    txt(t, 16, 187, 1, TH.text2, buf);
}
static uint32_t elapsed, started, painted, previous, lap[3], laps;
static bool ticking;
static void duration(char* b, unsigned long ms) {
    snprintf(b, 28, "%02lu:%02lu:%02lu.%02lu", ms / 3600000, ms / 60000 % 60, ms / 1000 % 60, ms / 10 % 100);
}
static void stopwatch(Lcd& t, bool start, bool mark, bool reset, bool force) {
    uint32_t now = millis();
    if (start) {
        if (ticking)
            elapsed += now - started;
        else
            started = now;
        ticking = !ticking;
    }
    if (reset && !ticking)
        elapsed = previous = laps = 0;
    uint32_t total = elapsed + (ticking ? now - started : 0);
    if (mark && ticking) {
        lap[laps % 3] = total - previous;
        previous = total;
        ++laps;
    }
    if (!force && !start && !mark && !reset && (!ticking || now - painted < 50))
        return;
    painted = now;
    char b[28];
    t.fillRect(0, 39, 320, 66, TH.bg);
    txt(t, 15, 44, 1, ticking ? TH.ok : TH.mark,
        ticking ? "\316\322\321\327\305\322   /   OK \312\320\323\303"
                : "\317\300\323\307\300   /   \321\301\320\316\321 \302 \317\300\323\307\305");
    duration(b, total);
    txt(t, 15, 67, 4, TH.text, b);
    if (force || mark || reset) {
        t.fillRect(0, 109, 320, 105, TH.bg);
        for (unsigned i = 0; i < 3 && i < laps; i++) {
            int y = 110 + 33 * i;
            t.fillRoundRect(9, y, 302, 29, 5, TH.bar);
            snprintf(b, sizeof(b), "#%lu", (unsigned long)(laps - i));
            txt(t, 16, y + 10, 1, TH.barHi, b);
            duration(b, lap[(laps - i - 1) % 3]);
            txt(t, 147, y + 7, 2, TH.barText, b);
        }
    }
}
static void quantity(char* b, double v, const char* unit) {
    static const char* p[] = {"p", "n", "u", "m", "", "k", "M", "G", "T"};
    int i = 4;
    while (v > 0 && v < 1 && i > 0) {
        v *= 1000;
        i--;
    }
    while (v >= 1000 && i < 8) {
        v /= 1000;
        i++;
    }
    unsigned long x = (unsigned long)(v * 1000 + 0.5);
    snprintf(b, 32, "%lu.%03lu %s%s", x / 1000, x % 1000, p[i], unit);
}
static void engineering(Lcd& t) {
    static const char* fields[][2] = {{"R  Ohm", "C  nF"},
                                      {"L  uH", "C  pF"},
                                      {"R1 Ohm", "R2 Ohm"},
                                      {"\327\300\321\322\316\322\300 Hz", "\304\316\313\337 %"},
                                      {"\326\310\324\320\333", "\314\315\316\306\310\322\305\313\334"}};
    static const char* result[] = {
        "\327\300\321\322\316\322\300 \321\320\305\307\300", "\320\305\307\316\315\300\315\321",
        "\335\312\302\310\302\300\313\305\315\322", "\302\320\305\314\337 \310\314\317\323\313\334\321\300",
        "\305\314\312\316\321\322\334"};
    char b[48];
    t.fillRect(0, 33, 320, 185, TH.bg);
    snprintf(b, sizeof(b), "\330\300\303 %ld", steps[step]);
    txt(t, 12, 39, 1, TH.muted, b);
    for (int i = 0; i < 2; i++) {
        int y = 56 + i * 35;
        t.fillRoundRect(9, y, 302, 31, 5, row == i ? TH.sel : TH.bar);
        uint16_t c = row == i ? TH.selText : TH.barText;
        txt(t, 16, y + 8, 2, c, fields[id - 15][i]);
        snprintf(b, sizeof(b), "%ld", values[i]);
        txt(t, 300 - 12 * strlen(b), y + 8, 2, c, b);
    }
    double a = values[0], z = values[1];
    double value = Bench::compute(id, a, z);
    const char* units[] = {"Hz", "Hz", "Ohm", "s", "F"};
    txt(t, 12, 135, 1, TH.text2, result[id - 15]);
    quantity(b, value, units[id - 15]);
    txt(t, 12, 153, 3, TH.trace, b);
    if (id == 19)
        snprintf(b, sizeof(b), "\312\316\304  %02ld%ld", values[0], values[1]);
    else if (id == 17)
        quantity(b, a + z, "Ohm");
    else
        quantity(b, id == 15 ? a * z * 1e-9 : 1.0 / (id == 16 ? value : a), "s");
    txt(t, 12, 197, 1, TH.muted,
        id == 15   ? "\317\316\321\322\316\337\315\315\300\337"
        : id == 17 ? "\317\316\321\313\305\304\316\302\300\322\305\313\334\315\316"
        : id == 19 ? "\314\300\320\312\310\320\316\302\312\300"
                   : "\317\305\320\310\316\304");
    txt(t, 150, 197, 1, TH.text2, b);
}

static void defaults() {
    row = 0;
    step = 2;
    values[0] = id == 11 && mode == 1 ? 10 : 5000;
    values[1] = id == 13 ? 2000 : id == 11 && mode == 2 ? 10 : 1000;
    values[2] = id == 13 ? 10 : 2000;
    if (id == 13)
        step = 0;
    if (id >= 15 && id <= 19) {
        static const long init[5][2] = {{1000, 100}, {10, 100}, {1000, 1000}, {1000, 50}, {10, 4}};
        values[0] = init[id - 15][0];
        values[1] = init[id - 15][1];
        step = id >= 18 ? 0 : 1;
    }
}
// A second line of derived quantities below the primary result. No sampling.
static void secondary(Lcd& t) {
    char a[32], b[32];
    const long x = values[0], y = values[1], z = values[2];
    if (id == 11) {
        quantity(a, Bench::powerW(mode, x, y), "W");
        txt(t, 15, 206, 1, TH.barHi, "\314\316\331\315\316\321\322\334");
        txt(t, 81, 206, 1, TH.barText, a);
    } else if (id == 12) {
        quantity(a, (x * 0.001) / (y + z), "A");
        quantity(b, Bench::compute(17, y, z), "Ohm");
        txt(t, 15, 206, 1, TH.barHi, "\322\316\312");
        txt(t, 43, 206, 1, TH.barText, a);
        txt(t, 154, 206, 1, TH.barHi, "R \302\333\325");
        txt(t, 202, 206, 1, TH.barText, b);
    } else {
        const uint32_t limit = Bench::ledE24(x - y, z);
        if (!limit)
            return;
        const double r = 0.1 * limit;
        quantity(a, r, "Ohm");
        quantity(b, (x - y) * 0.001 / r, "A");
        txt(t, 15, 206, 1, TH.barHi, "E24 -5%");
        txt(t, 68, 206, 1, TH.barText, a);
        txt(t, 174, 206, 1, TH.barHi, "I \315\316\314");
        txt(t, 219, 206, 1, TH.barText, b);
    }
}
static void calc(Lcd& t) {
    static const char* fields[][3] = {{"U  mV", "R  Ohm", ""},
                                      {"I  mA", "R  Ohm", ""},
                                      {"U  mV", "I  mA", ""},
                                      {"\302\325\316\304 mV", "R1 Ohm", "R2 Ohm"},
                                      {"\302\325\316\304 mV", "VF mV", "\322\316\312 mA"}};
    int type = id == 11 ? mode : id - 9;
    char buf[48];
    t.fillRect(0, 32, 320, 192, TH.bg);
    snprintf(buf, sizeof(buf), "\330\300\303 %ld", steps[step]);
    txt(t, 10, 40, 1, TH.muted, buf);
    txt(t, 125, 40, 1, TH.trace,
        id == 11   ? "I=U/R   U=IR   R=U/I"
        : id == 12 ? "R2 \312 \307\305\314\313\305 / \301\305\307 \315\300\303\320\323\307\312\310"
                   : "LED: VF \317\316\321\322. / \301\305\307 \315\300\303\320\305\302\300");
    for (int i = 0; i < (id == 11 ? 2 : 3); i++) {
        int y = 55 + i * 31;
        bool on = row == i;
        t.fillRoundRect(8, y, 304, 28, 4, on ? TH.sel : TH.bar);
        uint16_t fg = on ? TH.selText : TH.barText;
        txt(t, 16, y + 7, 2, fg, fields[type][i]);
        snprintf(buf, sizeof(buf), "%ld", values[i]);
        txt(t, 300 - 12 * strlen(buf), y + 7, 2, fg, buf);
    }
    if (id == 11) {
        t.fillRoundRect(8, 117, 304, 28, 4, row == 2 ? TH.sel : TH.bar);
        txt(t, 16, 124, 2, row == 2 ? TH.selText : TH.barText,
            mode == 0   ? "\320\300\321\327\305\322   I = U/R"
            : mode == 1 ? "\320\300\321\327\305\322   U = I*R"
                        : "\320\300\321\327\305\322   R = U/I");
    }
    long long v = Bench::result(id, mode, values[0], values[1], values[2]);
    const char* unit = id == 12 ? "mV" : id == 13 ? "Ohm" : mode == 0 ? "mA" : mode == 1 ? "mV" : "Ohm";
    if (v < 0)
        txt(t, 10, 169, 2, TH.err, "\302\325\316\304 \304\316\313\306\305\315 \301\333\322\334 > LED");
    else {
        if (id == 11 && mode != 1) {
            long long scaled = ((long long)values[0] * 1000 + values[1] / 2) / values[1];
            snprintf(buf, sizeof(buf), "%ld.%03ld %s", (long)(scaled / 1000), (long)(scaled % 1000), unit);
        } else if (v > 999999999)
            snprintf(buf, sizeof(buf), "\302\315\305 \330\312\300\313\333");
        else
            snprintf(buf, sizeof(buf), "%ld %s", (long)v, unit);
        t.fillRoundRect(8, 150, 304, 70, 5, TH.bar);
        txt(t, 15, 156, 1, TH.barText,
            id == 13
                ? "\314\310\315\310\314\300\313\334\315\316\305 \321\316\317\320\316\322\310\302\313\305\315\310\305"
            : id == 12  ? "\302\333\325\316\304"
            : mode == 0 ? "\322\316\312"
            : mode == 1 ? "\315\300\317\320\337\306\305\315\310\305"
                        : "\321\316\317\320\316\322\310\302\313\305\315\310\305");
        txt(t, 15, 173, strlen(buf) > 16 ? 2 : 3, Theme::accent(0), buf);
        secondary(t);
    }
}
static void monitor(Lcd& t) {
    char b[52];
    t.fillRect(0, 33, 320, 176, TH.bg);
    snprintf(b, sizeof(b), "%d mV   +/-%d%%", targets[target], limits[tol]);
    txt(t, 10, 44, 2, TH.text2, b);
    if (valid) {
        snprintf(b, sizeof(b), "%ld mV", mv);
        txt(t, 10, 78, 3, TH.text, b);
        if (Dmm::hazard())
            txt(t, 250, 114, 2, TH.err, "! HV");
        txt(t, 10, 114, 2, rail.out ? TH.err : TH.ok,
            rail.out ? "\302\315\305 \304\316\317\323\321\312\300" : "\302 \304\316\317\323\321\312\305");
    } else
        txt(t, 10, 88, 2, TH.err,
            over ? "\317\305\320\305\303\320\323\307\312\300 / OL"
                 : "\315\323\306\305\315 \321\310\303\315\300\313 V DC");
    t.drawFastHLine(10, 144, 300, TH.line);
    if (rail.have) {
        snprintf(b, sizeof(b), "\314\310\315 %ld   \314\300\312\321 %ld mV", (long)rail.low, (long)rail.high);
        txt(t, 10, 157, 1, TH.text2, b);
    }
    snprintf(b, sizeof(b), "\302\333\325\316\304\316\302  %lu", (unsigned long)rail.events);
    txt(t, 10, 178, 2, TH.trace, b);
}
static void render(Lcd& t) {
    if (id == 20)
        stopwatch(t, false, false, false, true);
    else if (id >= 15)
        engineering(t);
    else if (id == 10)
        resistor(t);
    else if (id == 14)
        monitor(t);
    else
        calc(t);
}
void enter(Lcd& t, int tool) {
    id = tool;
    mode = 0;
    defaults();
    Keys::sync();
    if (id == 14) {
        Meter::begin();
        Dmm::clear();
        rail.clear();
        valid = over = false;
        seq = Dmm::reading().seq;
        stamp = millis();
    }
    heading(t);
    render(t);
}
bool poll(Lcd& t) {
    uint8_t ok = Keys::press(Keys::OK);
    if (Keys::hit(Keys::MODE) || ok == Keys::LONG) {
        t.setTextWrap(true);
        return false;
    }
    int d = Keys::hit(Keys::RIGHT) - Keys::hit(Keys::LEFT);
    int v = Keys::hit(Keys::UP) - Keys::hit(Keys::DOWN);
    bool reset = Keys::hit(Keys::AUTO), run = Keys::hit(Keys::RUN);
    if (id == 20) {
        stopwatch(t, run, ok == Keys::SHORT, reset, false);
        return true;
    }
    bool dirty = d || v || reset || run || ok == Keys::SHORT;
    if (id == 14) {
        if (d || v || reset) {
            target = (target + d + 9) % 9;
            tol = (tol + v + 4) % 4;
            rail.clear();
            valid = over = false;
        }
        auto& r = Dmm::reading();
        if (seq != r.seq) {
            seq = r.seq;
            stamp = millis();
            dirty = true;
            over = r.ol;
            valid = r.pos == 2 && Meter::position() == 2 && r.ac == Meter::DC && r.num && !r.ol &&
                    Dmm::figures().n && r.x >= -2000 && r.x <= 2000;
            if (valid) {
                mv = (long)(r.x * 1000 + (r.x < 0 ? -0.5 : 0.5));
                rail.sample(mv, targets[target], limits[tol]);
            } else
                rail.out = false;
        }
        if (valid && (millis() - stamp > 1500 || Meter::position() != 2)) {
            valid = false;
            dirty = true;
            rail.out = false;
        }
    } else if (id == 10) {
        row = (row + d + (ok == Keys::SHORT) + 4) % 4;
        int n = row == 0 ? 9 : row == 1 ? 10 : row == 2 ? 12 : 4;
        int start = row == 0 ? 1 : 0;
        bands[row] = start + (bands[row] - start + v + n) % n;
    } else {
        if (id == 11 && row == 2 && (v || ok == Keys::SHORT)) {
            mode = (mode + (v ? v : 1) + 3) % 3;
            defaults();
            row = 2;
            render(t);
            return true;
        }
        if (reset)
            defaults();
        if (ok == Keys::SHORT)
            step = (step + 1) % (id == 19 ? 2 : 6);
        int n = id >= 15 ? 2 : 3;
        row = (row + d + n) % n;
        long a = values[row] + v * steps[step];
        long lo = 1, hi = 999999;
        if (id == 19) {
            lo = row ? 0 : 10;
            hi = row ? 7 : 99;
        }
        if (id == 18 && row) {
            lo = 0;
            hi = 100;
        }
        values[row] = a < lo ? lo : a > hi ? hi : a;
    }
    if (dirty)
        render(t);
    return true;
}
} // namespace Workshop
