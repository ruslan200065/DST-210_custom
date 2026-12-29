#include <Arduino.h>
#include "Lcd.h"
#include "Keys.h"
#include "Theme.h"
#include "Meter.h"
#include "Frontend.h"
#include "Acquire.h"
#include "Link.h"
#include "Work16.h"
#include "Spectrum13.h"
#include "Analysis16.h"
#include "Rs232.h"
namespace RX {
int selection();
}
namespace Diagnostics {
using namespace Analysis16;
static const int rails[] = {1800, 3300, 5000, 12000, 24000};
static const int bands[] = {8000, 48000, 250000, 1000000};
static const int margins[] = {1, 2, 5, 10, 15, 20};
static int target = 2, tol = 2, band = 2, range = 3, limitPP = 100;
static int page, prior, field, dc, dcMin, dcMax;
static bool hadDC, oldDC, run, primed, dirty;
static uint32_t settle, paintMs;
constexpr int EV_EMPTY = -9999999;
static int clamp(int n, int a, int b) {
    return n < a ? a : n > b ? b : n;
}
static void text(Lcd& t, int x, int y, int k, uint16_t c, const char* s) {
    t.setTextSize(k);
    t.setTextColor(c);
    t.setCursor(x, y);
    t.print(s);
}
static int lastHeader = -1;
static void head(Lcd& t, const char* title, const char* status, uint16_t c) {
    int hash = c;
    for (const char* u = status; *u; u++)
        hash = (hash * 31 + uint8_t(*u)) & 65535;
    if (lastHeader == hash)
        return;
    lastHeader = hash;
    t.fillRect(0, 0, 320, 24, TH.bar);
    text(t, 7, 4, 2, TH.barHi, title);
    text(t, 205, 8, 1, c, status);
}
static int meter() {
    const auto& v = Meter::value();
    if (Meter::position() != Meter::POS_V || !v.seq || millis() - v.ms > 1500 || !v.num || v.ol ||
        v.ac != Meter::DC || (strcmp(v.unit, "V") && strcmp(v.unit, "mV")))
        return EV_EMPTY;
    int x = v.n, k = 3 + v.exp - v.dp;
    while (k > 0) {
        x *= 10;
        --k;
    }
    while (k < 0) {
        x /= 10;
        ++k;
    }
    return x;
}
static void volts(char* b, int x) {
    if (x == EV_EMPTY)
        strcpy(b, "-- \302");
    else
        snprintf(b, 18, "%s%d.%03d \302", x < 0 ? "-" : "", magnitude(x) / 1000, magnitude(x) % 1000);
}
static void updateDC() {
    dc = meter();
    if (dc == EV_EMPTY)
        return;
    if (!hadDC) {
        dcMin = dcMax = dc;
        hadDC = true;
    }
    if (dc < dcMin)
        dcMin = dc;
    if (dc > dcMax)
        dcMax = dc;
}
struct Power {
    DSP13::Frame frame;
    uint8_t trace[256];
    Ripple ripple;
    int peak, worst, zoom;
    char cells[11][52];
    uint16_t colors[11];
    bool have;
};
static Power& power() {
    return Work16::region<Power>();
}
static void tune() {
    Acq::pause();
    Acq::onBlock(nullptr);
    Frontend::setCouplingDC(false);
    Frontend::setRange(range);
    Acq::setSampleRate(bands[band]);
    Acq::discard();
    settle = millis();
    primed = false;
    power().have = false;
    power().worst = 0;
    dirty = true;
}
static void trace(Lcd& t, const uint8_t* p, int top, int height) {
    uint16_t col[80];
    for (int i = 0; i < 128; i++) {
        int a = (255 - p[i * 2 + 1]) * (height - 1) / 255, b = (255 - p[i * 2]) * (height - 1) / 255;
        if (i) {
            int prev = (255 - p[i * 2 - 1]) * (height - 1) / 255;
            int low = (255 - p[i * 2 - 2]) * (height - 1) / 255;
            if (a > low)
                a = low;
            if (b < prev)
                b = prev;
        }
        for (int y = 0; y < height; y++)
            col[y] = y >= a && y <= b ? TH.trace : y == height / 2 || i % 16 == 0 ? TH.line : TH.bar;
        t.pushColumn(32 + i * 2, top, height, col);
        t.pushColumn(33 + i * 2, top, height, col);
    }
}
static void autoScale(Power& p) {
    int lo = 255, hi = 0;
    for (uint8_t n : p.trace) {
        if (n < lo)
            lo = n;
        if (n > hi)
            hi = n;
    }
    p.zoom = 1;
    if (p.ripple.clip)
        return;
    while (p.zoom < 16 && (hi - lo) * p.zoom < 104)
        p.zoom *= 2;
    for (auto& n : p.trace)
        n = clamp(127 + (int(n) - (hi + lo) / 2) * p.zoom, 0, 255);
}
static void paintPower(Lcd& t) {
    auto& p = power();
    char b[58], v[20];
    auto cell = [&](int id, int x, int y, int k, int width, uint16_t color, const char* value) {
        if (p.colors[id] == color && !strcmp(p.cells[id], value))
            return;
        p.colors[id] = color;
        snprintf(p.cells[id], 52, "%s", value);
        t.fillRect(x, y, width, k * 8, TH.bg);
        text(t, x, y, k, color, value);
    };
    bool bad = dc != EV_EMPTY && tolerance(dc, rails[target], margins[tol]);
    bool ripple = p.have && p.ripple.pp > limitPP;
    const char* label = !run             ? "\317\300\323\307\300"
                        : dc == EV_EMPTY ? "\315\323\306\305\315 V DC"
                        : !p.have        ? "\307\300\314\305\320"
                        : p.ripple.clip  ? "\317\305\320\305\303\320\323\307\312\300"
                        : bad            ? "\302\315\305 \304\316\317\323\321\312\300"
                        : ripple         ? "\317\323\313\334\321\300\326\310\310"
                                         : "\302 \304\316\317\323\321\312\305";
    head(t, "\317\310\322\300\315\310\305", label,
         !run || dc == EV_EMPTY || !p.have ? TH.mark
         : bad || ripple || p.ripple.clip  ? TH.err
                                           : TH.ok);

    volts(v, dc);
    cell(0, 9, 32, 2, 158, bad ? TH.err : TH.trace, v);
    snprintf(b, sizeof b, "%d \314\302  +/-%d%%", rails[target], margins[tol]);
    cell(1, 9, 57, 1, 158, TH.barHi, b);
    snprintf(b, sizeof b, "\314\310\315 %d   \314\300\312\321 %d \314\302", dcMin, dcMax);
    cell(2, 9, 74, 1, 158, TH.text2, hadDC ? b : "\320\323\327\312\300 \302 V");
    if (p.have && !p.ripple.clip) {
        snprintf(b, sizeof b, "%d \314\302", p.ripple.pp);
        cell(3, 170, 32, 2, 149, ripple ? TH.err : TH.text, b);
        snprintf(b, sizeof b, "\317\310\312-\317\310\312    RMS %d \314\302", p.ripple.rms);
        cell(4, 170, 57, 1, 149, TH.text2, b);
        snprintf(b, sizeof b, "\317\310\312 %d \303\326", p.peak);
        cell(5, 170, 74, 1, 149, TH.text2, p.peak ? b : "\317\310\312 --");
    } else {
        cell(3, 170, 32, 2, 149, TH.mark, "--");
        cell(4, 170, 57, 1, 149, TH.mark,
             p.have ? "\323\302\305\313\310\327\334\322\305 R" : "\331\323\317 X1 / AC");
        cell(5, 170, 74, 1, 149, TH.text2, "");
    }
    snprintf(b, sizeof b, "X%d", p.zoom ? p.zoom : 1);
    cell(10, 4, 120, 1, 27, TH.barHi, b);
    if (p.have)
        trace(t, p.trace, 91, 66);
    else
        t.fillRect(32, 91, 256, 66, TH.bar);

    snprintf(b, sizeof b, "R%d    %lu \303\326/\317\316\313\316\321\300    \317\316\320\316\303 %d \314\302",
             range, (unsigned long)Acq::sampleRate() / 2, limitPP);
    cell(6, 9, 164, 1, 310, TH.text2, b);
    if (dc != EV_EMPTY) {
        int d = int((int64_t(dc - rails[target]) * 1000) / rails[target]);
        snprintf(b, sizeof b, "\316\322\312\313 %s%d.%d%%", d < 0 ? "-" : "+", magnitude(d) / 10,
                 magnitude(d) % 10);
        cell(7, 9, 182, 1, 158, bad ? TH.err : TH.ok, b);
    } else
        cell(7, 9, 182, 1, 158, TH.text2, "");
    snprintf(b, sizeof b, "\314\300\312\321 PP %d \314\302", p.worst);
    cell(8, 170, 182, 1, 149, TH.text2, b);
    static const char* hints[] = {
        "\315\316\314\310\315\300\313 1.8 / 3.3 / 5 / 12 / 24 \302",
        "\304\316\317\323\321\312 \317\316\321\322\316\337\315\315\316\303\316 \315\300\317\320\337\306\305\315\310\337",
        "\317\320\305\304\305\313 \317\323\313\334\321\300\326\310\311  /  \330\300\303 10 \314\302",
        "\317\316\313\316\321\300  /  \304\313\337 50 \303\326 \302\333\301\305\320\310\322\305 4 \312\303\326",
        "\304\310\300\317\300\307\316\315 \331\323\317\300  /  \301\316\313\334\330\305 R - \303\320\323\301\305\305",
        "OK  \321\301\320\316\321\310\322\334 \314\310\315\310\314\323\314 \310 \314\300\312\321\310\314\323\314"};
    cell(9, 9, 205, 1, 310, TH.barHi, hints[field]);
}
static void powerPoll(Lcd& t, int d, bool ok, bool play) {
    auto& p = power();
    if (play) {
        run = !run;
        primed = false;
        dirty = true;
    }
    if (d || ok) {
        dirty = true;
        switch (field) {
        case 0:
            target = ok ? 2 : (target + 5 + d) % 5;
            hadDC = false;
            break;
        case 1:
            tol = ok ? 2 : (tol + 6 + d) % 6;
            break;
        case 2:
            limitPP = ok ? 100 : clamp(limitPP + 10 * d, 10, 2000);
            break;
        case 3:
            band = ok ? 2 : (band + 4 + d) % 4;
            tune();
            break;
        case 4:
            range = ok ? 3 : clamp(range + d, 0, 7);
            tune();
            break;
        case 5:
            hadDC = false;
            p.worst = 0;
            break;
        }
    }
    if (run && millis() - settle >= 180) {
        if (!primed && millis() - paintMs >= 66) {
            Acq::discard();
            primed = true;
        } else if (primed) {
            uint16_t n;
            bool over;
            auto s = Acq::readyHalf(n, over);
            if (s && !over && n == 1024 && Acq::halfIntact()) {
                primed = false;
                updateDC();
                p.ripple.read(s, Frontend::countsPerVolt());
                p.have = true;
                envelope(s, p.trace);
                autoScale(p);
                p.peak = 0;
                if (!p.ripple.clip) {
                    if (p.ripple.pp > p.worst)
                        p.worst = p.ripple.pp;
                    if (p.ripple.pp >= mv(48, Frontend::countsPerVolt())) {
                        p.frame.transform(s);
                        if (p.frame.db > -55)
                            p.peak = int(p.frame.bin * Acq::sampleRate() / 1024 + .5f);
                    }
                }
                dirty = true;
            }
        }
    }
    if (dirty) {
        paintMs = millis();
        dirty = false;
        paintPower(t);
    }
}

// Recorder log is persistent across app switches, not across power cycles.
struct Shot {
    uint32_t id;
    uint8_t pairs[256];
};
static Ring history;
static Shot shots[8];
static int mode, margin = 3, recRange = 6, age;
static bool detail, confirm, oldInv;
static uint32_t confirmMs, windowMs;
struct Capture {
    Window block;
    uint16_t last[1024];
    uint8_t pairs[256];
    bool state, have, held, fresh;
    Reference ref;
    Debounce supply, signal;
    int currentFreq, currentPP, currentDuty;
    uint32_t lastRx, bytes, frames, drops, sinceRise, late;
    bool hadRx;
};
static Capture& rec() {
    return Work16::region<Capture>();
}
static int threshold;
static const char* names[] = {"\321\322\300\320\322",
                              "\317\320\316\321\300\304\312\300",
                              "\317\320\305\302\333\330\305\315\310\305",
                              "\317\310\322\300\315\310\305 \302 \315\316\320\314\305",
                              "\315\305\322 V DC",
                              "\315\305\322 \321\310\303\315\300\313\300",
                              "\321\310\303\315\300\313 \305\321\322\334",
                              "\327\300\321\322\316\322\300",
                              "\320\300\307\314\300\325",
                              "\307\300\317\316\313\315\305\315\310\305",
                              "\316\330\310\301\312\310 UART",
                              "\317\320\316\317\323\321\312 \300\326\317",
                              "\317\305\320\305\303\320\323\307\312\300",
                              "\321\310\303\315\300\313 \302 \315\316\320\314\305",
                              "\304\313\310\315\315\333\311 \317\305\320\310\316\304"};
static const char* modes[] = {"\310\314\317\323\313\334\321\333", "UART 115200", "UART 9600"};
static void record(int kind, int value) {
    history.add(millis(), kind, value, dc, mode, recRange);
    const Event& e = history.at(0);
    auto& shot = shots[e.id % 8];
    shot.id = 0;
    if (rec().fresh) {
        memcpy(shot.pairs, rec().pairs, 256);
        shot.id = e.id;
    }
    age = 0;
    dirty = true;
}
// No LCD, floating point, allocation or serial I/O in this DMA callback.
static void collect(const uint16_t* p, uint16_t n, bool over) {
    if (n != 1024)
        return;
    auto& c = rec();
    auto& a = c.block;
    if (over) {
        a.missed++;
        c.sinceRise = 0;
    }
    bool keep = false;
    if (mode) {
        Rs232::feed(p, n, Acq::sampleRate(), Acq::lastLo(), Acq::lastHi());
        auto st = Rs232::stats();
        uint32_t errors = st.framingErrors + st.parityErrors;
        keep = errors != c.frames;
        a.errors += errors - c.frames;
        c.frames = errors;
        a.n += n;
    } else {
        int before = a.hi - a.lo;
        a.add(p, n, threshold, 48, c.state, c.sinceRise);
        keep = (a.hi - a.lo > before && (a.hi >= 4064 || a.lo <= 16)) || (c.late && a.maxGap > c.late);
    }
    if (!c.held) {
        memcpy(c.last, p, sizeof c.last);
        c.have = true;
        c.held = keep;
    }
}
static void pauseCapture() {
    Acq::pause();
    Acq::onBlock(nullptr);
    Acq::discard();
    run = false;
}
static void arm() {
    pauseCapture();
    auto& c = rec();
    memset(&c, 0, sizeof c);
    c.block.clear();
    c.signal.current = EV_STABLE;
    c.supply.current = EV_NORMAL;
    Frontend::setRange(recRange);
    Frontend::setCouplingDC(true);
    threshold = Frontend::zeroCounts() + Frontend::countsPerVolt();
    Acq::setSampleRate(mode == 1 ? 1250000 : mode == 2 ? 100000 : 250000);
    if (mode) {
        while (Rs232::read() >= 0) {
        }
        Rs232::setInverted(false);
        Rs232::setFixedBaud(mode == 1 ? 115200 : 9600);
        Rs232::setFixedFrame(8, 'N', 1);
        Rs232::setBreaks(false);
        Rs232::reset();
        Rs232::clearCounts();
        Rs232::setThreshold(threshold);
    }
    hadDC = false;
    updateDC();
    settle = millis();
    windowMs = settle;
    primed = false;
    detail = false;
    run = true;
    record(EV_START, rails[target]);
}
static void snapshot() {
    auto& c = rec();
    Acq::pause();
    Window w = c.block;
    c.block.clear();
    bool have = c.have;
    if (have)
        envelope(c.last, c.pairs);
    c.held = c.have = false;
    auto st = Rs232::stats();
    Acq::resume();
    c.fresh = have;
    updateDC();

    int v = dc == EV_EMPTY ? EV_VLOST : tolerance(dc, rails[target], margins[tol]);
    if (v != EV_VLOST)
        v = v < 0 ? EV_LOW : v > 0 ? EV_HIGH : EV_NORMAL;
    if (v != EV_VLOST || hadDC) {
        if (c.supply.change(v, v == EV_VLOST ? 3 : 2))
            record(v, dc);
    }
    if (w.missed) {
        c.drops += w.missed;
        record(EV_OVERRUN, w.missed);
    }
    if (!w.n)
        return;
    if (mode) {
        if (w.errors)
            record(EV_FRAME, w.errors);
        if (st.bytes != c.bytes) {
            c.bytes = st.bytes;
            c.lastRx = millis();
            c.hadRx = true;
            if (c.signal.current == EV_SILENT) {
                c.signal.current = EV_STABLE;
                record(EV_BACK, 0);
            }
        } else if (c.hadRx && millis() - c.lastRx > 1000 && c.signal.current != EV_SILENT) {
            c.signal.current = EV_SILENT;
            record(EV_SILENT, 0);
        }
        return;
    }
    c.currentFreq = w.hz(Acq::sampleRate());
    c.currentDuty = w.duty();
    c.currentPP = mv(w.hi - w.lo, Frontend::countsPerVolt());
    bool clipped = w.lo <= 16 || w.hi >= 4064;
    if (w.missed)
        return;
    if (!c.ref.hz && !clipped && w.rises >= 4 && c.currentPP >= 150 && c.currentFreq <= 25000) {
        c.ref = {c.currentFreq, c.currentPP, c.currentDuty};
        c.late = Acq::sampleRate() * 16u / (10u * c.ref.hz);
        record(EV_BACK, c.ref.hz);
    }
    int issue = clipped     ? EV_CLIP
                : !c.ref.hz ? EV_STABLE
                            : c.ref.compare(c.currentFreq, c.currentPP, c.currentDuty, margins[margin]);
    if (c.late && w.maxGap > c.late && issue == EV_STABLE && c.signal.current == EV_STABLE)
        record(EV_GAP, w.maxGap * 4);
    if (c.signal.change(issue, issue == EV_CLIP || issue == EV_SILENT ? 1 : 2)) {
        record(issue, issue == EV_AMP ? c.currentPP : issue == EV_DUTY ? c.currentDuty : c.currentFreq);
    }
}
static void eventText(char* b, const Event& e) {
    unsigned long sec = e.stamp / 1000;
    char v[24] = "";
    switch (e.kind) {
    case EV_START:
    case EV_LOW:
    case EV_HIGH:
    case EV_NORMAL:
    case EV_AMP:
        snprintf(v, sizeof v, "%ld \314\302", long(e.value));
        break;
    case EV_FREQ:
    case EV_BACK:
        if (!e.mode)
            snprintf(v, sizeof v, "%ld \303\326", long(e.value));
        break;
    case EV_DUTY:
        snprintf(v, sizeof v, "%ld.%ld%%", long(e.value / 10), long(e.value % 10));
        break;
    case EV_GAP:
        snprintf(v, sizeof v, "%ld \314\312\321", long(e.value));
        break;
    case EV_FRAME:
    case EV_OVERRUN:
        snprintf(v, sizeof v, "%ld", long(e.value));
        break;
    }
    snprintf(b, 64, "%02lu:%02lu:%02lu   %s  %s", sec / 3600, sec / 60 % 60, sec % 60, names[e.kind], v);
}
static unsigned listId;
static bool wasRecording;
static void paintRec(Lcd& t) {
    auto& c = rec();
    char b[64], v[20];
    head(t, "\321\316\301\333\322\310\337",
         run            ? "\307\300\317\310\321\334"
         : history.used ? "\317\320\316\321\314\316\322\320"
                        : "RUN \321\322\300\320\322",
         run ? TH.ok : TH.mark);
    bool same = run && wasRecording && history.total == listId;
    wasRecording = run;
    listId = history.total;
    t.fillRect(0, 25, 320, same ? 40 : 199, TH.bg);
    if (detail && history.used) {
        auto& e = history.at(age);
        auto& snap = shots[e.id % 8];
        eventText(b, e);
        text(t, 9, 34, 1, TH.mark, b);
        volts(v, e.dc);
        snprintf(b, sizeof b, "#%lu   %s   R%d   %s", (unsigned long)e.id, modes[e.mode], e.range, v);
        text(t, 9, 52, 1, TH.text, b);
        if (snap.id == e.id) {
            trace(t, snap.pairs, 75, 80);
            text(t, 15, 166, 1, TH.text2,
                 e.mode == 1   ? "\301\313\316\312 819 \314\312\321"
                 : e.mode == 2 ? "\301\313\316\312 10.24 \314\321"
                               : "\301\313\316\312 4.096 \314\321");
            text(
                t, 15, 181, 1, TH.text2,
                "\321\315\310\314\316\312 \316\312\315\300 / \301\305\307 \321\310\315\325\320\316\315\310\307\300\326\310\310");
        } else
            text(t, 15, 107, 1, TH.text2,
                 "\321\315\310\314\316\312 \315\305\304\316\321\322\323\317\305\315");
        text(
            t, 10, 206, 1, TH.barHi,
            "<> \321\316\301\333\322\310\305    OK \321\317\310\321\316\312    RUN \307\300\317\310\321\334");
        return;
    }
    volts(v, dc);
    snprintf(b, sizeof b, "%s   R%d   %s   %u/32", modes[mode], recRange, v, history.used);
    text(t, 8, 33, 1, TH.trace, b);
    if (mode)
        snprintf(b, sizeof b,
                 "\301\300\311\322 %lu   \316\330\310\301\312\310 %lu   \317\316\322\305\320\310 %lu",
                 (unsigned long)c.bytes, (unsigned long)c.frames, (unsigned long)c.drops);
    else if (c.ref.hz)
        snprintf(b, sizeof b, "%d \303\326   %d \314\302   %d%%    \335\322\300\313\316\315 %d \303\326",
                 c.currentFreq, c.currentPP, c.currentDuty / 10, c.ref.hz);
    else
        strcpy(b, "\306\304\323 \310\314\317\323\313\334\321\333 / \317\316\320\316\303 1 \302");
    text(t, 8, 49, 1, TH.text, b);
    if (same)
        return;
    snprintf(b, sizeof b, "\326\305\313\334 %d \314\302 +/-%d%%    \321\310\303\315\300\313 %d%%",
             rails[target], margins[tol], margins[margin]);
    text(t, 8, 65, 1, TH.text2, b);
    for (unsigned i = 0; i < 5 && i < history.used; i++) {
        unsigned j = (age / 5) * 5 + i;
        if (j >= history.used)
            break;
        auto& e = history.at(j);
        eventText(b, e);
        t.fillRoundRect(6, 81 + 23 * i, 308, 20, 4, j == unsigned(age) ? TH.sel : TH.bar);
        text(t, 13, 87 + 23 * i, 1, j == unsigned(age) ? TH.selText : TH.barText, b);
    }
    if (!history.used) {
        text(t, 14, 103, 1, TH.mark,
             "V DC / \317\310\322\300\315\310\305    \331\323\317 X1 / \321\310\303\315\300\313");
        text(t, 14, 125, 1, TH.text2,
             "RUN \315\300\327\300\322\334   \320\305\306\310\314 \302 \317\323\315\312\322\305 2");
        text(
            t, 14, 147, 1, TH.text2,
            "\317\300\314\337\322\334 \304\316 \302\333\312\313\336\327\305\315\310\337 \317\320\310\301\316\320\300");
    }
    text(
        t, 9, 206, 1, TH.mark,
        confirm ? "\305\331\305 OK \304\313\337 \316\327\310\321\322\312\310"
        : run
            ? "RUN \317\300\323\307\300 / \315\300\321\322\320\316\311\312\310 \302 \317\300\323\307\305"
            : "<> \315\300\321\322\320\316\311\312\300    RUN \315\316\302\300\337 \307\300\317\310\321\334");
}
static void recorderPoll(Lcd& t, int d, bool ok, bool play) {
    if (confirm && (millis() - confirmMs > 3000 || field != 6 || play)) {
        confirm = false;
        dirty = true;
    }
    if (play) {
        if (run)
            pauseCapture();
        else
            arm();
        dirty = true;
    }
    if (!run && (d || ok)) {
        dirty = true;
        if (detail || field == 0) {
            if (history.used) {
                age = clamp(age - d, 0, history.used - 1);
                if (ok)
                    detail = !detail;
            }
        } else
            switch (field) {
            case 1:
                mode = ok ? 0 : (mode + 3 + d) % 3;
                break;
            case 2:
                target = ok ? 2 : (target + 5 + d) % 5;
                break;
            case 3:
                tol = ok ? 2 : (tol + 6 + d) % 6;
                break;
            case 4:
                margin = ok ? 3 : (margin + 6 + d) % 6;
                break;
            case 5:
                recRange = ok ? 6 : clamp(recRange + d, 5, 8);
                break;
            case 6:
                if (ok) {
                    if (confirm) {
                        history = {};
                        memset(shots, 0, sizeof shots);
                        age = 0;
                        confirm = false;
                    } else {
                        confirm = true;
                        confirmMs = millis();
                    }
                }
                break;
            }
    }
    if (run) {
        if (!primed && millis() - settle >= 120) {
            Acq::discard();
            Acq::onBlock(collect);
            primed = true;
            windowMs = millis();
        }
        if (primed && !Acq::interruptDriven()) {
            uint16_t n;
            bool over;
            auto p = Acq::readyHalf(n, over);
            if (p && Acq::halfIntact())
                collect(p, n, over);
        }
        if (mode)
            for (unsigned i = 0; i < 1024 && Rs232::read() >= 0; i++) {
            }
        if (primed && millis() - windowMs >= 125) {
            windowMs = millis();
            snapshot();
        }
        if (millis() - paintMs >= 250)
            dirty = true;
    }
    if (dirty) {
        paintMs = millis();
        dirty = false;
        paintRec(t);
    }
}
bool recording() {
    return page == 29 && run;
}
void enter(Lcd& t, int id) {
    wasRecording = false;
    lastHeader = -1;
    page = id;
    prior = Frontend::range();
    oldDC = Frontend::couplingDC();
    oldInv = Rs232::inverted();
    Link::liveScreen(true);
    Meter::begin();
    pauseCapture();
    field = 0;
    dc = EV_EMPTY;
    hadDC = detail = confirm = false;
    dirty = true;
    age = 0;
    t.fillScreen(TH.bg);
    t.setTextWrap(false);
    Keys::sync();
    if (page == 28) {
        memset(&power(), 0, sizeof(Power));
        run = true;
        tune();
    } else {
        memset(&rec(), 0, sizeof(Capture));
        detail = id == 31 && history.used;
        page = 29;
    }
}
void poll(Lcd& t) {
    if (field != RX::selection()) {
        field = RX::selection();
        if (page == 29)
            detail = false;
        dirty = true;
    }
    int d = int(Keys::hit(Keys::RIGHT)) - int(Keys::hit(Keys::LEFT));
    bool ok = Keys::hit(Keys::OK), play = Keys::hit(Keys::RUN);
    if (page == 28)
        powerPoll(t, d, ok, play);
    else
        recorderPoll(t, d, ok, play);
}
void leave() {
    pauseCapture();
    Meter::end();
    Rs232::setInverted(oldInv);
    Frontend::setRange(prior);
    Frontend::setCouplingDC(oldDC);
    Link::liveScreen(false);
    page = 0;
}
void restorePC(Lcd& t) {
    lastHeader = -1;
    wasRecording = false;
    dirty = true;
    if (page == 28) {
        memset(power().cells, 0, sizeof(power().cells));
        paintPower(t);
    } else
        paintRec(t);
}
void reportPC() {
    char b[240];
    if (page == 28) {
        auto& v = power();
        snprintf(
            b, sizeof b,
            "{\"t\":\"panel\",\"mode\":\"power\",\"run\":%d,\"dc\":%d,\"pp\":%d,\"rms\":%d,\"limit\":%d,\"target\":%d,\"tol\":%d,\"clip\":%d}",
            run, meter(), v.have ? v.ripple.pp : -1, v.have ? v.ripple.rms : -1, limitPP, rails[target],
            margins[tol], v.have && v.ripple.clip);
    } else {
        Event e{};
        if (history.used)
            e = history.at(0);
        snprintf(
            b, sizeof b,
            "{\"t\":\"panel\",\"mode\":\"events\",\"run\":%d,\"count\":%u,\"kind\":%d,\"value\":%ld,\"stamp\":%lu,\"dc\":%d}",
            run, history.total, e.kind, long(e.value), (unsigned long)e.stamp, meter());
    }
    Link::send(b);
}
} // namespace Diagnostics
