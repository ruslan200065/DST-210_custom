#pragma once
#include "Arduino.h"

// Validate every primitive. Optionally emit a vector trace for the pixel preview.
static bool capture;
struct Lcd {
    bool wrap = true, rxDirty = true;
    int cursor_x = 0, cursor_y = 0, textsize_x = 1, textsize_y = 1, textcolor = 0, textbgcolor = 0;
    int redraws = 0;
    void setTextWrap(bool enabled) { wrap = enabled; }
    void setTextSize(int x, int y) {
        textsize_x = x;
        textsize_y = y;
    }
    void setTextSize(int k) { setTextSize(k, k); }
    void setTextColor(int fg, int bg) {
        textcolor = fg;
        textbgcolor = bg;
    }
    void setTextColor(int fg) { setTextColor(fg, fg); }
    void setCursor(int x, int y) {
        cursor_x = x;
        cursor_y = y;
    }
    void print(const char* s) {
        int end = cursor_x + int(strlen(s)) * textsize_x * 6;
        if (end > 320 || cursor_y + textsize_y * 8 > 240)
            fprintf(stderr, "Overflow %d %d %s\n", end, cursor_y, s);
        assert(cursor_x >= 0 && cursor_y >= 0 && end <= 320 && cursor_y + textsize_y * 8 <= 240);
        if (capture)
            printf("T %d %d %d %d %s\n", cursor_x, cursor_y, textsize_x, textcolor, s);
        cursor_x = end;
    }
    void print(int n) {
        char s[16];
        snprintf(s, sizeof s, "%d", n);
        print(s);
    }
    void print(char a) {
        char s[] = {a, 0};
        print(s);
    }
    void fillScreen(int c) {
        redraws++;
        if (capture)
            printf("S %d\n", c);
    }
    void shape(char op, int x, int y, int u, int v, int r, int c) {
        assert(x >= 0 && x < 320 && y >= 0 && y < 240 && u >= 0 && u < 320 && v >= 0 && v < 240);
        if (capture)
            printf("%c %d %d %d %d %d %d\n", op, x, y, u, v, r, c);
    }
    void drawLine(int x, int y, int u, int v, int c) { shape('L', x, y, u, v, 0, c); }
    void drawFastHLine(int x, int y, int width, int c) { drawLine(x, y, x + width - 1, y, c); }
    void drawFastVLine(int x, int y, int height, int c) { drawLine(x, y, x, y + height - 1, c); }
    void fillRoundRect(int x, int y, int w, int h, int r, int c) {
        shape('R', x, y, x + w - 1, y + h - 1, r, c);
    }
    void fillRect(int x, int y, int w, int h, int c) { fillRoundRect(x, y, w, h, 0, c); }
    void drawRect(int x, int y, int w, int h, int c) { shape('B', x, y, x + w - 1, y + h - 1, 0, c); }
    void fillCircle(int x, int y, int r, int c) { shape('O', x - r, y - r, x + r, y + r, r, c); }
    void drawTriangle(int a, int b, int c, int d, int e, int f, int g) {
        drawLine(a, b, c, d, g);
        drawLine(c, d, e, f, g);
        drawLine(e, f, a, b, g);
    }
    void fillTriangle(int, int, int, int, int, int, int) { assert(false); }
    void rxBar(const char*, bool, bool);
    void rxTitle(const char*, int);
};
