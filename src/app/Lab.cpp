#include <Arduino.h>
#include "Frontend.h"
#include "Acquire.h"
#include "Lcd.h"
#include "Theme.h"
#include "Keys.h"
#include "Config.h"
#include "Link.h"
#include "Spectrum13.h"
#include "Work16.h"
#include "Drive14.h"
namespace RX {
int selection();
}
namespace Gen {
uint32_t custom(const uint16_t*, uint32_t);
}
namespace Lab {
static DSP13::Wave w;
static DSP13::Frame& f = Work16::region<DSP13::Frame>();
static_assert(sizeof(f) < 16384, "shared capture RAM");
static int page, field, step, band = 1, range = 6, prior, sweep, nowHz, actual;
static bool leased;
static uint32_t leaseTime;
static bool output, background, run, blocked, dc, oldDC, hold, waiting;
static uint32_t driveMs, last, settle, epoch;
static unsigned drawn;
static int reference, measured;
static const int rates[] = {16000, 48000, 192000, 960000};
static const int steps[] = {1, 10, 100, 1000};
static int limit(int x, int a, int b) {
    return x < a ? a : x > b ? b : x;
}
static void label(Lcd& t, int x, int y, int k, uint16_t c, const char* s) {
    t.setTextSize(k);
    t.setTextColor(c);
    t.setCursor(x, y);
    t.print(s);
}
bool active() {
    return output;
}
int frequency() {
    return output ? actual : 0;
}
void stopOutput() {
    if (output)
        Gen::custom(nullptr, 0);
    leased = false;
    output = false;
    background = false;
    actual = 0;
}
bool renew() {
    if (!leased || !output)
        return false;
    leaseTime = millis();
    return true;
}
void release() {
    if (leased)
        stopOutput();
}
bool remote(int hz, int shape, int span, int duty) {
    if (!hz) {
        release();
        return true;
    }
    if (Config::genOut != Config::GEN_OFF || !Link::fast() || hz < 1 || hz > 10000 || shape < 0 ||
        shape > 4 || span < 100 || span > 2800 || duty < 5 || duty > 95)
        return false;
    if (output && !leased)
        return false;
    stopOutput();
    sweep = 0;
    w.hz = hz;
    w.shape = shape;
    w.span = span;
    w.center = 1550;
    w.duty = duty;
    w.make();
    actual = Gen::custom(w.data, hz);
    output = leased = actual > 0;
    leaseTime = millis();
    return output;
}
void tick() {
    if (leased && (!Link::fast() || millis() - leaseTime > 2500))
        stopOutput();
    if (output && sweep && millis() - driveMs >= 100) {
        driveMs = millis();
        nowHz = nowHz >= w.hz ? (w.hz + 9) / 10 : limit(nowHz + 1 + nowHz / 12, 1, w.hz);
        actual = Gen::custom(w.data, nowHz);
    }
}
bool control() {
    int d = int(Keys::hit(52)) - int(Keys::hit(51));
    if (Keys::hit(53) && output) {
        stopOutput();
        return true;
    }
    if (output && d && !leased) {
        sweep = 0;
        w.hz = limit(w.hz + d * steps[step], 1, 10000);
        actual = Gen::custom(w.data, w.hz);
        return true;
    }
    return false;
}
bool ratio(char* b, unsigned len, int pp, bool valid) {
    if (!output)
        return false;
    if (!valid || sweep || pp <= 0 || w.shape == 5)
        snprintf(b, len, "OUT %d \303\326   \302\325 %d \314\302   K --", actual, pp);
    else {
        int base = page == 25 && reference ? reference : w.span;
        int gain = (pp * 100 + base / 2) / base;
        int db = int(roundf(200 * log10f(float(pp) / base)));
        snprintf(b, len, "OUT %d \303\326  %d \314\302  %s%d.%02d  %s%d.%d \304\301", actual, pp,
                 page == 25 && reference ? "K=" : "K~", gain / 100, gain % 100, db < 0 ? "-" : "",
                 abs(db) / 10, abs(db) % 10);
    }
    return true;
}
static void heading(Lcd& t) {
    t.fillRect(0, 0, 320, 23, TH.bar);
    label(t, 8, 4, 2, TH.barHi, page == 24 ? "\303\305\315\305\320\300\322\316\320" : "FFT / 1024");
    label(t, 226, 8, 1, (page == 24 ? output : run) ? TH.ok : TH.mark,
          (page == 24 ? output : run) ? (page == 24 ? "OUT \302\312\313" : "\307\300\325\302\300\322")
                                      : (page == 24 ? "OUT \302\333\312\313" : "\317\300\323\307\300"));
}
static void hzLabel(Lcd& t) {
    char b[20];
    snprintf(b, sizeof b, "%5d \303\326", output ? actual : w.hz);
    t.fillRect(9, 33, 104, 17, TH.bg);
    label(t, 9, 33, 2, TH.trace, b);
}
static void generator(Lcd& t) {
    static const char* forms[] = {"\321\310\315\323\321",
                                  "\310\314\317\323\313\334\321",
                                  "\322\320\305\323\303\316\313\334\315\310\312",
                                  "\317\310\313\300 +",
                                  "\317\310\313\300 -",
                                  "\317\321\317 100"};
    static const char* names[] = {"\324\316\320\314\300",
                                  "\327\300\321\322\316\322\300",
                                  "\320\300\307\314\300\325",
                                  "\326\305\315\322\320",
                                  "\307\300\317\316\313\315\305\315\310\305",
                                  "\320\300\307\302\305\320\322\312\300"};
    heading(t);
    hzLabel(t);
    char b[32];
    snprintf(b, sizeof b, "\330\300\303 %d \303\326", steps[step]);
    t.fillRect(8, 56, 112, 39, TH.bg);
    label(t, 10, 59, 1, TH.text2, b);
    t.fillRoundRect(7, 72, 110, 21, 4, field == 6 ? TH.sel : TH.bar);
    label(t, 12, 79, 1, field == 6 ? TH.selText : TH.barHi,
          background ? "\324\316\315 \302\312\313 / RUN" : "\324\316\315 \302\333\312\313 / RUN");
    t.fillRoundRect(125, 29, 188, 65, 6, TH.bar);
    t.drawFastHLine(129, 61, 180, TH.line);
    int prev = 0;
    for (int i = 0; i < 180; i++) {
        int y = 89 - w.data[i * 2 % 100] * 56 / 3800;
        if (i)
            t.drawLine(128 + i, prev, 129 + i, y, TH.trace);
        prev = y;
    }
    for (int i = 0; i < 6; i++) {
        int x = 6 + 156 * (i % 2), y = 100 + 40 * (i / 2);
        bool sel = field == i;
        t.fillRoundRect(x, y, 151, 36, 5, sel ? TH.sel : TH.bar);
        label(t, x + 7, y + 4, 1, sel ? TH.selText : TH.barText, names[i]);
        if (!i)
            snprintf(b, sizeof b, "%s", forms[w.shape]);
        if (i == 1)
            snprintf(b, sizeof b, "%d \303\326", w.hz);
        if (i == 2 || i == 3)
            snprintf(b, sizeof b, "%d \314\302", i == 2 ? w.span : w.center);
        if (i == 4) {
            if (w.shape == 1)
                snprintf(b, sizeof b, "%d%%", w.duty);
            else
                strcpy(b, "\310\314\317\323\313\334\321");
        }
        if (i == 5)
            strcpy(b, sweep ? "1/10 .. 1" : "\302\333\312\313");
        label(t, x + 7, y + 16, 2, sel ? TH.selText : TH.barHi, b);
    }
}
static void genPoll(Lcd& t) {
    if (blocked)
        return;
    int d = int(Keys::hit(Keys::RIGHT)) - int(Keys::hit(Keys::LEFT));
    bool ok = Keys::hit(Keys::OK), toggle = Keys::hit(Keys::RUN);
    bool changed = field != RX::selection();
    field = RX::selection();
    if (toggle)
        output = !output;
    if (field == 6 && (d || ok)) {
        background = !background;
        generator(t);
        return;
    }
    if (d || ok) {
        switch (field) {
        case 0:
            w.shape = (w.shape + d + 6) % 6;
            break;
        case 1:
            if (ok)
                step = (step + 1) % 4;
            else
                w.hz = limit(w.hz + d * steps[step], 1, 10000);
            break;
        case 2:
            w.span = limit(ok ? 2000 : w.span + d * 100, 100, 2900);
            break;
        case 3:
            w.center = ok ? 1550 : w.center + d * 50;
            break;
        case 4:
            w.shape = 1;
            w.duty = limit(ok ? 50 : w.duty + d, 1, 99);
            break;
        case 5:
            sweep = !sweep;
            break;
        }
        w.center = limit(w.center, 100 + w.span / 2, 3000 - w.span / 2);
    }
    if (toggle || d || (ok && field != 1)) {
        w.make();
        nowHz = sweep ? (w.hz + 9) / 10 : w.hz;
        actual = Gen::custom(output ? w.data : nullptr, nowHz);
        driveMs = millis();
        changed = true;
    }
    if (changed || ok)
        generator(t);
    static int shown;
    if (output && sweep && shown != actual) {
        hzLabel(t);
        shown = actual;
    }
}
static void axes(Lcd& t) {
    char b[52];
    heading(t);
    t.fillRect(0, 185, 320, 39, TH.bg);
    snprintf(b, sizeof b, "0             %9lu         %9lu \303\326", (unsigned long)Acq::sampleRate() / 4,
             (unsigned long)Acq::sampleRate() / 2);
    label(t, 34, 187, 1, TH.text2, b);
    snprintf(b, sizeof b, "R%d  %s  \314\300\312\321 %s  \325\300\315\315  \330\300\303 %lu.%lu \303\326",
             range, dc ? "DC" : "AC", hold ? "\302\312\313" : "\302\333\312\313",
             (unsigned long)Acq::sampleRate() / 1024, (unsigned long)Acq::sampleRate() * 10 / 1024 % 10);
    label(t, 8, 206, 1, TH.barHi, b);
}
static void reset(Lcd& t) {
    reference = measured = 0;
    Acq::pause();
    Acq::onBlock(nullptr);
    Frontend::setRange(range);
    Frontend::setCouplingDC(dc);
    Acq::setSampleRate(rates[band]);
    Acq::discard();
    memset(f.peaks, 0, 256);
    memset(f.prev, 255, 256);
    memset(f.cap, 255, 256);
    t.fillRect(0, 24, 320, 161, TH.bg);
    for (int i = 0; i <= 3; i++) {
        char s[8];
        snprintf(s, sizeof s, "%d", -24 * i);
        label(t, 5, 34 + 48 * i, 1, TH.text2, s);
    }
    axes(t);
    last = settle = epoch = millis();
    drawn = 0;
    waiting = false;
}
static void spectrum(Lcd& t) {
    if (control()) {
        run = true;
        reset(t);
        return;
    }
    if (Keys::hit(57) || Keys::hit(58)) {
        reference = reference ? 0 : measured;
        t.fillRect(0, 197, 320, 26, TH.bg);
        label(
            t, 8, 206, 1, reference ? TH.ok : TH.mark,
            reference
                ? "\335\322\300\313\316\315 A \307\300\317\310\321\300\315 / \317\305\320\305\315\305\321\310\322\305 \331\323\317 \315\300 B"
            : measured
                ? "\335\322\300\313\316\315 \321\301\320\316\330\305\315"
                : "\315\323\306\305\315 \321\322\300\301\310\313\334\315\333\311 \321\310\315\323\321 OUT \310 \317\310\312 \315\300 \302\325\316\304\305");
        return;
    }
    int d = int(Keys::hit(Keys::RIGHT)) - int(Keys::hit(Keys::LEFT));
    bool ok = Keys::hit(Keys::OK);
    if (Keys::hit(Keys::RUN)) {
        run = !run;
        waiting = false;
        epoch = millis();
        drawn = 0;
        heading(t);
    }
    if (d || ok) {
        switch (RX::selection()) {
        case 0:
            band = (band + d + 4) % 4;
            break;
        case 1:
            range = ok ? 6 : limit(range + d, 0, Frontend::RANGE_MAX);
            break;
        case 2:
            if (!run)
                run = true;
            if (d)
                hold = d > 0;
            memset(f.peaks, 0, 256);
            axes(t);
            break;
        case 3:
            dc = !dc;
            break;
        }
        if (RX::selection() != 2) {
            run = true;
            reset(t);
        }
    }
    if (!run || millis() - settle < 100)
        return;
    if (!waiting) {
        if (millis() - last < 33)
            return;
        Acq::discard();
        waiting = true;
        return;
    }
    uint16_t n;
    bool over;
    auto p = Acq::readyHalf(n, over);
    if (!p || n < 1024 || over || !Acq::halfIntact())
        return;
    waiting = false;
    last = millis();
    bool clip = Acq::lastLo() <= 16 || Acq::lastHi() >= 4064;
    // readyHalf widens into a separate CPU-owned array.
    if (Link::fast())
        Link::wave(p, 1024, Acq::sampleRate(), "fft", "live", false);
    f.transform(p);
    ++drawn;
    uint32_t elapsed = millis() - epoch;
    if (elapsed >= 1000) {
        char speed[18];
        snprintf(speed, sizeof speed, "%2u \312/\321", unsigned((drawn * 1000 + elapsed / 2) / elapsed));
        t.fillRect(141, 6, 76, 12, TH.bar);
        label(t, 147, 8, 1, TH.barText, speed);
        epoch = millis();
        drawn = 0;
    }
    uint16_t col[145];
    for (int i = 0; i < 256; i++) {
        uint32_t a = f.power[2 * i], b = f.power[2 * i + 1];
        int h = f.height(a > b ? a : b);
        if (hold && f.peaks[i] < h)
            f.peaks[i] = h;
        int cap = hold ? f.peaks[i] : 0;
        if (h == f.prev[i] && cap == f.cap[i])
            continue;
        f.prev[i] = h;
        f.cap[i] = cap;
        for (int j = 0; j <= 144; j++)
            col[144 - j] = cap && j == cap            ? TH.mark
                           : j < h                    ? TH.trace
                           : (!(j % 48) || !(i % 64)) ? TH.line
                                                      : TH.bg;
        t.pushColumn(36 + i, 37, 145, col);
    }
    char b[48];
    if (clip && output)
        snprintf(b, sizeof b,
                 "OUT %d \303\326   \317\305\320\305\303\320\323\307\312\300 \302\325\316\304\300", actual);
    else if (clip)
        strcpy(
            b,
            "\317\305\320\305\303\320\323\307\312\300 / \323\302\305\313\310\327\334\322\305 \304\310\300\317\300\307\316\315");
    else if (f.db < -72)
        strcpy(b, "\315\305\322 \317\310\312\300 \302\333\330\305 -72 \304\301");
    else
        snprintf(b, sizeof b, "\317\310\312 %lu \303\326     %d \304\301 FS",
                 (unsigned long)(f.bin * Acq::sampleRate() / 1024 + .5f), int(roundf(f.db)));
    measured = 0;
    if (output && !clip) {
        float bin = actual * 1024.f / Acq::sampleRate();
        if (sweep || w.shape != 0 || bin < 2 || bin > 510 || fabsf(f.bin - bin) > .85f || f.db < -60)
            snprintf(b, sizeof b, "OUT %d \303\326   \317\310\312 %lu \303\326   K --", actual,
                     (unsigned long)(f.bin * Acq::sampleRate() / 1024 + .5f));
        else {
            int pp = int(4096000.f * powf(10.f, f.db / 20) / Frontend::countsPerVolt() + .5f);
            measured = pp;
            ratio(b, sizeof b, pp, true);
        }
    }
    t.fillRect(35, 24, 285, 12, TH.bg);
    label(t, 36, 26, 1, clip ? TH.err : TH.trace, b);
}
void enter(Lcd& t, int id) {
    Keys::sync();
    page = id;
    field = 0;
    run = id == 25;
    t.fillScreen(TH.bg);
    t.setTextWrap(false);
    if (id == 24) {
        blocked = Config::genOut != Config::GEN_OFF;
        if (blocked) {
            label(
                t, 10, 50, 1, TH.err,
                "\302\333\312\313\336\327\310\322\305 \303\305\315\305\320\300\322\316\320 \302 \315\300\321\322\320\316\311\312\300\325");
            return;
        }
        w.make();
        generator(t);
    } else {
        prior = Frontend::range();
        oldDC = Frontend::couplingDC();
        Link::liveScreen(true);
        reset(t);
    }
}
void leave() {
    reference = measured = 0;
    if (page == 24 && !background) {
        stopOutput();
    } else if (page == 24) {
        if (!output)
            background = false;
    } else {
        Acq::pause();
        Frontend::setRange(prior);
        Frontend::setCouplingDC(oldDC);
        Link::liveScreen(false);
    }
    run = false;
}
void poll(Lcd& t) {
    if (page == 24)
        genPoll(t);
    else
        spectrum(t);
}
void restorePC(Lcd& t) {
    if (page == 24) {
        if (!blocked)
            generator(t);
    } else {
        heading(t);
        axes(t);
        memset(f.prev, 255, 256);
        memset(f.cap, 255, 256);
    }
}
void reportPC() {
    if (page != 24)
        return;
    char b[200];
    snprintf(
        b, sizeof b,
        "{\"t\":\"panel\",\"mode\":\"generator\",\"on\":%d,\"hz\":%d,\"shape\":%d,\"mv\":%d,\"duty\":%d,\"blocked\":%d}",
        output, output ? actual : w.hz, w.shape, w.span, w.duty, blocked);
    Link::send(b);
}
} // namespace Lab
