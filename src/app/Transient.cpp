#include "Transient.h"
#include "Link.h"
#include "Gen.h"
#include "Config.h"
#include "Frontend.h"
#include "Acquire.h"
#include "Lcd.h"
#include "Theme.h"
#include "Keys.h"
namespace Transient {
static int indexR = 2, speed, step, count;
static bool pairMode, blocked, busy, skip, dc, diagram;
static uint8_t prior, trace[128];
static unsigned long since;
static float series[3], tau[2], nf, ohm;
static bool solved;
static const char* error;
static void label(Lcd& t, int x, int y, int k, uint16_t c, const char* s) {
    t.setTextSize(k);
    t.setTextColor(c);
    t.setCursor(x, y);
    t.print(s);
}
static void circuit(Lcd& t) {
    int y = 104;
    t.drawFastHLine(10, y, 298, TH.trace);
    label(t, 8, 83, 1, TH.trace, "OUT");
    label(t, 263, 83, 1, TH.trace, "\331\323\317 X1");
    auto r = [&](int x, const char* s) {
        t.fillRect(x, y - 8, 56, 17, TH.bar);
        t.drawRect(x, y - 8, 56, 17, TH.barHi);
        label(t, x + 6, y - 3, 1, TH.barHi, s);
    };
    char s[20];
    snprintf(s, sizeof(s), "%d", resistors[indexR]);
    if (pairMode) {
        r(42, "2.2k");
        if (step == 1)
            r(110, "+10k");
        r(180, "Rx");
    } else
        r(104, s);
    t.fillCircle(246, y, 3, TH.trace);
    t.drawFastVLine(246, y, 25, TH.trace);
    t.drawFastHLine(231, 129, 31, TH.mark);
    t.drawFastHLine(231, 136, 31, TH.mark);
    label(t, 272, 129, 1, TH.mark, "Cx");
    t.drawFastVLine(246, 137, 19, TH.text2);
    t.drawFastHLine(10, 155, 298, TH.text2);
    t.fillCircle(246, 155, 3, TH.text2);
    label(t, 9, 142, 1, TH.text2, "GND");
    label(t, 282, 142, 1, TH.text2, "GND");
    label(
        t, 10, 169, 1, TH.muted,
        "\322\316\313\334\312\316 \320\300\307\320\337\306\305\315\315\300\337 \326\305\317\334 \301\305\307 \317\310\322\300\315\310\337");
}
static void paint(Lcd& t) {
    char s[48];
    t.fillScreen(TH.bg);
    t.setTextWrap(false);
    t.fillRect(0, 0, 320, 29, TH.bar);
    label(t, 9, 7, 2, TH.barText, pairMode ? "RC-\322\305\321\322" : "\305\314\312\316\321\322\334");
    label(t, 234, 11, 1, TH.barHi, "RusXray 1.2");
    if (blocked) {
        label(
            t, 8, 64, 1, TH.err,
            "\302\333\312\313\336\327\310\322\305 \303\305\315\305\320\300\322\316\320 \302 \315\300\321\322\320\316\311\312\300\325");
        return;
    }
    if (busy) {
        snprintf(s, sizeof(s), "\310\307\314\305\320\305\315\310\305  %u Hz", rates[speed]);
        label(t, 9, 50, 2, TH.text, s);
        t.fillRect(10, 93, 300, 7, TH.line);
        t.fillRect(10, 93, (speed + 1) * 75, 7, TH.trace);
        label(
            t, 10, 133, 1, TH.mark,
            "\302\333\325\316\304 \302\312\313\336\327\305\315. RUN \304\313\337 \316\321\322\300\315\316\302\312\310");
        return;
    }
    if (step == 2 && !diagram) {
        if (!pairMode || solved) {
            if (nf >= 1000)
                snprintf(s, sizeof(s), "%lu.%03lu uF", (unsigned long)lroundf(nf) / 1000,
                         (unsigned long)lroundf(nf) % 1000);
            else {
                long q = lroundf(nf * 100);
                snprintf(s, sizeof(s), "%ld.%02ld nF", q / 100, q % 100);
            }
            label(t, 10, 39, 3, TH.trace, s);
        } else
            label(t, 10, 41, 2, TH.err, "R \310 C \315\305 \320\300\307\304\305\313\305\315\333");
        if (pairMode) {
            snprintf(s, sizeof(s), "T1 %lu us    T2 %lu us", (unsigned long)lroundf(tau[0]),
                     (unsigned long)lroundf(tau[1]));
            label(t, 10, 70, 1, TH.text2, s);
            if (solved)
                snprintf(s, sizeof(s), "Rx ~ %ld Ohm", lroundf(ohm));
            else
                snprintf(s, sizeof(s), "\317\320\316\302\305\320\334\322\305 R \310 \321\325\305\314\323");
        } else {
            snprintf(s, sizeof(s), "R %d Ohm   /   T %lu us", resistors[indexR],
                     (unsigned long)lroundf(tau[0]));
            label(t, 10, 70, 1, TH.text2, s);
            snprintf(s, sizeof(s), "Fc ~ %lu Hz", (unsigned long)lroundf(159154.943f / tau[0]));
        }
        label(t, 10, 86, 2, TH.text, s);
        for (int y = 116; y <= 188; y += 18)
            t.drawFastHLine(10, y, 300, TH.line);
        for (int x = 10; x <= 310; x += 50)
            t.drawFastVLine(x, 116, 73, TH.line);
        for (int i = 1; i < 128; i++)
            t.drawLine(10 + 299 * (i - 1) / 127, 188 - trace[i - 1], 10 + 299 * i / 127, 188 - trace[i],
                       TH.trace);
        snprintf(s, sizeof(s),
                 "\307\300\320\337\304 / \321\317\300\304   %u Hz   RUN \317\316\302\322\316\320",
                 rates[speed]);
        label(t, 10, 201, 1, TH.text2, s);
        return;
    }
    if (pairMode) {
        label(t, 10, 43, 2, TH.text,
              step == 1 ? "2 / \304\316\301\300\302\334\322\305 10 kOhm"
                        : "1 / \321 \320\305\307\310\321\322\316\320\316\314 2.2k");
        if (step == 1) {
            snprintf(s, sizeof(s), "T1 ~ %lu us. \302\333\325\316\304 \302\333\312\313.",
                     (unsigned long)lroundf(tau[0]));
            label(t, 10, 65, 1, TH.trace, s);
        }
    } else {
        snprintf(s, sizeof(s), "R = %d Ohm", resistors[indexR]);
        label(t, 10, 44, 2, TH.text, s);
        label(
            t, 10, 65, 1, TH.muted,
            "\302\333\301\305\320\310\322\305 \323\321\322\300\315\316\302\313\305\315\315\333\311 \320\305\307\310\321\322\316\320");
    }
    circuit(t);
    label(t, 10, 194, 1, error ? TH.err : TH.trace,
          error       ? error
          : step == 2 ? "OK \320\305\307\323\313\334\322\300\322   RUN \317\316\302\322\316\320"
                      : "RUN \310\307\314\305\320\310\322\334    \302\333\325\316\304 \302\333\312\313.");
}
static void stop() {
    if (busy)
        Gen::pulse(0);
    busy = false;
    Acq::pause();
}
static void range(Lcd& t) {
    Gen::pulse(rates[speed]);
    Acq::setSampleRate(512 * rates[speed]);
    since = millis();
    count = 0;
    skip = true;
    Acq::discard();
    paint(t);
}
void enter(Lcd& t, int id) {
    Keys::sync();
    pairMode = id == 23;
    blocked = Config::genOut != Config::GEN_OFF;
    prior = Frontend::range();
    dc = Frontend::couplingDC();
    step = 0;
    error = nullptr;
    busy = diagram = false;
    if (!blocked) {
        Acq::pause();
        Acq::onBlock(nullptr);
        Frontend::setRange(6);
        Frontend::setCouplingDC(true);
    }
    paint(t);
}
void leave() {
    stop();
    Frontend::setRange(prior);
    Frontend::setCouplingDC(dc);
}
static void fail(Lcd& t, const char* e) {
    stop();
    error = e;
    paint(t);
}
void poll(Lcd& t) {
    if (blocked)
        return;
    if (Keys::hit(Keys::RUN)) {
        if (busy) {
            fail(t, "\316\321\322\300\315\316\302\313\305\315\316. \302\333\325\316\304 \302\333\312\313.");
            return;
        }
        if (step == 2 && pairMode) {
            step = 0;
            diagram = false;
            error = nullptr;
            paint(t);
            return;
        }
        if (!pairMode)
            step = 0;
        diagram = false;
        busy = true;
        speed = 0;
        error = nullptr;
        range(t);
        return;
    }
    if (!busy) {
        int d = Keys::hit(Keys::RIGHT) - Keys::hit(Keys::LEFT);
        if (d && !pairMode) {
            indexR = (indexR + 5 + d) % 5;
            step = 0;
            error = nullptr;
            paint(t);
        }
        if (Keys::hit(Keys::OK)) {
            if (step == 2)
                diagram = !diagram;
            paint(t);
        }
        if (Keys::hit(Keys::AUTO)) {
            step = 0;
            diagram = false;
            error = nullptr;
            paint(t);
        }
        return;
    }
    uint32_t age = millis() - since;
    if (age > 3300) {
        fail(t,
             "\315\305\322 \321\322\300\301\310\313\334\315\333\325 \304\300\315\315\333\325 \300\326\317");
        return;
    }
    if (age < 125) {
        Acq::discard();
        return;
    }
    uint16_t n;
    bool over;
    const uint16_t* p = Acq::readyHalf(n, over);
    if (!p || n < 1024)
        return;
    if (skip) {
        skip = false;
        return;
    }
    if (Acq::lastLo() <= 16 || Acq::lastHi() >= 4064) {
        fail(t, "\317\305\320\305\303\320\323\307\312\300 \302\325\316\304\300");
        return;
    }
    uint16_t w[512];
    for (int i = 0; i < 512; i++)
        w[i] = (p[i] + p[i + 512]) / 2;
    if (!Acq::halfIntact())
        return;
    Fit f{};
    Quality quality = fit(w, Acq::sampleRate(), f);
    if (quality != GOOD) {
        if (speed < 3 && quality != FAST) {
            ++speed;
            range(t);
            return;
        }
        fail(
            t,
            quality == FAST
                ? "\321\313\310\330\312\316\314 \301\333\321\322\320\316. \317\320\316\302\305\320\334\322\305 C \310 R"
            : quality == LOW_SIGNAL
                ? "\321\313\300\301\333\311 \321\310\303\315\300\313. \317\320\316\302\305\320\334\322\305 \331\323\317 X1"
                : "\315\305\322 \323\321\322\316\311\327\310\302\316\311 RC-\312\320\310\302\316\311");
        return;
    }
    series[count++] = f.us;
    if (count < 3)
        return;
    float lo = series[0], hi = lo;
    for (int i = 1; i < 3; i++) {
        if (series[i] < lo)
            lo = series[i];
        if (series[i] > hi)
            hi = series[i];
    }
    if (hi > lo * 1.12f) {
        fail(
            t,
            "\315\305\321\322\300\301\310\313\334\315\316. \317\320\316\302\305\320\334\322\305 \312\316\315\322\300\312\322\333");
        return;
    }
    stop();
    tau[step] = series[0] + series[1] + series[2] - hi - lo;
    for (int i = 0; i < 128; i++) {
        int h = (cell(w, f.edge - 12 + i * 4) - f.lo) * 72 / (f.hi - f.lo);
        trace[i] = h < 0 ? 0 : h > 72 ? 72 : h;
    }
    if (pairMode && step == 0)
        step = 1;
    else {
        step = 2;
        if (pairMode)
            solved = solve(tau[0], tau[1], nf, ohm);
        else
            nf = tau[0] * 1000.f / resistors[indexR];
    }
    paint(t);
}
bool measuring() {
    return busy;
}
void restorePC(Lcd& t) {
    paint(t);
}
void reportPC() {
    bool ok = !blocked && !busy && !error && step == 2 && (!pairMode || solved);
    char b[480];
    int n = snprintf(
        b, sizeof b,
        "{\"t\":\"panel\",\"mode\":\"rc\",\"busy\":%d,\"step\":%d,\"error\":%d,\"ok\":%d,\"nf100\":%ld,\"ohm\":%ld,\"us\":%ld,\"trace\":\"",
        busy, step, blocked || error != nullptr, ok, ok ? lroundf(nf * 100.f) : 0L,
        ok ? (pairMode ? lroundf(ohm) : long(resistors[indexR])) : 0L,
        ok ? lroundf(tau[pairMode ? 1 : 0]) : 0L);
    if (ok)
        for (auto x : trace) {
            const char* h = "0123456789ABCDEF";
            b[n++] = h[x >> 4];
            b[n++] = h[x & 15];
        }
    strcpy(b + n, "\"}");
    Link::send(b);
}
} // namespace Transient
