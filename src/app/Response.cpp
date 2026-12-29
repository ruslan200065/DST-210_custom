#include "Response.h"
#include "Gen.h"
#include "Config.h"
#include "Frontend.h"
#include "Acquire.h"
#include "Lcd.h"
#include "Theme.h"
#include "Keys.h"
namespace Response {
static float reference[N], db[N], samples[3];
static bool busy, ready, done, blocked, skip;
static int point, cursor, taken;
static uint32_t since;
static uint8_t prior;
static bool coupling;
static const char* error;
static void text(Lcd& t, int x, int y, int k, uint16_t c, const char* s) {
    t.setTextSize(k);
    t.setCursor(x, y);
    t.setTextColor(c);
    t.print(s);
}
static void paint(Lcd& t) {
    t.fillScreen(TH.bg);
    t.setTextWrap(false);
    t.fillRect(0, 0, 320, 29, TH.bar);
    text(t, 9, 7, 2, TH.barText, "\300\327\325 / RusXray");
    text(t, 219, 10, 1, TH.barHi, "50 - 8000 Hz");
    if (blocked) {
        text(
            t, 10, 70, 1, TH.err,
            "\302 \315\300\321\322\320\316\311\312\300\325 \302\333\312\313\336\327\310\322\305 \303\305\315\305\320\300\322\316\320");
        return;
    }
    if (done) {
        for (int j = 0; j <= 4; j++) {
            int y = 50 + 28 * j;
            char s[10];
            snprintf(s, sizeof(s), "%d", -10 * j);
            text(t, 4, y - 3, 1, TH.muted, s);
            t.drawFastHLine(29, y, 278, TH.line);
        }
        t.drawFastHLine(29, 58, 278, TH.mark);
        int px = 0, py = 0;
        for (int i = 0; i < N; i++) {
            int x = 30 + int(275 * logf(hz[i] / 50.f) / logf(160.f));
            if (cursor == i)
                t.drawFastVLine(x, 34, 132, TH.muted);
            if (db[i] < -90) {
                px = 0;
                t.drawPixel(x, 164, TH.err);
                continue;
            }
            int y = 50 - int(db[i] * 2.8f);
            if (y < 35)
                y = 35;
            if (y > 162)
                y = 162;
            if (px)
                t.drawLine(px, py, x, y, TH.trace);
            t.fillCircle(x, y, cursor == i ? 4 : 2, cursor == i ? TH.mark : TH.trace);
            px = x;
            py = y;
        }
        char b[48];
        int q = lroundf(db[cursor] * 10);
        if (db[cursor] < -90)
            snprintf(b, sizeof(b), "%u Hz   \315\305\322 \304\300\315\315\333\325", unsigned(hz[cursor]));
        else
            snprintf(b, sizeof(b), "%u Hz    %s%d.%d dB", unsigned(hz[cursor]), q < 0 ? "-" : "+",
                     abs(q) / 10, abs(q) % 10);
        text(t, 10, 175, 2, TH.text, b);
        int f = crossing(db);
        if (f)
            snprintf(b, sizeof(b), "\317\305\320\302\333\311 \321\317\300\304 -3 dB   ~%d Hz", f);
        else
            snprintf(b, sizeof(b), "\321\317\300\304 -3 dB \315\305 \315\300\311\304\305\315");
        text(t, 10, 202, 1, TH.text2, b);
        return;
    }
    text(t, 10, 42, 2, TH.trace,
         ready ? "2 / \327\305\320\305\307 \324\310\313\334\322\320" : "1 / \335\322\300\313\316\315");
    text(t, 10, 70, 1, TH.text2,
         ready ? "OUT -> \302\325\316\304 \324\310\313\334\322\320\300. \331\323\317 -> \302\333\325\316\304"
               : "\302\333\325\316\304 \303\305\315\305\320\300\322\316\320\300 -> \331\323\317 X1");
    text(
        t, 10, 86, 1, TH.text2,
        "\316\301\331\310\311 GND. \317\300\321\321\310\302\315\300\337 \326\305\317\334 \301\305\307 \317\310\322\300\315\310\337");
    if (busy) {
        char b[38];
        snprintf(b, sizeof(b), "%d/%d    %u Hz", point + 1, N, unsigned(hz[point]));
        text(t, 12, 120, 2, TH.text, b);
        t.fillRect(10, 151, 300, 7, TH.line);
        t.fillRect(10, 151, 300 * point / N, 7, TH.trace);
        text(
            t, 10, 188, 1, TH.mark,
            "\302\333\325\316\304 \300\312\322\310\302\305\315. RUN \304\313\337 \316\321\322\300\315\316\302\312\310");
    } else {
        text(t, 10, 119, 2, TH.text, "RUN  \315\300\327\300\322\334");
        text(
            t, 10, 151, 1, TH.muted,
            "\321\310\315\323\321 \321 \317\316\321\322\316\337\315\315\316\311 \321\316\321\322\300\302\313\337\336\331\305\311");
        text(
            t, 10, 170, 1, TH.muted,
            "\317\320\316\325\316\304 \317\316 18 \327\300\321\322\316\322\300\314. \302\333\325\316\304 \302\333\312\313.");
        if (error)
            text(t, 10, 196, 1, TH.err, error);
    }
}
static void stop() {
    if (busy)
        Gen::sweep(0);
    busy = false;
    Acq::pause();
}
static void next(Lcd& t) {
    uint32_t f = hz[point];
    Gen::sweep(f);
    Acq::setSampleRate(f * (f > 2000 ? 25 : 100));
    Acq::discard();
    since = millis();
    taken = 0;
    skip = true;
    paint(t);
}
void enter(Lcd& t) {
    Keys::sync();
    prior = Frontend::range();
    coupling = Frontend::couplingDC();
    busy = done = ready = false;
    error = nullptr;
    cursor = 0;
    blocked = Config::genOut != Config::GEN_OFF;
    if (!blocked) {
        Acq::pause();
        Acq::onBlock(nullptr);
        Frontend::setCouplingDC(true);
        Frontend::setRange(6);
    }
    paint(t);
}
void leave() {
    stop();
    Frontend::setRange(prior);
    Frontend::setCouplingDC(coupling);
}
void poll(Lcd& t) {
    if (blocked)
        return;
    if (Keys::hit(Keys::RUN)) {
        if (busy) {
            stop();
            error = "\316\321\322\300\315\316\302\313\305\315\316";
            paint(t);
            return;
        }
        error = nullptr;
        point = 0;
        busy = true;
        done = false;
        next(t);
        return;
    }
    if (!busy) {
        if (Keys::hit(Keys::OK)) {
            ready = done = false;
            error = nullptr;
            paint(t);
        }
        int d = Keys::hit(Keys::RIGHT) - Keys::hit(Keys::LEFT);
        if (done && d) {
            cursor = (cursor + d + N) % N;
            paint(t);
        }
        return;
    }
    uint32_t age = millis() - since;
    if (age > 2400) {
        stop();
        error = "\315\305\322 \304\300\315\315\333\325 \300\326\317";
        paint(t);
        return;
    }
    if (age < 120) {
        Acq::discard();
        return;
    }
    uint16_t n;
    bool over;
    const uint16_t* p = Acq::readyHalf(n, over);
    if (!p || n < 1000)
        return;
    if (skip) {
        skip = false;
        return;
    }
    bool clip = Acq::lastLo() <= 16 || Acq::lastHi() >= 4064;
    float a = fundamental(p, hz[point] > 2000 ? 4 : 1);
    if (!Acq::halfIntact())
        return;
    if (clip) {
        stop();
        error = "\317\305\320\305\303\320\323\307\312\300 \302\325\316\304\300";
        paint(t);
        return;
    }
    samples[taken++] = a;
    if (taken < 3)
        return;
    a = median(samples[0], samples[1], samples[2]);
    if (!ready) {
        if (a < 180) {
            stop();
            error =
                "\321\313\300\301\333\311 \335\322\300\313\316\315. \317\320\316\302\305\320\334\322\305 \331\323\317 X1";
            paint(t);
            return;
        }
        reference[point] = a;
    } else
        db[point] = a < 12 ? -100.f : 20 * log10f(a / reference[point]);
    if (++point < N) {
        next(t);
        return;
    }
    stop();
    done = ready;
    ready = true;
    cursor = 0;
    paint(t);
}
} // namespace Response
