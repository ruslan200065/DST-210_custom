#pragma once
#include "Screen20.h"
namespace PC22 {
inline Screen20::Frame& buffer() {
    static Screen20::Frame frame{};
    return frame;
}
inline int& token() {
    static int k;
    return k;
}
inline bool lcdCommand(const char* line, int app = 9) {
    auto& desktop = buffer();
    int index = Link::fieldNum(line, "p", -1);
    if (index == 21) {
        desktop.next = 0;
        desktop.ready = desktop.valid = false;
        desktop.dirty = 0;
        desktop.last = millis() - 4000u;
        return true;
    }
    if (!Link::fast())
        return false;
    int32_t id = Link::fieldNum(line, "f", 0);
    if (index == 20 || index == 46) {
        if (Link::fieldNum(line, "a", 9) != app)
            return false;
        if (!desktop.commit(id, Link::fieldNum(line, "crc", -1), millis(), index == 46))
            return false;
        token() = Link::fieldNum(line, "k", 0);
        return true;
    }
    if (index >= 46)
        return false;
    char data[130];
    return Link::field(line, "d", data, sizeof data) &&
           desktop.part(id, index >= 22 ? index - 22 : index, data, index >= 22);
}

inline bool paintDesktop(Lcd& tft, bool& redraw, bool allowed = true,
                         const char* title = "RusXray   /   PC                       USB   RUN") {
    auto& desktop = buffer();
    if (!Link::fast() || !allowed || (!desktop.visible && !desktop.ready) || millis() - desktop.last > 3000) {
        if (desktop.visible) {
            tft.fillRect(0, 0, 320, 224, TH.bg);
            redraw = true;
        }
        desktop.visible = false;
        if (!Link::fast() || !allowed)
            desktop.reset();
        return false;
    }
    if (desktop.ready) {
        uint16_t col[192];
        if (!desktop.visible) {
            tft.fillRect(0, 0, 320, 224, TH.bg);
            tft.setTextSize(1);
            tft.setTextColor(TH.barHi, TH.bg);
            tft.setCursor(9, 4);
            tft.print(title);
            tft.setCursor(9, 212);
            tft.print("MODE  LOCAL             OK  PC          USB");
        }
        if (desktop.color) {
            // Merge consecutive tiles in each half to reduce LCD window changes.
            for (int side = 0; side < 2; side++) {
                for (int row = 0; row < 12;) {
                    if (!(desktop.dirty & (1u << (row * 2 + side)))) {
                        row++;
                        continue;
                    }
                    int first = row;
                    while (row < 12 && (desktop.dirty & (1u << (row * 2 + side))))
                        row++;
                    for (int x = 0; x < 80; x++) {
                        int n = 0;
                        for (int r = first; r < row; r++) {
                            const uint8_t* tile = desktop.bits + (2 * r + side) * 96;
                            const uint8_t brush = tile[80 + x / 5];
                            const uint16_t ink = Screen20::Frame::ink(brush);
                            const uint16_t fill = Screen20::Frame::fill(brush);
                            for (int y = 0; y < 8; y++) {
                                col[n] = col[n + 1] =
                                    (tile[10 * y + x / 8] & (128 >> (x & 7))) ? ink : fill;
                                n += 2;
                            }
                        }
                        int u = side * 160 + x * 2, v = 16 + first * 16;
                        tft.pushColumn(u, v, n, col);
                        tft.pushColumn(u + 1, v, n, col);
                    }
                }
            }
            desktop.dirty = 0;
        } else
            for (int x = 0; x < 160; x++) {
                for (int y = 0; y < 96; y++) {
                    uint16_t ink = y < 17 ? TH.barHi : y < 42 ? TH.text : y < 81 ? TH.trace : TH.mark;
                    col[y * 2] = col[y * 2 + 1] =
                        (desktop.bits[y * 20 + x / 8] & (128 >> (x & 7))) ? ink : TH.bg;
                }
                tft.pushColumn(2 * x, 16, 192, col);
                tft.pushColumn(2 * x + 1, 16, 192, col);
            }
        desktop.ready = false;
        desktop.visible = true;
    }
    return desktop.visible;
}

} // namespace PC22
