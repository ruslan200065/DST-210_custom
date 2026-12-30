#include <Arduino.h>
#include "SetApp.h"
#include "Theme.h"
#include "Keys.h"
#include "Config.h"
#include "Export.h"
#include "CalOut.h"
#include "Gen.h"
#include "Link.h"

namespace Settings {

#ifdef NO_USB_SENDER
// Export and Block are the USB Sender's: left out with it (kept in the saved
// record all the same, which stays as in the other builds).
// The calibration output has its row here only: with Export and Block there
// are seven rows already, all that fit above the note. Only where its pin is
// known (CAL_OUT): on the DST-210 PA3, the DSO-510's output, holds the power.
#ifdef CAL_OUT
enum { ROW_THEME, ROW_AUTOOFF, ROW_HANDS, ROW_START, ROW_CAL, ROW_GEN, ROW_BUFFER, NROW };
static const char* const LABEL[NROW] = {"\322\305\314\300",
                                        "\300\302\322\316\302\333\312\313",
                                        "\300\302\322\316\317\316\310\321\312",
                                        "\317\320\310 \317\323\321\312\305",
                                        "Cal out",
                                        "\303\305\315\305\320\300\322\316\320",
                                        "\301\323\324\305\320"};
#elif defined(LINK_UART3)
// With the Wi-Fi bridge (apre-c3): its radio on or off.
enum { ROW_THEME, ROW_AUTOOFF, ROW_HANDS, ROW_START, ROW_WIFI, ROW_GEN, ROW_BUFFER, NROW };
static const char* const LABEL[NROW] = {"\322\305\314\300",
                                        "\300\302\322\316\302\333\312\313",
                                        "\300\302\322\316\317\316\310\321\312",
                                        "\317\320\310 \317\323\321\312\305",
                                        "Wi-Fi",
                                        "\303\305\315\305\320\300\322\316\320",
                                        "\301\323\324\305\320"};
#else
enum { ROW_THEME, ROW_AUTOOFF, ROW_HANDS, ROW_START, ROW_GEN, ROW_BUFFER, NROW };
static const char* const LABEL[NROW] = {"\322\305\314\300",
                                        "\300\302\322\316\302\333\312\313",
                                        "\300\302\322\316\317\316\310\321\312",
                                        "\317\320\310 \317\323\321\312\305",
                                        "\303\305\315\305\320\300\322\316\320",
                                        "\301\323\324\305\320"};
#endif
#define HAS_GEN_ROW
#else
enum { ROW_THEME, ROW_FORMAT, ROW_BLOCK, ROW_AUTOOFF, ROW_HANDS, ROW_START, ROW_BUFFER, NROW };
static const char* const LABEL[NROW] = {"\322\305\314\300",
                                        "Export",
                                        "Block",
                                        "\300\302\322\316\302\333\312\313",
                                        "\300\302\322\316\317\316\310\321\312",
                                        "\317\320\310 \317\323\321\312\305",
                                        "\301\323\324\305\320"};
#endif
static uint8_t g_row = 0;
static int g_len = 0; // what the buffer holds
static bool pending = false;
static bool g_erased = false;

#define ROW_X 8
#define ROW_Y 32
#define ROW_H 21 // seven rows above the note
#define ROW_W 304
#define VALUE_X                                                                                              \
    134 // after "\300\302\322\316\317\316\310\321\312", 9 characters of 12 from x 14; "triangle 1 kHz" to x 302
#define NOTE_Y 168

static void printHex(Lcd& tft, uint32_t v, uint8_t digits) {
    while (digits--)
        tft.print((char)"0123456789ABCDEF"[(v >> (digits * 4)) & 0xF]);
}

static void drawRow(Lcd& tft, uint8_t r) {
    int16_t y = (int16_t)(ROW_Y + r * ROW_H);
    bool on = (r == g_row);
    uint16_t bg = on ? TH.sel : TH.bar;

    tft.fillRoundRect(ROW_X, y, ROW_W, ROW_H - 2, 4, bg);
    tft.setTextSize(2);
    tft.setTextColor(on ? TH.selText : TH.barText, bg);
    tft.setCursor(ROW_X + 6, y + 2);
    tft.print(LABEL[r]);

    tft.setTextColor(on ? TH.selText : TH.barHi, bg);
    tft.setCursor(VALUE_X, y + 2);
    switch (r) {
    case ROW_THEME: {
        static const char* const names[] = {"\317\316\313\337\320\315\300\337",
                                            "\321\302\305\322\313\300\337",
                                            "\301\323\314\300\303\300",
                                            "\315\316\327\315\300\337",
                                            "\324\316\321\324\316\320",
                                            "\315\305\301\316",
                                            "\300\317\305\313\334\321\310\315",
                                            "\307\316\313\316\322\316",
                                            "\325\335\313\313\316\323\310\315",
                                            "\307\310\314\300",
                                            "\314\316\325",
                                            "\317\320\310\301\316\320",
                                            "\300\302\320\316\320\300",
                                            "\304\305\315\334",
                                            "\310\320\310\321"};
        tft.print(Theme::idx < sizeof(names) / sizeof(names[0]) ? names[Theme::idx] : TH.name);
        break;
    }
#ifndef NO_USB_SENDER
    case ROW_FORMAT:
        tft.print(Export::name(Config::format));
        break;
    case ROW_BLOCK:
        if (Config::blockSize()) {
            tft.print(Config::blockSize());
            tft.print(" \301\300\311\322");
        } else
            tft.print("all in one");
        break;
#endif
    case ROW_AUTOOFF:
        tft.print(Config::autoOffName(Config::autoOff));
        break;
    case ROW_HANDS:
        tft.print(Config::handsOff ? "\302\312\313" : "\302\333\312\313");
        break;
    case ROW_START:
        tft.print(Config::startupName(Config::startup));
        break;
#ifdef CAL_OUT
    case ROW_CAL:
        tft.print(Config::calOutName(Config::calOut));
        break;
#endif
#ifdef LINK_UART3
    case ROW_WIFI:
        tft.print(Config::wifi ? "\302\312\313" : "\302\333\312\313");
        break;
#endif
#ifdef HAS_GEN_ROW
    case ROW_GEN:
        tft.print(Config::genOutName(Config::genOut));
        break;
#endif
    case ROW_BUFFER:
        tft.print(g_len);
        tft.print(" \301\300\311\322");
        break;
    }
}

// What the setting under the bar means, in a line or two.
static void drawNote(Lcd& tft) {
    tft.fillRect(0, NOTE_Y, 320, 44, TH.bg);
    tft.setTextSize(1);
    tft.setTextColor(TH.text2, TH.bg);
    tft.setCursor(ROW_X + 6, NOTE_Y);
    switch (g_row) {
    case ROW_THEME: {
        char title[42];
        snprintf(
            title, sizeof title,
            "\317\300\313\310\322\320\300 %02u/%02u     <> \321\314\305\315\310\322\334 \322\305\314\323",
            unsigned(Theme::idx + 1), unsigned(Theme::count()));
        tft.print(title);
        // Show the actual signal colors and six card accents at once.
        tft.fillRoundRect(14, NOTE_Y + 13, 144, 25, 4, TH.bar);
        for (uint8_t k = 0; k < 6; k++)
            tft.fillRoundRect(18 + 23 * k, NOTE_Y + 17, 20, 17, 3, Theme::accent(k));
        int y = NOTE_Y + 26;
        tft.drawFastHLine(168, y, 127, TH.line);
        static const int8_t samples[] = {0, 0, -1, -5, -9, -9, -5, 0, 5, 9, 9, 5, 0, -5, -9, -9, -5, 0, 0};
        for (int i = 1; i < 19; ++i)
            tft.drawLine(168 + (i - 1) * 7, y + samples[i - 1], 168 + i * 7, y + samples[i], TH.trace);
        tft.drawFastVLine(224, y - 10, 21, TH.mark);
        tft.fillCircle(288, y - 8, 3, TH.ok);
        tft.fillCircle(302, y - 8, 3, TH.err);
        break;
    }
#ifndef NO_USB_SENDER
    case ROW_FORMAT:
        if (Config::format == Export::RAW)
            tft.print("the bytes as they are, nothing added");
        else
            tft.print("offset, hex and text, 16 bytes a line, CRC-32");
        tft.setCursor(ROW_X + 6, NOTE_Y + 14);
        tft.print("on the PC: tools/usb_receive.py COMx");
        break;
    case ROW_BLOCK:
        tft.print("the sender can send one block again on its own");
        break;
#endif
    case ROW_AUTOOFF:
        tft.print(
            "\317\310\322\300\315\310\305 \316\322\312\313\336\327\310\322\321\337, \305\321\313\310 \315\305\322 \315\300\306\300\322\310\311");
        tft.setCursor(ROW_X + 6, NOTE_Y + 14);
        tft.print("\310 \315\305 \317\316\321\322\323\317\300\336\322 \304\300\315\315\333\305");
        break;
    case ROW_HANDS:
        tft.print(
            "\317\316\302\322\316\320 \317\316\310\321\312\300 \317\320\310 \321\314\305\315\305 \321\310\303\315\300\313\300.");
        tft.setCursor(ROW_X + 6, NOTE_Y + 14);
        tft.print(
            "\307\302\323\312 \317\320\310 \312\300\306\304\316\314 \320\305\307\323\313\334\322\300\322\305");
        break;
    case ROW_START:
        if (Config::startup == Config::START_DEMO) {
            tft.print(
                "\322\305\321\322\316\302\333\305 \321\310\303\315\300\313\333 \302\314\305\321\322\316 \302\325\316\304\300");
            tft.setCursor(ROW_X + 6, NOTE_Y + 14);
            tft.print("\302\313\305\302\316 \310 \302\317\320\300\302\316 \304\313\337 \321\314\305\315\333");
        } else {
            tft.print(
                "\335\312\320\300\315 \317\320\310 \302\312\313\336\327\305\315\310\310. \321\316\325\320\300\315\337\305\322\321\337");
            tft.setCursor(ROW_X + 6, NOTE_Y + 14);
            tft.print(
                "\302\314\305\321\322\305 \321 \304\320\323\303\310\314\310 \315\300\321\322\320\316\311\312\300\314\310");
        }
        break;
#ifdef CAL_OUT
    case ROW_CAL:
        if (Config::calOut == Config::CAL_TTL) {
            tft.print("the calibration output: a test line for the");
            tft.setCursor(ROW_X + 6, NOTE_Y + 14);
            tft.print("probe, TTL 3.3V 9600 8N1, a text over and over");
        } else if (Config::calOut == Config::CAL_1K) {
            tft.print("the calibration output: a square wave,");
            tft.setCursor(ROW_X + 6, NOTE_Y + 14);
            tft.print("1 kHz, 3.3V");
        } else {
            tft.print("the calibration output: nothing on it");
        }
        break;
#endif
#ifdef LINK_UART3
    case ROW_WIFI:
        if (Config::wifi) {
            tft.print("network ");
            tft.print(Link::wifiName());
            tft.print(", page at 192.168.4.1");
            tft.setCursor(ROW_X + 6, NOTE_Y + 14);
            tft.print("the name: 192.168.4.1/wifi; off: no current");
        } else {
            tft.print("Wi-Fi bridge off (at every power-on)");
        }
        break;
#endif
#ifdef HAS_GEN_ROW
    case ROW_GEN:
        if (Config::genOut == Config::GEN_OFF) {
            tft.print("\315\300 \302\333\325\316\304\305 \303\305\315\305\320\300\322\316\320\300 0 \302");
        } else {
            tft.print(
                "\302\333\325\316\304 \303\305\315\305\320\300\322\316\320\300 \316\312\316\313\316 0,1 - 3,0 \302");
            tft.setCursor(ROW_X + 6, NOTE_Y + 14);
            tft.print(
                "\307\300\317\323\321\312\300\305\322\321\337 \317\320\310 \302\312\313\336\327\305\315\310\310 \317\320\310\301\316\320\300");
        }
        break;
#endif
    case ROW_BUFFER:
        if (g_erased) {
            tft.setTextColor(TH.err, TH.bg);
            tft.print("\316\327\310\331\305\315\316");
        } else {
            tft.print(
                "\304\300\315\315\333\305 \322\305\321\322\305\320\300 \325\320\300\315\337\322\321\337 \304\316 \316\327\310\321\322\312\310");
            tft.setCursor(ROW_X + 6, NOTE_Y + 14);
            tft.print("OK \304\302\300\306\304\333 \304\313\337 \316\327\310\321\322\312\310");
        }
        break;
    }
}

static void drawSaveFailed(Lcd& tft) {
    // say so, long enough to be read; the settings still hold until power off
    tft.fillRect(0, NOTE_Y, 320, 44, TH.bg);
    tft.setTextSize(2);
    tft.setTextColor(TH.err, TH.bg);
    tft.setCursor(ROW_X + 6, NOTE_Y + 6);
    tft.print("\315\305 \321\316\325\320\300\315\305\315\316");
    delay(1500);
}

static void draw(Lcd& tft) {
    tft.fillScreen(TH.bg);
    tft.fillRect(0, 0, 320, 27, TH.bar);
    tft.setTextSize(1);
    tft.setTextColor(TH.barText, TH.bar);
    tft.setCursor(250, 10);
    tft.print("RusXray");
    tft.setTextSize(2);
    tft.setCursor(10, 6);
    tft.print("\315\300\321\322\320\316\311\312\310");

    for (uint8_t r = 0; r < NROW; r++)
        drawRow(tft, r);
    drawNote(tft);

    tft.drawFastHLine(0, 212, 320, TH.line);
    tft.setCursor(8, 215);
    tft.setTextSize(1);
    tft.setTextColor(TH.muted, TH.bg);
    tft.print("RusXray   /   MODE \321\316\325\320\300\315\310\322\334 \310 \302\333\311\322\310");
}

void enter(Lcd& tft, int bufLen) {
    Keys::sync();
    g_len = bufLen;
    pending = false;
    g_erased = false;
    draw(tft);
}

void erased(Lcd& tft) {
    g_len = 0;
    g_erased = true;
    drawRow(tft, ROW_BUFFER);
    drawNote(tft);
}

// One step of the chosen setting, up or down, going round at the ends.
static void step(int8_t d) {
    uint8_t* v;
    uint8_t n;
    switch (g_row) {
    case ROW_THEME:
        v = &Theme::idx;
        n = Theme::count();
        break;
#ifndef NO_USB_SENDER
    case ROW_FORMAT:
        v = &Config::format;
        n = Export::NFMT;
        break;
    case ROW_BLOCK:
        v = &Config::block;
        n = Config::NBLOCK;
        break;
#endif
    case ROW_AUTOOFF:
        v = &Config::autoOff;
        n = Config::NAUTOOFF;
        break;
    case ROW_HANDS:
        Config::handsOff = !Config::handsOff;
        return;
#ifdef LINK_UART3
    case ROW_WIFI:
        Config::wifi = !Config::wifi;
        return; // the next tick says it
#endif
    case ROW_START:
        v = &Config::startup;
        n = Config::NSTART;
        break;
#ifdef CAL_OUT
    case ROW_CAL:
        v = &Config::calOut;
        n = Config::NCAL;
        break;
#endif
#ifdef HAS_GEN_ROW
    case ROW_GEN:
        v = &Config::genOut;
        n = Config::NGEN;
        break;
#endif
    default:
        return; // the buffer row has no values
    }
    do {
        *v = (uint8_t)((*v + n + d) % n);
    } while (v == &Config::startup && *v == Config::START_RESERVED);
#ifndef DEMO_SIGNAL
    if (g_row == ROW_START)
        Config::demo = Config::startup == Config::START_DEMO;
#endif
#ifdef CAL_OUT
    if (g_row == ROW_CAL)
        CalOut::apply(); // at once: it can be probed from this page
#endif
#ifdef HAS_GEN_ROW
    if (g_row == ROW_GEN)
        Gen::apply();
#endif
}

uint8_t poll(Lcd& tft) {
    uint8_t was = g_row;
    if (Keys::hit(Keys::UP))
        g_row = (uint8_t)((g_row + NROW - 1) % NROW); // round, as the main menu
    if (Keys::hit(Keys::DOWN))
        g_row = (uint8_t)((g_row + 1) % NROW);
    if (g_row != was) {
        g_erased = false;
        drawRow(tft, was);
        drawRow(tft, g_row);
        drawNote(tft);
    }

    int8_t d = 0;
    if (Keys::hit(Keys::RIGHT))
        d = +1;
    if (Keys::hit(Keys::LEFT))
        d = -1;
    if (d && g_row != ROW_BUFFER) {
        step(d);
        if (g_row == ROW_THEME)
            draw(tft); // every colour on the screen has changed
        else {
            drawRow(tft, g_row);
            drawNote(tft);
        }
    }

    if (g_row != was || d) {
        if (pending)
            drawNote(tft);
        pending = false;
    }
    if (g_row == ROW_BUFFER && Keys::hit(Keys::OK)) {
        if (pending) {
            pending = false;
            return ERASE;
        }
        pending = true;
        tft.fillRect(0, NOTE_Y, 320, 44, TH.bg);
        tft.setCursor(12, NOTE_Y + 5);
        tft.setTextSize(1);
        tft.setTextColor(TH.err, TH.bg);
        tft.print(
            "\321\322\305\320\305\322\334? OK \317\316\302\322\316\320\315\316. \321\322\320\305\313\312\300 \304\313\337 \316\322\314\305\315\333");
        return STAY;
    }

    if (Keys::hit(Keys::OK) || Keys::hit(Keys::RUN) || Keys::hit(Keys::MODE)) {
        pending = false;
        if (!Config::save())
            drawSaveFailed(tft);
        return LEAVE;
    }
    return STAY;
}

} // namespace Settings
