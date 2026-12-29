#include "DisplayHex.h"

void displayHexLine(Lcd& tft, const char* buf, int len, int line, int y) {
    int start = line * HEX_PER_LINE;
    int count = len - start;
    if (count > HEX_PER_LINE)
        count = HEX_PER_LINE;

    tft.fillRect(0, y, 320, HEX_LINE_H, TH.bg);
    if (count <= 0)
        return;

    tft.setTextSize(1);
    tft.fillRoundRect(2, y, 98, HEX_LINE_H - 1, 2, TH.bar);
    tft.setTextColor(TH.barText);

    // the characters
    tft.setCursor(6, y + 1);
    for (int j = 0; j < count; j++) {
        uint8_t c = (uint8_t)buf[start + j];
        tft.print((c >= 32 && c < 127) ? (char)c : '_');
    }

    // and their hex
    int x = 106;
    for (int j = 0; j < count; j++) {
        uint8_t c = (uint8_t)buf[start + j];
        tft.setTextColor((j / 5) % 2 ? TH.trace : TH.text2);
        tft.setCursor(x, y + 1);
        if (c < 0x10)
            tft.print('0');
        tft.print(c, HEX);
        x += 14;
    }
}

void displayHex(Lcd& tft, const char* buf, int len, int firstLine) {
    for (int i = 0; i < HEX_VIS_LINES; i++)
        displayHexLine(tft, buf, len, firstLine + i, 20 + i * HEX_LINE_H);
}
