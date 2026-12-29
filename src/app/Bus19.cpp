#include <Arduino.h>
#include "Lcd.h"
#include "Keys.h"
#include "Theme.h"
#include "Acquire.h"
#include "Frontend.h"
#include "Link.h"
#include "Work16.h"
#include "Decode19.h"

namespace RX {
int selection();
}
namespace Bus19 {
using namespace Decode19;
static Log& history = Work16::region<Log>();
static_assert(sizeof(Log) <= 3072, "history overlaps DMA");
static uint8_t* const buffer = (uint8_t*)0x20010C00u;
static const uint32_t canRates[] = {10000,  20000,  33333,  50000,  83333,  100000,
                                    125000, 250000, 500000, 800000, 1000000};
static const uint32_t baudRates[] = {1200,   2400,   4800,   9600,   19200,  38400,  57600,
                                     115200, 230400, 250000, 420000, 460800, 921600, 1000000};
static const uint32_t preset[] = {500000, 19200, 115200, 9600, 4800, 31250, 100000, 420000, 115200, 250000};
static Mode mode;
static unsigned speed, range, prior, age, length;
static bool scan, locked, inverted, paused, capturing, oldDC, dirty;
static uint32_t rate, lastDraw, armed, settling, lastValid;
static Status status;
static int selection;
static uint32_t baud() {
    if (mode == Can)
        return canRates[speed];
    if (mode == Lin || mode == Uart || mode == Modbus || mode == Nmea)
        return baudRates[speed];
    return mode <= Dmx ? preset[mode] : 0;
}
static uint32_t target() {
    if (mode == Ws2812)
        return 12000000;
    if (mode == Nec || mode == Sony)
        return 160000;
    if (mode == OneWire)
        return 2000000;
    if (mode == Dht11 || mode == Dht22 || mode == Pwm)
        return 1000000;
    return baud() * (mode == Can ? 12 : 8);
}
static void halt() {
    TIM4->CR1 &= ~TIM_CR1_CEN;
    DMA1_Channel7->CCR &= ~DMA_CCR_EN;
    DMA1->IFCR = DMA_IFCR_CGIF7;
    capturing = false;
}
static void arm() {
    halt();
    DMA1_Channel7->CMAR = (uint32_t)buffer;
    DMA1_Channel7->CNDTR = length;
    DMA1_Channel7->CCR = DMA_CCR_MINC | DMA_CCR_PL_0 | DMA_CCR_PL_1 | DMA_CCR_EN;
    TIM4->CNT = 0;
    TIM4->CR1 |= TIM_CR1_CEN;
    armed = millis();
    capturing = true;
}
static void reset() {
    halt();
    history.clear();
    age = 0;
    status = Flat;
    dirty = true;
    Frontend::setRange(range);
    Acq::setSampleRate(target());
    rate = Acq::sampleRate();
    settling = millis() + 45;
}
static void selectMode(Mode m) {
    scan = m == Can;
    locked = false;
    mode = m;
    speed = mode == Can ? 8 : mode == Lin ? 4 : mode == Nmea ? 2 : mode == Modbus ? 3 : 7;
    inverted = mode == Sbus;
    range = mode == Lin ? 8 : 7;
    reset();
}
static void label(Lcd& t, int x, int y, int k, uint16_t color, const char* s) {
    t.setTextColor(color);
    t.setTextSize(k);
    t.setCursor(x, y);
    t.print(s);
}
static void hex(const Record& r, char* dst) {
    *dst = 0;
    for (int k = 0; k < r.len; k++)
        dst += sprintf(dst, "%02X ", r.bytes[k]);
}
static void sendLatest(uint32_t before) {
    if (before == history.count || Link::room() < 420)
        return;
    const Record& r = history.at(0);
    char data[26], buf[260];
    hex(r, data);
    // Keep strings inside a compact JSON line even for arbitrary UART bytes.
    char info[50];
    strcpy(info, r.detail);
    for (char* p = info; *p; p++)
        if (*p == '"' || *p == '\\')
            *p = '.';
    char title[27];
    strcpy(title, r.title);
    for (char* p = title; *p; p++)
        if (*p == '"' || *p == '\\')
            *p = '.';
    snprintf(
        buf, sizeof buf,
        "{\"t\":\"frame\",\"src\":\"bus19\",\"proto\":\"%s\",\"baud\":%lu,\"count\":%lu,\"title\":\"%s\",\"info\":\"%s\",\"hex\":\"%s\"}",
        names[mode], (unsigned long)baud(), (unsigned long)history.count, title, info, data);
    Link::send(buf);
}
static void draw(Lcd& t) {
    char b[80];
    t.fillRect(0, 0, 320, 224, TH.bg);
    t.fillRect(0, 0, 320, 24, TH.bar);
    label(t, 8, 5, 2, TH.barHi, names[mode]);
    label(t, 243, 9, 1, paused ? TH.mark : TH.ok, paused ? "\317\300\323\307\300" : "\317\320\310\305\314");
    const char* pol = mode == Can ? (inverted ? "CAN-H" : "CAN-L / RX")
                                  : (inverted ? "\310\315\302" : "\317\320\337\314\316\311");
    if (baud())
        snprintf(b, sizeof b, "%s%lu    %s    R%u   DC", scan ? (locked ? "LOCK " : "AUTO ") : "",
                 (unsigned long)baud(), pol, range);
    else
        snprintf(b, sizeof b, "%lu \303\326    %s    R%u   DC", (unsigned long)rate, pol, range);
    label(t, 9, 33, 1, TH.text2, b);
    t.fillRoundRect(6, 51, 308, 80, 5, TH.bar);
    if (history.count) {
        const Record& r = history.at(age);
        label(t, 12, 58, 2, TH.trace, r.title);
        label(t, 12, 83, 1, TH.barText, r.detail);
        hex(r, b);
        label(t, 12, 102, 2, TH.text, b);
    } else {
        label(t, 13, 64, 2, TH.mark, "\315\305\322 \312\300\304\320\316\302");
        label(
            t, 13, 94, 1, TH.barText,
            mode == Can
                ? "CAN-H \310\313\310 CAN-L / RX  +  \321\312\316\320\316\321\322\334"
                : "\317\320\316\302\305\320\334\322\305 \322\310\317 \321\310\303\315\300\313\300 \310 \317\316\313\337\320\315\316\321\322\334");
        label(
            t, 13, 111, 1, TH.text2,
            "\302\325\316\304 \316\321\326\310\313\313\316\303\320\300\324\300 X1   /   \316\322\312\313\336\327\310\322\305 OUT");
    }
    snprintf(b, sizeof b, "#%lu / %lu    \316\330\310\301\312\310 %lu", (unsigned long)(history.count - age),
             (unsigned long)history.count, (unsigned long)history.errors);
    label(t, 9, 140, 1, TH.text, b);
    const char* hint =
        history.count && !paused && millis() - lastValid > 1600
            ? "\315\305\322 \315\316\302\333\325 \312\300\304\320\316\302"
        : status == Flat ? "\315\305\322 \317\305\320\305\317\300\304\300"
        : status == Clipped
            ? "\317\305\320\305\303\320\323\307\312\300 / \323\302\305\313\310\327\334\322\305 R"
        : status == Slow ? "\315\305\322 \302\333\301\316\320\312\310"
        : paused         ? "\317\320\316\321\314\316\322\320 \310\321\322\316\320\310\310"
                         : "\305\321\322\334 \321\310\303\315\300\313";
    label(t, 9, 159, 1, status == Good ? TH.ok : TH.mark, hint);
    snprintf(b, sizeof b, "%lu \303\326   %u \322\316\327\305\312   %lu \314\321", (unsigned long)rate,
             length, (unsigned long)(length * 1000u / rate));
    label(t, 9, 178, 1, TH.text2, b);
    label(t, 9, 201, 1, TH.text2,
          "RUN \317\300\323\307\300   OK \321\301\320\316\321 \317\316\313\337   MODE \314\305\315\336");
    lastDraw = millis();
    dirty = false;
}
void enter(Lcd& t, int page) {
    prior = Frontend::range();
    oldDC = Frontend::couplingDC();
    Acq::pause();
    Acq::onBlock(nullptr);
    Link::liveScreen(true);
    Frontend::setCouplingDC(true);
    paused = false;
    selection = -1;
    length = (*(volatile uint8_t*)0x1FFFF810u & 1u) ? 21504 : 64000;
    selectMode(page == 32 ? Can : Lin);
    t.setTextWrap(false);
    draw(t);
    Keys::sync();
}
void leave() {
    halt();
    Link::liveScreen(false);
    Frontend::setRange(prior);
    Frontend::setCouplingDC(oldDC);
    Acq::begin(250000);
}
void poll(Lcd& t) {
    int field = RX::selection();
    if (field != selection) {
        selection = field;
        dirty = true;
    }
    int d = int(Keys::hit(Keys::RIGHT)) - int(Keys::hit(Keys::LEFT));
    bool ok = Keys::hit(Keys::OK);
    if (Keys::hit(Keys::RUN)) {
        paused = !paused;
        halt();
        age = 0;
        dirty = true;
    }
    if (d || ok) {
        if (field == 0)
            selectMode(ok ? Can : Mode((int(mode) + d + Modes) % Modes));
        if (field == 1) {
            if (mode <= Nmea) {
                scan = (mode == Can && ok);
                locked = false;
                int n = mode == Can ? 11 : 14;
                speed = ok ? (mode == Can      ? 8
                              : mode == Lin    ? 4
                              : mode == Nmea   ? 2
                              : mode == Modbus ? 3
                                               : 7)
                           : (int(speed) + n + d) % n;
                reset();
            }
        }
        if (field == 2) {
            scan = false;
            locked = false;
            inverted = ok ? mode == Sbus : !inverted;
            reset();
        }
        if (field == 3) {
            range = ok ? (mode == Lin ? 8 : 7) : unsigned(constrain(int(range) + d, 5, 9));
            reset();
        }
        if (field == 4 && history.count) {
            paused = true;
            halt();
            int last = history.count >= 32 ? 31 : int(history.count) - 1;
            age = ok ? 0 : unsigned(constrain(int(age) - d, 0, last));
        }
        if (field == 5 && ok) {
            locked = false;
            reset();
        }
        dirty = true;
    }
    uint32_t now = millis();
    if (!paused) {
        if (capturing && (DMA1->ISR & DMA_ISR_TCIF7)) {
            halt();
            __DMB();
            uint32_t before = history.count;
            status = decode(mode, buffer + 8, length - 8, rate, baud(), inverted, history);
            if (scan && !locked) {
                if (status == Good && history.count == before) {
                    for (unsigned i = 8; i < length; i++)
                        buffer[i] ^= 1;
                    Trace trace{buffer + 8, int(length) - 8, rate};
                    trace.can(baud(), history);
                    if (history.count != before)
                        inverted = !inverted;
                }
                if (history.count != before) {
                    locked = true;
                    dirty = true;
                } else {
                    // A candidate at the wrong speed is not an error on the bus.
                    history.errors = 0;
                    speed = (speed + 1) % 11;
                    Acq::setSampleRate(target());
                    rate = Acq::sampleRate();
                }
            }
            arm();
            if (history.count != before)
                lastValid = millis();
            sendLatest(before);
        } else if (capturing && now - armed > 200 + length * 1000u / rate) {
            halt();
            status = Slow;
        } else if (!capturing && (int32_t)(now - settling) >= 0)
            arm();
    }
    if (dirty || (!paused && now - lastDraw >= 180))
        draw(t);
}
void restorePC(Lcd& t) {
    dirty = true;
    draw(t);
}
} // namespace Bus19
