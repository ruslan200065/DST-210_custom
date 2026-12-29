#include <Arduino.h>
#include "Menu.h"
#include "Keys.h"
#include "Version.h"
#include "Theme.h"
namespace Menu {
int8_t image = 0;
static uint8_t selected = 0;
static bool hints = false;
static const int8_t items[] = {ITEM_DMM, ITEM_SCOPE, ITEM_LOG, ITEM_INSP, ITEM_TESTER, 21, 10, 11, 12, 13,
                               14,       ITEM_SET,   15,       16,        17,          18, 19, 20, 22, 23,
                               24,       25,         26,       27,        28,          29, 30, 31, 32, 33};
static const char* names[] = {"\314\323\313\334\322\310\314\305\322\320",
                              "\316\321\326\310\313\313\316\303\320\300\324",
                              "\306\323\320\315\300\313",
                              "\321\310\303\315\300\313",
                              "\322\305\321\322 RS232",
                              "\300\327\325",
                              "\320\305\307\310\321\322\316\320",
                              "\307\300\312\316\315 \316\314\300",
                              "\304\305\313\310\322\305\313\334",
                              "\321\302\305\322\316\304\310\316\304",
                              "\312\316\315\322\320\316\313\334 DC",
                              "\315\300\321\322\320\316\311\312\310",
                              "RC-\324\310\313\334\322\320",
                              "LC-\312\316\315\322\323\320",
                              "\317\300\320\300\313\313\305\313\334",
                              "\330\310\314",
                              "\312\316\304 C",
                              "\321\305\312\323\315\304\316\314\305\320",
                              "\305\314\312\316\321\322\334",
                              "RC-\322\305\321\322",
                              "\303\305\315\305\320\300\322\316\320",
                              "FFT-\321\317\305\312\322\320",
                              "\321\310\303\315\300\313 + V",
                              "UART TTL",
                              "\317\310\322\300\315\310\305",
                              "\321\301\316\310",
                              "\300\315\300\313\310\307",
                              "\321\315\310\314\312\310",
                              "CAN",
                              "\304\305\312\316\304\305\320"};
static void text(Lcd& t, int x, int y, int k, uint16_t c, const char* s) {
    t.setTextSize(k);
    t.setTextColor(c);
    t.setCursor(x, y);
    t.print(s);
}
static void logo(Lcd& t, int x, int y, int k) {
    for (int i = 0; i < k; i++) {
        t.drawLine(x, y + i, x + 9 * k, y + 12 * k + i, TH.trace);
        t.drawLine(x, y + 12 * k + i, x + 9 * k, y + i, TH.mark);
    }
}
void about(Lcd& t) {
    t.fillScreen(TH.bg);
    t.setTextWrap(false);
    logo(t, 138, 33, 4);
    text(t, 76, 108, 4, TH.text, "RusXray");
    t.drawFastHLine(76, 151, 168, TH.line);
    text(t, 92, 168, 1, TH.trace, "DST-210   /   v" FW_VERSION);
    text(t, 91, 209, 1, TH.muted, "RusXray  /  DST-210");
    t.setTextWrap(true);
}
static void icon(Lcd& t, int id, int x, int y, uint16_t c) {
    auto l = [&](int a, int b, int d, int e) { t.drawLine(x + a, y + b, x + d, y + e, c); };
    switch (id) {
    case 0:
        l(0, 0, 8, 15);
        l(8, 15, 16, 0);
        l(19, 5, 30, 5);
        l(19, 10, 23, 10);
        l(26, 10, 30, 10);
        break;
    case 1:
        l(0, 9, 5, 9);
        l(5, 9, 10, 1);
        l(10, 1, 16, 15);
        l(16, 15, 22, 5);
        l(22, 5, 26, 9);
        l(26, 9, 32, 9);
        break;
    case 5:
        l(0, 2, 12, 2);
        l(12, 2, 20, 6);
        l(20, 6, 31, 16);
        l(0, 7, 14, 7);
        break;
    case 3:
        for (int a = 0; a < 2; a++) {
            int u = a * 16;
            l(u, 13, u + 4, 13);
            l(u + 4, 13, u + 4, id == 3 ? 6 : 1);
            l(u + 4, id == 3 ? 6 : 1, u + 11, id == 3 ? 6 : 1);
            l(u + 11, id == 3 ? 6 : 1, u + 11, 13);
            l(u + 11, 13, u + 16, 13);
        }
        break;
    case 10:
        l(0, 3, 32, 3);
        l(0, 13, 32, 13);
        l(0, 8, 11, 8);
        l(11, 8, 15, 0);
        l(15, 0, 20, 8);
        l(20, 8, 32, 8);
        break;
    case 2:
        l(0, 14, 8, 6);
        l(8, 6, 14, 11);
        l(14, 11, 24, 1);
        l(24, 1, 30, 5);
        t.fillCircle(x + 24, y + 1, 2, c);
        break;
    case 4:
        for (int a = 0; a < 5; a++)
            t.fillCircle(x + 4 + a * 6, y + 4, 2, c);
        for (int a = 0; a < 4; a++)
            t.fillCircle(x + 7 + a * 6, y + 12, 2, c);
        break;
    case 8:
        l(0, 8, 4, 8);
        t.drawRect(x + 4, y + 4, 10, 8, c);
        l(14, 8, 20, 8);
        t.drawRect(x + 20, y + 4, 10, 8, c);
        l(30, 8, 34, 8);
        l(17, 8, 17, 17);
        break;
    case 6:
        l(0, 8, 6, 8);
        t.drawRect(x + 6, y + 2, 21, 13, c);
        l(27, 8, 33, 8);
        for (int a = 10; a < 24; a += 5)
            l(a, 3, a, 13);
        break;
    case 7:
        text(t, x, y, 2, c, "U=IR");
        break;
    case 9:
        t.drawTriangle(x + 6, y + 1, x + 6, y + 15, x + 19, y + 8, c);
        l(19, 1, 19, 15);
        l(0, 8, 6, 8);
        l(19, 8, 30, 8);
        l(21, 4, 26, -1);
        l(27, 4, 32, -1);
        break;
    case 12:
    case 13:
    case 14:
    case 15:
    case 16:
    case 17: {
        static const char* labels[] = {"RC", "LC", "R||", "PWM", "104", "00:00"};
        text(t, x, y, 2, c, labels[id - 12]);
        break;
    }
    case 18:
        l(0, 8, 13, 8);
        l(13, 0, 13, 16);
        l(19, 0, 19, 16);
        l(19, 8, 32, 8);
        break;
    case 19:
        l(0, 16, 5, 16);
        l(5, 16, 8, 8);
        l(8, 8, 12, 4);
        l(12, 4, 20, 1);
        l(20, 1, 32, 1);
        break;
    case 20:
        for (int j = 0; j < 2; j++) {
            int u = j * 16;
            l(u, 15, u, 1);
            l(u, 1, u + 8, 1);
            l(u + 8, 1, u + 8, 15);
            l(u + 8, 15, u + 16, 15);
        }
        break;
    case 22:
        l(0, 8, 5, 8);
        l(5, 8, 8, 1);
        l(8, 1, 12, 15);
        l(12, 15, 16, 8);
        l(16, 8, 19, 8);
        l(21, 2, 26, 14);
        l(26, 14, 31, 2);
        break;
    case 24:
        l(0, 8, 6, 8);
        l(6, 8, 10, 1);
        l(10, 1, 14, 15);
        l(14, 15, 18, 8);
        l(18, 8, 23, 8);
        l(26, 3, 26, 13);
        l(21, 8, 31, 8);
        break;
    case 25:
        l(0, 15, 14, 0);
        l(14, 0, 28, 15);
        l(28, 15, 0, 15);
        l(14, 5, 14, 9);
        l(14, 11, 14, 12);
        break;
    case 26:
        for (int j = 0; j < 7; j++)
            l(4 * j, 15, 4 * j, (j * 7) % 14 + 1);
        l(27, 4, 32, 4);
        l(27, 10, 32, 10);
        break;
    case 28:
        l(0, 4, 32, 4);
        l(0, 12, 32, 12);
        l(7, 4, 7, 12);
        l(25, 4, 25, 12);
        break;
    case 29:
        text(t, x, y, 2, c, "01");
        break;
    case 27:
        t.drawRect(x, y, 28, 17, c);
        l(3, 9, 7, 9);
        l(7, 9, 11, 2);
        l(11, 2, 15, 14);
        l(15, 14, 19, 9);
        l(19, 9, 24, 9);
        break;
    case 23:
        l(0, 0, 6, 0);
        l(6, 0, 6, 15);
        l(6, 15, 12, 15);
        l(12, 15, 12, 0);
        l(12, 0, 20, 0);
        l(20, 0, 20, 15);
        l(20, 15, 26, 15);
        l(26, 15, 26, 0);
        l(26, 0, 32, 0);
        break;
    case 21:
        for (int j = 0; j < 8; j++)
            l(j * 4, 16, j * 4, j == 2 ? 0 : j == 5 ? 5 : 12);
        break;
    default:
        for (int a = 0; a < 3; a++) {
            l(0, 2 + a * 6, 32, 2 + a * 6);
            t.fillCircle(x + 8 + (a % 2) * 14, y + 2 + a * 6, 3, c);
        }
    }
}
static void tile(Lcd& t, int i) {
    int x = 6 + (i % 2) * 157, y = 33 + ((i % 6) / 2) * 60;
    bool on = i == selected;
    t.fillRoundRect(x, y, 151, 55, 6, on ? TH.sel : TH.bar);
    uint16_t c = on ? TH.selText : TH.barText;
    icon(t, i, x + 10, y + 7, on ? c : TH.barHi);
    char n[4];
    snprintf(n, sizeof(n), "%02d", i + 1);
    text(t, x + 127, y + 10, 1, c, n);
    text(t, x + 10, y + 32, 2, c, names[i]);
}
static int shownHz = -1;
void outputBadge(Lcd& t, int hz) {
    if (shownHz == hz)
        return;
    shownHz = hz;
    t.fillRect(115, 4, 199, 20, TH.bg);
    char b[32];
    snprintf(b, sizeof b, "OUT %d \303\326    RUN \321\322\316\317", hz);
    text(t, 118, 9, 1, TH.mark, b);
}
void draw(Lcd& t) {
    shownHz = -1;
    t.fillScreen(TH.bg);
    t.setTextWrap(false);
    logo(t, 7, 5, 1);
    text(t, 24, 5, 2, TH.text, "RusXray");
    text(t, 118, 9, 1, TH.trace,
         selected < 6    ? "\310\307\314\305\320\305\315\310\337  1/5"
         : selected < 12 ? "\314\300\321\322\305\320\321\312\300\337  2/5"
         : selected < 18 ? "\310\315\321\322\320\323\314\305\315\322\333  3/5"
         : selected < 24 ? "\313\300\301\316\320\300\322\316\320\310\337  4/5"
                         : "\304\310\300\303\315\316\321\322\310\312\300  5/5");
    text(t, 272, 9, 1, image < 0 ? TH.err : TH.muted, image < 0 ? "CRC !!!" : image ? "CRC OK" : "---");
    for (int i = selected / 6 * 6; i < 30 && i < selected / 6 * 6 + 6; i++)
        tile(t, i);

    text(
        t, 9, 221, 1, TH.text2,
        hints
            ? "\321\322\320\305\313\312\310 \302\333\301\316\320   OK \302\325\316\304   MODE \321\322\320\300\315\310\326\300"
            : "MODE \321\322\320\300\315\310\326\300     OK \316\322\312\320\333\322\334     AUTO \317\316\314\316\331\334");
    t.setTextWrap(true);
}
int8_t poll(Lcd& t) {
    int was = selected;
    if (Keys::hit(Keys::MODE))
        selected = (((selected / 6 + 1) % 5) * 6) + (selected % 2);
    if (Keys::hit(Keys::LEFT))
        selected = (selected + 29) % 30;
    if (Keys::hit(Keys::RIGHT))
        selected = (selected + 1) % 30;
    if (Keys::hit(Keys::UP))
        selected = (selected + 28) % 30;
    if (Keys::hit(Keys::DOWN))
        selected = (selected + 2) % 30;
    if (was / 6 != selected / 6)
        draw(t);
    else if (was != selected) {
        tile(t, was);
        tile(t, selected);
    }
    if (Keys::hit(Keys::AUTO)) {
        hints = !hints;
        draw(t);
    }
    if (Keys::hit(Keys::OK))
        return items[selected];
    return -1;
}
} // namespace Menu
